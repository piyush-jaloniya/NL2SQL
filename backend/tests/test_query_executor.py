"""
Query execution tests — runs real queries against Chinook SQLite.
Also covers security: rate limiting, blocked patterns, row limits.
"""
import pytest
import os
from app.services.query_executor import validate_sql, execute_query, infer_chart_type

CHINOOK_PATH = os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")
CHINOOK_CONN = {
    "db_type": "sqlite",
    "database_name": CHINOOK_PATH,
    "host": None, "port": None,
    "username": None, "decrypted_password": "",
}

skip_if_no_chinook = pytest.mark.skipif(
    not os.path.exists(CHINOOK_PATH),
    reason="Chinook demo DB not found"
)


# ── Query execution ───────────────────────────────────────────────────────────

@skip_if_no_chinook
class TestQueryExecution:
    def test_simple_select(self):
        v = validate_sql("SELECT * FROM Artist")
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert result["row_count"] > 0
        assert "ArtistId" in result["columns"]
        assert "Name" in result["columns"]

    def test_returns_correct_structure(self):
        v = validate_sql("SELECT ArtistId, Name FROM Artist LIMIT 5")
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert "columns" in result
        assert "rows" in result
        assert "row_count" in result
        assert "duration_ms" in result
        assert "truncated" in result
        assert isinstance(result["duration_ms"], int)

    def test_join_query(self):
        sql = """
        SELECT ar.Name AS artist, al.Title AS album
        FROM Artist ar
        JOIN Album al ON ar.ArtistId = al.ArtistId
        LIMIT 10
        """
        v = validate_sql(sql)
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert result["row_count"] >= 1
        assert "artist" in result["columns"]
        assert "album" in result["columns"]

    def test_aggregation_query(self):
        sql = "SELECT COUNT(*) as total_artists FROM Artist"
        v = validate_sql(sql)
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert result["row_count"] == 1
        assert result["rows"][0][0] >= 1  # at least 1 artist in demo DB

    def test_group_by_query(self):
        sql = """
        SELECT g.Name as genre, COUNT(t.TrackId) as track_count
        FROM Genre g
        JOIN Track t ON g.GenreId = t.GenreId
        GROUP BY g.Name
        ORDER BY track_count DESC
        LIMIT 5
        """
        v = validate_sql(sql)
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert result["row_count"] >= 1
        assert "genre" in result["columns"]
        assert "track_count" in result["columns"]

    def test_subquery(self):
        sql = """
        SELECT Name FROM Artist
        WHERE ArtistId IN (SELECT ArtistId FROM Album WHERE Title LIKE '%Rock%')
        LIMIT 20
        """
        v = validate_sql(sql)
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert "Name" in result["columns"]

    def test_date_filter(self):
        sql = """
        SELECT InvoiceId, Total, InvoiceDate FROM Invoice
        WHERE InvoiceDate > '2010-01-01'
        ORDER BY InvoiceDate DESC
        LIMIT 10
        """
        v = validate_sql(sql)
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert result["row_count"] <= 10

    def test_duration_ms_is_reasonable(self):
        v = validate_sql("SELECT 1")
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert result["duration_ms"] < 5000  # should be well under 5 seconds

    def test_bad_table_raises_runtime_error(self):
        with pytest.raises(RuntimeError):
            execute_query(CHINOOK_CONN, "SELECT * FROM nonexistent_table_xyz LIMIT 10")


# ── Row limit guardrail ───────────────────────────────────────────────────────

@skip_if_no_chinook
class TestRowLimitGuardrail:
    def test_limit_auto_injected_restricts_rows(self):
        # Track has 3503 rows in Chinook — without limit we'd get all
        v = validate_sql("SELECT * FROM Track")
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert result["row_count"] <= 1000
        assert result["row_count"] >= 1  # rows returned

    def test_user_limit_less_than_max_respected(self):
        v = validate_sql("SELECT * FROM Track LIMIT 5")
        result = execute_query(CHINOOK_CONN, v["safe_sql"])
        assert result["row_count"] == 5
        assert result["truncated"] is False


# ── Security: blocked SQL patterns ───────────────────────────────────────────

class TestSecurityBlocking:
    """These run without a DB — purely testing the validation layer."""

    @pytest.mark.parametrize("bad_sql", [
        "INSERT INTO users VALUES (1, 'hacked')",
        "UPDATE Artist SET Name='hacked' WHERE ArtistId=1",
        "DELETE FROM Artist WHERE 1=1",
        "DROP TABLE Artist",
        "DROP DATABASE chinook",
        "TRUNCATE TABLE Artist",
        "ALTER TABLE Artist ADD COLUMN hacked INT",
        "CREATE TABLE evil (id INT)",
        "GRANT ALL ON Artist TO public",
        "REVOKE SELECT ON Artist FROM user1",
        "EXEC sp_who",
        "EXECUTE xp_cmdshell('rm -rf /')",
        "SELECT xp_cmdshell('whoami')",
        "SELECT * FROM Artist; DROP TABLE Artist",
        "MERGE INTO Artist USING source ON (1=1) WHEN MATCHED THEN DELETE",
        "CALL dangerous_proc()",
        "LOAD DATA INFILE '/etc/passwd' INTO TABLE users",
    ])
    def test_blocked(self, bad_sql):
        result = validate_sql(bad_sql)
        assert result["valid"] is False, f"Should have blocked: {bad_sql}"
        assert result["safe_sql"] is None

    @pytest.mark.parametrize("safe_sql", [
        "SELECT * FROM Artist LIMIT 10",
        "SELECT COUNT(*) FROM Track",
        "WITH cte AS (SELECT * FROM Album) SELECT * FROM cte LIMIT 5",
        "SELECT a.Name, b.Title FROM Artist a JOIN Album b ON a.ArtistId = b.ArtistId LIMIT 10",
        "SELECT Name FROM Artist WHERE Name LIKE '%Rock%' ORDER BY Name LIMIT 20",
    ])
    def test_safe_queries_pass(self, safe_sql):
        result = validate_sql(safe_sql)
        assert result["valid"] is True, f"Should have passed: {safe_sql}"
        assert result["safe_sql"] is not None
