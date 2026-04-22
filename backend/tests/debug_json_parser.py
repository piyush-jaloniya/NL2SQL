"""
Verification script: confirm all JSON extraction failure modes are resolved.
Run: docker compose exec backend python /app/debug_json_parser.py
"""
import sys
import json
import asyncio
sys.path.insert(0, "/app")

from app.llm.gemini_client import _extract_json, _strip_fences, _sanitize_json_text, generate_json

print("=" * 60)
print("1. Testing _extract_json with all known failure patterns")
print("=" * 60)

test_cases = [
    # Truncated JSON (max_output_tokens too low) — should recover via bracket-close
    (
        "Truncated JSON",
        '{"sql": "SELECT T.*, A.* FROM Track AS T JOIN Album AS A ON T.AlbumId = A.AlbumId;", "explanation',
        True,   # expect partial recovery
    ),
    # Unescaped literal newline inside SQL string value
    (
        "Unescaped newline in SQL value",
        '{"sql": "SELECT *\nFROM Track;", "explanation": "test", "confidence": 0.9}',
        True,
    ),
    # Single-quoted dict
    (
        "Single-quoted Python dict",
        "{'sql': 'SELECT Name FROM Track;', 'explanation': 'Test', 'confidence': 0.9}",
        True,
    ),
    # Code fence wrapping (ignored by force_json, but defensive)
    (
        "Code fence wrapping",
        '```json\n{"sql": "SELECT 1;", "explanation": "test", "confidence": 0.9}\n```',
        True,
    ),
    # Trailing prose after JSON
    (
        "Trailing text after valid JSON",
        '{"sql": "SELECT 1;", "explanation": "test", "confidence": 0.9} Note: some prose.',
        True,
    ),
    # Escaped double quotes inside SQL value - should parse fine
    (
        "Properly escaped quotes in SQL",
        r'{"sql": "SELECT \"Name\" FROM Track;", "explanation": "All names", "confidence": 0.9}',
        True,
    ),
]

all_passed = True
for name, tc, should_pass in test_cases:
    print(f"\n  [{name}]")
    try:
        result = _extract_json(tc)
        status = "PASS ✓" if should_pass else "UNEXPECTED PASS"
        print(f"  {status}: {str(result)[:120]}")
    except Exception as e:
        status = "FAIL ✗" if should_pass else "EXPECTED FAIL"
        all_passed = False if should_pass else all_passed
        print(f"  {status}: {e}")

print("\n" + "=" * 60)
print("2. Live Gemini test with multi-join SQL clarification")
print("=" * 60)

from app.llm.prompts import CLARIFY_PROMPT, SYSTEM_CONTEXT
sample_schema = """
DATABASE SCHEMA (dialect: sqlite):
Table: Track (TrackId, Name, AlbumId, MediaTypeId, GenreId, Composer, Milliseconds, Bytes, UnitPrice)
Table: Album  (AlbumId, Title, ArtistId)
"""
prompt = CLARIFY_PROMPT.format(
    system_context=SYSTEM_CONTEXT,
    schema_context=sample_schema,
    original_query="show all column names",
    clarification="List the column names from these tables in the schema",
)

async def run():
    try:
        result = await generate_json(prompt, temperature=0.05)
        print(f"\n  LIVE PASS ✓: {result}")
        return True
    except Exception as e:
        print(f"\n  LIVE FAIL ✗: {e}")
        return False

live_ok = asyncio.run(run())

print("\n" + "=" * 60)
print("3. Summary")
print("=" * 60)
print(f"  Fallback parser tests: {'ALL PASS ✓' if all_passed else 'SOME FAILURES ✗'}")
print(f"  Live Gemini API test:  {'PASS ✓' if live_ok else 'FAIL ✗'}")
