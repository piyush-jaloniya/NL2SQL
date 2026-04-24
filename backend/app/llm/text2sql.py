"""
Text2SQL service — all LLM-powered query operations.

Functions:
  generate_sql()          NL question → SQL (with ambiguity detection)
  clarify_and_generate()  After user answers clarification → SQL
  refine_query()          Multi-turn: "now filter by last month" → updated SQL
  explain_sql()           SQL → plain-English clause-by-clause narration
  suggest_optimizations() SQL → list of performance improvement suggestions
"""

import json
import logging
from typing import Optional

from app.llm.gemini_client import generate_json, generate_text
from app.llm.prompts import (
    TEXT2SQL_PROMPT,
    CLARIFY_PROMPT,
    REFINE_PROMPT,
    EXPLAIN_PROMPT,
    OPTIMIZE_PROMPT,
    RECOMMEND_PROMPT,
    SYSTEM_CONTEXT,
)
from app.core.config import settings

logger = logging.getLogger(__name__)


# ── Shared helpers ────────────────────────────────────────────────────────────


def _format_history(turns: list[dict]) -> str:
    """Convert conversation turns to a readable string for the prompt."""
    if not turns:
        return "(no previous queries in this session)"
    lines = []
    for i, turn in enumerate(reversed(turns[-4:]), 1):  # last 4 turns, newest first
        lines.append(f"Turn {i}:")
        lines.append(f"  Q: {turn.get('user', '')}")
        lines.append(f"  SQL: {turn.get('sql', '')}")
        if turn.get("result_summary"):
            lines.append(f"  Result: {turn['result_summary']}")
    return "\n".join(lines)


def _validate_sql_response(result: dict) -> dict:
    """Ensure the parsed JSON has the required keys with safe defaults."""
    return {
        "is_ambiguous": bool(result.get("is_ambiguous", False)),
        "clarification_question": result.get("clarification_question"),
        "sql": result.get("sql"),
        "explanation": result.get("explanation", ""),
        "confidence": float(result.get("confidence", 0.8)),
    }


# ── Primary: NL → SQL ─────────────────────────────────────────────────────────


async def generate_sql(
    natural_query: str,
    schema_context: str,
    conversation_history: Optional[list] = None,
) -> dict:
    """
    Convert a natural language question to SQL.

    Returns:
    {
        "is_ambiguous": bool,
        "clarification_question": str | None,
        "sql": str | None,
        "explanation": str,
        "confidence": float,
    }
    """
    history_ctx = ""
    if conversation_history:
        history_ctx = (
            "\nSESSION HISTORY (use for context when query references 'that', 'it', 'those', etc.):\n"
            + _format_history(conversation_history)
        )

    prompt = TEXT2SQL_PROMPT.format(
        system_context=SYSTEM_CONTEXT,
        schema_context=schema_context,
        history_context=history_ctx,
        natural_query=natural_query,
        max_rows=settings.MAX_QUERY_ROWS,
    )

    try:
        result = await generate_json(prompt, temperature=0.05)
        validated = _validate_sql_response(result)
        logger.info(
            "SQL generated — ambiguous=%s confidence=%.2f",
            validated["is_ambiguous"],
            validated["confidence"],
        )
        return validated
    except Exception as e:
        logger.error("generate_sql failed: %s", e)
        # Preserve the upstream friendly error text so API layer can classify it.
        raise RuntimeError(str(e))


# ── Ambiguity resolution ──────────────────────────────────────────────────────


async def clarify_and_generate(
    original_query: str,
    clarification: str,
    schema_context: str,
) -> dict:
    """
    User answered the AI's clarification question.
    Re-run generation with combined context.
    """
    prompt = CLARIFY_PROMPT.format(
        system_context=SYSTEM_CONTEXT,
        schema_context=schema_context,
        original_query=original_query,
        clarification=clarification,
    )

    try:
        result = await generate_json(prompt, temperature=0.05)
        return {
            "is_ambiguous": False,
            "clarification_question": None,
            "sql": result.get("sql"),
            "explanation": result.get("explanation", ""),
            "confidence": float(result.get("confidence", 0.8)),
        }
    except Exception as e:
        logger.error("clarify_and_generate failed: %s", e)
        raise RuntimeError(str(e))


# ── Multi-turn refinement ─────────────────────────────────────────────────────


async def refine_query(
    refinement: str,
    schema_context: str,
    conversation_history: list,
) -> dict:
    """
    User says "now filter by last month" or "only show the top 5".
    Returns updated SQL building on the previous turn's context.
    """
    if not conversation_history:
        # No previous context — treat as a fresh query
        return await generate_sql(refinement, schema_context, [])

    prompt = REFINE_PROMPT.format(
        system_context=SYSTEM_CONTEXT,
        schema_context=schema_context,
        history=_format_history(conversation_history),
        refinement=refinement,
    )

    try:
        result = await generate_json(prompt, temperature=0.05)
        return {
            "is_ambiguous": False,
            "clarification_question": None,
            "sql": result.get("sql"),
            "explanation": result.get("explanation", ""),
            "confidence": float(result.get("confidence", 0.8)),
        }
    except Exception as e:
        logger.error("refine_query failed: %s", e)
        raise RuntimeError(str(e))


# ── SQL Explainer ─────────────────────────────────────────────────────────────


async def explain_sql(sql: str, schema_context: str) -> str:
    """
    Return a plain-English, clause-by-clause explanation of the SQL query.
    Intended for non-technical users who want to understand what the query does.
    """
    prompt = EXPLAIN_PROMPT.format(
        schema_context=schema_context,
        sql=sql,
    )
    try:
        return await generate_text(prompt, temperature=0.2)
    except Exception as e:
        logger.error("explain_sql failed: %s", e)
        raise RuntimeError(f"Failed to explain SQL: {e}")


# ── Query Optimiser ───────────────────────────────────────────────────────────


async def suggest_optimizations(sql: str, schema_context: str) -> list[dict]:
    """
    Analyse SQL for performance issues.
    Returns a list of actionable optimisation suggestions.
    Each item: {"type", "severity", "issue", "suggestion", "example"}
    """
    prompt = OPTIMIZE_PROMPT.format(
        schema_context=schema_context,
        sql=sql,
    )
    try:
        result = await generate_json(prompt, temperature=0.1)
        if isinstance(result, list):
            return result
        return []
    except Exception as e:
        logger.error("suggest_optimizations failed: %s", e)
        return []  # Non-fatal — return empty list on failure


async def generate_recommendations(schema_context: str) -> list[str]:
    """
    Generate interesting query suggestions based on the schema.
    """
    prompt = RECOMMEND_PROMPT.format(schema_context=schema_context)
    try:
        result = await generate_json(prompt, temperature=0.6)
        if isinstance(result, list):
            return result
        return []
    except Exception as e:
        logger.error("generate_recommendations failed: %s", e)
        return []
