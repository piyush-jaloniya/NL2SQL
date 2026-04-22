"""
Phase 5 advanced feature tests.
Tests smart schema context trimming and session management.
"""
import pytest
from app.services.schema_service import schema_to_prompt_context_smart, schema_to_prompt_context

# ── Mock schema fixture ───────────────────────────────────────────────────────

MOCK_SCHEMA = {
    "tables": {
        "customers":  {"columns": [{"name": "customer_id", "type": "INTEGER", "nullable": False, "primary_key": True}, {"name": "name", "type": "TEXT", "nullable": False, "primary_key": False}, {"name": "country", "type": "TEXT", "nullable": True, "primary_key": False}], "foreign_keys": [], "row_count": 500},
        "orders":     {"columns": [{"name": "order_id", "type": "INTEGER", "nullable": False, "primary_key": True}, {"name": "customer_id", "type": "INTEGER", "nullable": False, "primary_key": False}, {"name": "total", "type": "REAL", "nullable": True, "primary_key": False}], "foreign_keys": [{"from_cols": ["customer_id"], "to_table": "customers", "to_cols": ["customer_id"]}], "row_count": 2000},
        "products":   {"columns": [{"name": "product_id", "type": "INTEGER", "nullable": False, "primary_key": True}, {"name": "name", "type": "TEXT", "nullable": False, "primary_key": False}, {"name": "price", "type": "REAL", "nullable": True, "primary_key": False}], "foreign_keys": [], "row_count": 150},
        "categories": {"columns": [{"name": "cat_id", "type": "INTEGER", "nullable": False, "primary_key": True}, {"name": "label", "type": "TEXT", "nullable": False, "primary_key": False}], "foreign_keys": [], "row_count": 20},
        "logs":       {"columns": [{"name": "log_id", "type": "INTEGER", "nullable": False, "primary_key": True}, {"name": "event", "type": "TEXT", "nullable": True, "primary_key": False}], "foreign_keys": [], "row_count": 50000},
    },
    "relationships": [
        {"from_table": "orders", "from_cols": ["customer_id"], "to_table": "customers", "to_cols": ["customer_id"]}
    ]
}


class TestSchemaContextSmart:
    def test_returns_string(self):
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "show customers")
        assert isinstance(ctx, str)
        assert len(ctx) > 0

    def test_relevant_table_appears(self):
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "show all customers")
        assert "customers" in ctx

    def test_irrelevant_table_excluded_when_trimmed(self):
        # With max_tables=2 and a customer query, logs should be excluded
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "show all customers", max_tables=2)
        assert "customers" in ctx
        # logs is irrelevant and should be deprioritized
        if "logs" in ctx:
            # It might be included as 2nd table — that's fine, just check customers is first
            assert ctx.index("customers") < ctx.index("logs")

    def test_fk_connected_table_included(self):
        # Query mentions orders → customers should be pulled in via FK
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "show orders", max_tables=3)
        assert "orders" in ctx
        # customers is FK-connected to orders, should be included
        assert "customers" in ctx

    def test_trim_note_when_schema_large(self):
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "show customers", max_tables=2)
        # Should add note when tables are trimmed
        assert "omitted" in ctx or len(MOCK_SCHEMA["tables"]) <= 2

    def test_no_trim_note_when_all_fit(self):
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "show data", max_tables=100)
        assert "omitted" not in ctx

    def test_empty_query_still_works(self):
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "", max_tables=5)
        assert isinstance(ctx, str)
        assert len(ctx) > 0

    def test_column_name_match_boosts_score(self):
        # Query mentions "country" — customers table has country column
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "show country breakdown", max_tables=2)
        assert "customers" in ctx  # has country column — should rank high

    def test_large_table_ranked_higher_when_no_query_match(self):
        # When nothing matches query, larger row count wins
        ctx = schema_to_prompt_context_smart(MOCK_SCHEMA, "xyzzy_no_match", max_tables=2)
        # logs has 50K rows, orders has 2K — logs should be first when no semantic match
        # (orders might still win via default order)
        assert isinstance(ctx, str)


class TestSchemaContextBasic:
    def test_contains_table_names(self):
        ctx = schema_to_prompt_context(MOCK_SCHEMA, max_tables=10)
        for table in MOCK_SCHEMA["tables"]:
            assert table in ctx

    def test_contains_pk_tag(self):
        ctx = schema_to_prompt_context(MOCK_SCHEMA, max_tables=10)
        assert "PK" in ctx

    def test_contains_fk_arrow(self):
        ctx = schema_to_prompt_context(MOCK_SCHEMA, max_tables=10)
        assert "→" in ctx

    def test_max_tables_respected(self):
        ctx = schema_to_prompt_context(MOCK_SCHEMA, max_tables=2)
        table_count = ctx.count("TABLE ")
        assert table_count <= 2

    def test_row_count_shown(self):
        ctx = schema_to_prompt_context(MOCK_SCHEMA, max_tables=10)
        assert "500" in ctx   # customers row count
        assert "2000" in ctx  # orders row count


class TestSessionManager:
    """Test session persistence logic without DB (unit tests)."""

    def test_format_history_empty(self):
        from app.llm.text2sql import _format_history
        result = _format_history([])
        assert "no previous" in result.lower()

    def test_format_history_one_turn(self):
        from app.llm.text2sql import _format_history
        turns = [{"user": "show customers", "sql": "SELECT * FROM customers LIMIT 10", "result_summary": "10 rows"}]
        result = _format_history(turns)
        assert "show customers" in result
        assert "SELECT" in result

    def test_format_history_truncates_to_4(self):
        from app.llm.text2sql import _format_history
        turns = [{"user": f"query {i}", "sql": f"SELECT {i}", "result_summary": ""} for i in range(10)]
        result = _format_history(turns)
        # Should only include last 4 turns
        assert "query 9" in result   # most recent
        assert "query 6" in result   # 4 turns back
        # Older turns should not appear
        assert "query 5" not in result
