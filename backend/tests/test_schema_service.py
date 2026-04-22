"""
Schema service tests.
Uses Chinook SQLite sample database — no external services required.
"""
import pytest
import os
from app.services.schema_service import (
    _introspect_live, schema_to_prompt_context, check_connection, build_connection_url
)

CHINOOK_PATH = os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")
CHINOOK_CONN = {
    "db_type": "sqlite",
    "database_name": CHINOOK_PATH,
    "host": None, "port": None,
    "username": None, "decrypted_password": "",
}


# ── Connection URL builder ────────────────────────────────────────────────────

class TestConnectionURL:
    def test_sqlite_url(self):
        url = build_connection_url({"db_type": "sqlite", "database_name": "/tmp/test.db"})
        assert url == "sqlite:////tmp/test.db"

    def test_postgresql_url(self):
        conn = {"db_type": "postgresql", "username": "user", "decrypted_password": "pass",
                "host": "localhost", "port": 5432, "database_name": "mydb"}
        url = build_connection_url(conn)
        assert "postgresql" in url
        assert "user" in url
        assert "mydb" in url

    def test_mysql_url(self):
        conn = {"db_type": "mysql", "username": "root", "decrypted_password": "secret",
                "host": "127.0.0.1", "port": 3306, "database_name": "shop"}
        url = build_connection_url(conn)
        assert "mysql" in url
        assert "pymysql" in url

    def test_unsupported_raises(self):
        with pytest.raises(ValueError):
            build_connection_url({"db_type": "oracle", "database_name": "x"})


# ── Live introspection (requires Chinook DB) ──────────────────────────────────

@pytest.mark.skipif(
    not os.path.exists(CHINOOK_PATH),
    reason="Chinook demo DB not found — run: python demo/download_chinook.py"
)
class TestSchemaIntrospection:
    def test_returns_tables(self):
        schema = _introspect_live(CHINOOK_CONN)
        assert "tables" in schema
        assert len(schema["tables"]) > 0

    def test_expected_chinook_tables(self):
        schema = _introspect_live(CHINOOK_CONN)
        tables = set(schema["tables"].keys())
        for expected in ["Album", "Artist", "Track", "Customer", "Invoice"]:
            assert expected in tables, f"Expected table '{expected}' not found"

    def test_columns_have_required_fields(self):
        schema = _introspect_live(CHINOOK_CONN)
        for table_name, info in schema["tables"].items():
            for col in info["columns"]:
                assert "name" in col
                assert "type" in col
                assert "nullable" in col
                assert "primary_key" in col

    def test_primary_keys_detected(self):
        schema = _introspect_live(CHINOOK_CONN)
        # Artist table has ArtistId as PK
        artist_cols = {c["name"]: c for c in schema["tables"]["Artist"]["columns"]}
        assert artist_cols["ArtistId"]["primary_key"] is True

    def test_foreign_keys_detected(self):
        schema = _introspect_live(CHINOOK_CONN)
        # Album has FK to Artist
        album_fks = schema["tables"]["Album"]["foreign_keys"]
        fk_targets = [fk["to_table"] for fk in album_fks]
        assert "Artist" in fk_targets

    def test_relationships_populated(self):
        schema = _introspect_live(CHINOOK_CONN)
        assert len(schema["relationships"]) > 0

    def test_row_count_populated(self):
        schema = _introspect_live(CHINOOK_CONN)
        artist_count = schema["tables"]["Artist"]["row_count"]
        assert artist_count > 0  # Chinook has 275 artists


# ── Schema → prompt context ───────────────────────────────────────────────────

@pytest.mark.skipif(
    not os.path.exists(CHINOOK_PATH),
    reason="Chinook demo DB not found"
)
class TestSchemaToPromptContext:
    def test_returns_string(self):
        schema = _introspect_live(CHINOOK_CONN)
        ctx = schema_to_prompt_context(schema)
        assert isinstance(ctx, str)
        assert len(ctx) > 0

    def test_contains_table_names(self):
        schema = _introspect_live(CHINOOK_CONN)
        ctx = schema_to_prompt_context(schema)
        assert "Artist" in ctx
        assert "Album" in ctx

    def test_contains_column_names(self):
        schema = _introspect_live(CHINOOK_CONN)
        ctx = schema_to_prompt_context(schema)
        assert "ArtistId" in ctx
        assert "Name" in ctx

    def test_contains_fk_arrows(self):
        schema = _introspect_live(CHINOOK_CONN)
        ctx = schema_to_prompt_context(schema)
        assert "→" in ctx

    def test_max_tables_respected(self):
        schema = _introspect_live(CHINOOK_CONN)
        # Limit to 3 tables
        ctx = schema_to_prompt_context(schema, max_tables=3)
        # Count TABLE occurrences — should be at most 3
        assert ctx.count("TABLE ") <= 3


# ── Connection test ───────────────────────────────────────────────────────────

@pytest.mark.skipif(
    not os.path.exists(CHINOOK_PATH),
    reason="Chinook demo DB not found"
)
class TestConnectionTest:
    def test_valid_connection_ok(self):
        result = check_connection(CHINOOK_CONN)
        assert result["ok"] is True
        assert result["error"] is None
        assert result["table_count"] > 0

    def test_invalid_type_fails(self):
        bad = {"db_type": "postgresql", "database_name": "nonexistent_db",
               "host": "localhost", "port": 5432, "username": "bad", "decrypted_password": "bad"}
        result = check_connection(bad)
        assert result["ok"] is False
        assert result["error"] is not None
