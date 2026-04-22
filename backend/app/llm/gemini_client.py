"""
Gemini 2.5 Flash client wrapper.
Handles: SDK initialisation, retries with exponential backoff,
JSON extraction, and — critically — non-blocking execution.

PHASE 1 FIX C2: The google-genai SDK's generate_content() is a SYNCHRONOUS
HTTP call. Calling it directly inside an async function blocks the uvicorn
event loop for the entire round-trip (2–10 seconds), freezing all other
requests. Every call is wrapped in asyncio.get_event_loop().run_in_executor()
to run it on a thread pool, keeping the event loop free.
"""
import re
import json
import logging
import asyncio
import functools
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional
from google import genai
from google.genai import types
from app.core.config import settings

logger = logging.getLogger(__name__)

# Dedicated thread pool for Gemini I/O — separate from the default executor
# so heavy LLM calls don't crowd out other thread-pool work.
_llm_executor = ThreadPoolExecutor(max_workers=10, thread_name_prefix="gemini")

_client: Optional[genai.Client] = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        if not settings.GEMINI_API_KEY:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Add it to your .env file."
            )
        _client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _client


def _strip_fences(text: str) -> str:
    """Remove markdown code fences that Gemini sometimes wraps output in."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _sanitize_json_text(text: str) -> str:
    """
    Pre-process LLM output to fix common JSON syntax issues before parsing.

    Gemini 2.5 Flash (and other models) sometimes emit:
    - Unescaped literal newlines inside string values (breaks JSON spec)
    - Literal tab characters inside string values

    Strategy: scan character-by-character; inside a JSON string, replace
    bare \n/\t with \\n/\\t so json.loads can handle them.
    """
    result = []
    in_string = False
    escape_next = False
    for ch in text:
        if escape_next:
            result.append(ch)
            escape_next = False
            continue
        if ch == '\\':
            result.append(ch)
            escape_next = True
            continue
        if ch == '"' and not escape_next:
            in_string = not in_string
            result.append(ch)
            continue
        if in_string:
            if ch == '\n':
                result.append('\\n')
                continue
            elif ch == '\t':
                result.append('\\t')
                continue
            elif ch == '\r':
                result.append('\\r')
                continue
        result.append(ch)
    return ''.join(result)


def _extract_json(text: str) -> Any:
    """
    Robustly parse JSON from LLM output.

    Handles:
    - Markdown code fences (` ```json ... ``` `)
    - Unescaped newlines/tabs inside JSON string values
    - Single-quoted Python dicts (rare model quirk)
    - Trailing prose after valid JSON
    - Truncated JSON (partial recovery — returns empty dict)
    """
    cleaned = _strip_fences(text)
    sanitized = _sanitize_json_text(cleaned)

    # 1. Direct parse
    try:
        return json.loads(sanitized)
    except json.JSONDecodeError:
        pass

    # 2. Regex extraction of largest JSON object/array within text
    for pattern in [r'\{[\s\S]+\}', r'\[[\s\S]+\]']:
        match = re.search(pattern, sanitized)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                continue

    # 3. Python literal fallback (handles single-quoted dicts from model)
    try:
        import ast
        result = ast.literal_eval(cleaned)
        if isinstance(result, (dict, list)):
            return result
    except Exception:
        pass

    # 4. Last resort: attempt to recover a truncated JSON object.
    #    Truncation can happen mid-key or mid-value. Strategy:
    #    - strip off everything after the last complete value (last "," or last "}")
    #    - close any unclosed braces/brackets
    try:
        s = sanitized.rstrip()
        # Find the last position of a safe truncation boundary
        for boundary in (',', '}', ']', '"'):
            idx = s.rfind(boundary)
            if idx != -1:
                candidate = s[:idx + 1] if boundary in ('}', ']') else s[:idx]
                candidate = candidate.rstrip().rstrip(',')
                open_braces = candidate.count('{') - candidate.count('}')
                open_brackets = candidate.count('[') - candidate.count(']')
                if open_braces >= 0 and open_brackets >= 0:
                    repaired = candidate + '}' * open_braces + ']' * open_brackets
                    result = json.loads(repaired)
                    logger.warning(
                        "Recovered truncated JSON at boundary '%s' — some fields may be missing",
                        boundary,
                    )
                    return result
    except Exception:
        pass

    raise ValueError(f"Could not extract JSON from LLM response:\n{text[:500]}")



def _call_gemini_sync(prompt: str, temperature: float, model: str, force_json: bool = False) -> str:
    """
    Thin synchronous wrapper around the Gemini SDK call.
    This is the ONLY function that should touch the blocking SDK — it runs
    in the thread pool via run_in_executor, never on the event loop thread.
    """
    client = get_client()
    config_kwargs: dict[str, Any] = {
        "temperature": temperature,
        # Increased from 2048 → 8192: Gemini 2.5 Flash supports up to 65536 output
        # tokens. 2048 was too low for complex multi-join SQL, causing truncated
        # JSON responses that failed parsing.
        "max_output_tokens": 8192,
        "candidate_count": 1,
    }
    if force_json:
        config_kwargs["response_mime_type"] = "application/json"

    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(**config_kwargs),
    )
    text = response.text
    if not text:
        raise ValueError("Empty response from Gemini")
    return text


async def generate(prompt: str, temperature: float = 0.05, force_json: bool = False) -> str:
    """
    Call Gemini 2.5 Flash asynchronously with up to 3 retries + backoff.

    Uses run_in_executor to avoid blocking the event loop. The thread pool
    (_llm_executor) is sized to support concurrent LLM calls per uvicorn worker.
    """
    loop = asyncio.get_event_loop()
    last_error = None

    for attempt in range(3):
        try:
            # Run the blocking SDK call in a dedicated thread pool.
            # This returns control to the event loop immediately.
            fn = functools.partial(
                _call_gemini_sync, prompt, temperature, settings.GEMINI_MODEL, force_json
            )
            text = await loop.run_in_executor(_llm_executor, fn)
            logger.debug("Gemini response (%d chars)", len(text))
            return text

        except Exception as e:
            last_error = e
            if attempt < 2:
                wait = 2 ** attempt      # 1s, 2s
                logger.warning(
                    "Gemini attempt %d failed (%s) — retrying in %ds",
                    attempt + 1, e, wait,
                )
                await asyncio.sleep(wait)
            else:
                logger.error("Gemini failed after 3 attempts: %s", e)

    error_str = str(last_error)
    if "429" in error_str or "quota" in error_str.lower() or "exhausted" in error_str.lower():
        friendly_error = "The AI service is currently out of quota or rate-limited. Please wait a moment and try again."
    elif "503" in error_str or "unavailable" in error_str.lower():
        friendly_error = "The AI service is currently experiencing high demand and is temporarily unavailable. Please try again later."
    elif "API_KEY_INVALID" in error_str or "API key not valid" in error_str:
        friendly_error = "The configured AI API key is invalid or expired. Please check your system configuration."
    else:
        # Fallback to the raw error if we don't recognize it, but make it cleaner
        friendly_error = f"An unexpected AI error occurred: {error_str.split('{')[0].strip()}"

    raise RuntimeError(friendly_error)


async def generate_json(prompt: str, temperature: float = 0.05) -> Any:
    """Call Gemini and parse the response as JSON."""
    text = await generate(prompt, temperature, force_json=True)
    return _extract_json(text)


async def generate_text(prompt: str, temperature: float = 0.2) -> str:
    """Call Gemini and return plain text (no JSON parsing)."""
    return await generate(prompt, temperature)
