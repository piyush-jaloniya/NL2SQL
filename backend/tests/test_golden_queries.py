"""
Golden query test suite — 20 representative NL questions against Chinook.
These test the FULL pipeline: NL → Gemini → SQL → execution.

Run manually (requires GEMINI_API_KEY):
    pytest tests/test_golden_queries.py -v -s

NOT included in CI — run weekly or before deployment.
Each test verifies:
  1. Gemini returns SQL (not ambiguous)
  2. SQL passes validation
  3. SQL executes without error
  4. Result shape matches expectation
"""
import asyncio
import os
import pytest
from app.llm.text2sql import generate_sql
from app.services.schema_service import _introspect_live, schema_to_prompt_context
from app.services.query_executor import validate_sql, execute_query

CHINOOK_PATH = os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")
CHINOOK_CONN = {
    "db_type": "sqlite",
    "database_name": CHINOOK_PATH,
    "host": None, "port": None,
    "username": None, "decrypted_password": "",
}

requires_gemini = pytest.mark.skipif(
    not os.environ.get("GEMINI_API_KEY"),
    reason="GEMINI_API_KEY not set"
)
requires_chinook = pytest.mark.skipif(
    not os.path.exists(CHINOOK_PATH),
    reason="Chinook demo DB not found"
)


def run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


@pytest.fixture(scope="module")
def schema_ctx():
    schema = _introspect_live(CHINOOK_CONN)
    return schema_to_prompt_context(schema)


# ── Golden queries ────────────────────────────────────────────────────────────

GOLDEN_QUERIES = [
    # (id, natural_query, min_rows, expected_cols_contain)
    (1,  "Show all artists",                                    1,   ["Name"]),
    (2,  "How many albums are there?",                          1,   []),
    (3,  "List the top 5 artists by number of albums",          5,   ["Name"]),
    (4,  "Show all tracks in the Rock genre",                   1,   ["Name"]),
    (5,  "Which customers are from Brazil?",                    1,   []),
    (6,  "Show the 10 most expensive tracks",                   10,  ["Name", "UnitPrice"]),
    (7,  "Total revenue per country",                           1,   []),
    (8,  "Who is the best selling artist?",                     1,   []),
    (9,  "Show all invoices from 2010",                         1,   []),
    (10, "List employees and their managers",                   1,   []),
    (11, "How many tracks does each album have?",               1,   []),
    (12, "Show all playlists and how many tracks they have",    1,   []),
    (13, "Which customers have spent the most?",                1,   []),
    (14, "Show all tracks longer than 5 minutes",               1,   []),
    (15, "List all genres and their track counts",              1,   []),
    (16, "Show the average invoice total by country",           1,   []),
    (17, "Which tracks have never been bought?",                0,   []),   # may be 0
    (18, "Show all albums by AC/DC",                           1,   []),
    (19, "List customers who have not made any purchase",       0,   []),   # may be 0
    (20, "Show monthly revenue for all years",                  1,   []),
]


@requires_gemini
@requires_chinook
@pytest.mark.parametrize("qid,question,min_rows,expected_cols", GOLDEN_QUERIES)
def test_golden_query(qid, question, min_rows, expected_cols, schema_ctx):
    """End-to-end: NL → Gemini SQL → validate → execute → assert."""
    # Step 1: Generate SQL
    llm = run(generate_sql(question, schema_ctx, []))
    assert not llm["is_ambiguous"], (
        f"Q{qid} unexpectedly ambiguous: {llm.get('clarification_question')}"
    )
    assert llm["sql"], f"Q{qid}: No SQL generated for '{question}'"

    # Step 2: Validate
    v = validate_sql(llm["sql"])
    assert v["valid"], f"Q{qid}: SQL failed validation: {v['error']}\nSQL: {llm['sql']}"

    # Step 3: Execute
    try:
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
    except RuntimeError as e:
        pytest.fail(f"Q{qid}: Execution error: {e}\nSQL: {v['safe_sql']}")

    # Step 4: Assert result shape
    assert result["row_count"] >= min_rows, (
        f"Q{qid}: Expected >= {min_rows} rows, got {result['row_count']}\n"
        f"SQL: {v['safe_sql']}"
    )
    for col in expected_cols:
        assert col in result["columns"], (
            f"Q{qid}: Expected column '{col}' not in {result['columns']}\n"
            f"SQL: {v['safe_sql']}"
        )

    # Print for manual review
    print(f"\nQ{qid}: {question}")
    print(f"  SQL: {v['safe_sql'][:120]}...")
    print(f"  Rows: {result['row_count']} | Cols: {result['columns']}")
    print(f"  Confidence: {llm['confidence']}")
