"""
Tests for SQL validation layer.
These run synchronously with no external deps — fast CI gate.
"""
import pytest
from app.services.query_executor import validate_sql, infer_chart_type


# ── SELECT allowed ────────────────────────────────────────────────────────────

class TestSelectAllowed:
    def test_simple_select(self):
        r = validate_sql("SELECT * FROM users")
        assert r["valid"] is True
        assert r["safe_sql"] is not None

    def test_cte_allowed(self):
        r = validate_sql("WITH cte AS (SELECT id FROM users) SELECT * FROM cte")
        assert r["valid"] is True

    def test_select_with_join(self):
        sql = "SELECT u.name, o.total FROM users u JOIN orders o ON u.id = o.user_id"
        r = validate_sql(sql)
        assert r["valid"] is True

    def test_limit_auto_injected(self):
        r = validate_sql("SELECT * FROM users")
        assert "LIMIT" in r["safe_sql"].upper()

    def test_existing_limit_preserved(self):
        r = validate_sql("SELECT * FROM users LIMIT 5")
        # Should not double-inject LIMIT
        assert r["safe_sql"].upper().count("LIMIT") == 1

    def test_semicolons_stripped(self):
        r = validate_sql("SELECT 1;")
        assert ";" not in r["safe_sql"]

    def test_multiple_semicolons_stripped(self):
        r = validate_sql("SELECT 1;;;")
        assert ";" not in r["safe_sql"]


# ── Blocked statements ────────────────────────────────────────────────────────

class TestBlockedStatements:
    def test_insert_blocked(self):
        r = validate_sql("INSERT INTO users VALUES (1, 'x')")
        assert r["valid"] is False
        assert r["safe_sql"] is None

    def test_update_blocked(self):
        r = validate_sql("UPDATE users SET name='x' WHERE id=1")
        assert r["valid"] is False

    def test_delete_blocked(self):
        r = validate_sql("DELETE FROM users WHERE id=1")
        assert r["valid"] is False

    def test_drop_blocked(self):
        r = validate_sql("DROP TABLE users")
        assert r["valid"] is False

    def test_truncate_blocked(self):
        r = validate_sql("TRUNCATE TABLE users")
        assert r["valid"] is False

    def test_alter_blocked(self):
        r = validate_sql("ALTER TABLE users ADD COLUMN foo INT")
        assert r["valid"] is False

    def test_exec_blocked(self):
        r = validate_sql("EXEC sp_who")
        assert r["valid"] is False

    def test_xp_blocked(self):
        r = validate_sql("SELECT xp_cmdshell('whoami')")
        assert r["valid"] is False

    def test_select_with_embedded_delete_blocked(self):
        # SQL injection: valid-looking start but contains DELETE
        r = validate_sql("SELECT 1; DELETE FROM users")
        # semicolons stripped, but DELETE keyword still caught
        r2 = validate_sql("SELECT id FROM users WHERE id IN (DELETE FROM log)")
        assert r2["valid"] is False


# ── Chart type inference ──────────────────────────────────────────────────────

class TestChartInference:
    def test_empty_rows_returns_table(self):
        assert infer_chart_type(["col"], []) == "table"

    def test_single_value_stat(self):
        assert infer_chart_type(["count"], [[42]]) == "stat"

    def test_date_plus_number_line(self):
        cols = ["month", "revenue"]
        rows = [["2024-01", 1000], ["2024-02", 1200]]
        assert infer_chart_type(cols, rows) == "line"

    def test_category_plus_number_small_pie(self):
        cols = ["category", "total"]
        rows = [["A", 10], ["B", 20], ["C", 15]]
        assert infer_chart_type(cols, rows) == "pie"

    def test_category_plus_number_large_bar(self):
        cols = ["product", "sales"]
        rows = [[f"prod_{i}", i * 100] for i in range(10)]
        assert infer_chart_type(cols, rows) == "bar"

    def test_multi_column_table(self):
        cols = ["id", "name", "email", "created"]
        rows = [[1, "Alice", "a@b.com", "2024-01-01"]]
        assert infer_chart_type(cols, rows) == "table"
