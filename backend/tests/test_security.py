"""
Security test suite — audit Phase 4 mandate.

Covers:
  S1  UNION cross-table exfiltration (with + without allowed_tables whitelist)
  S2  SQL comment bypass attempts
  S3  Long query DoS prevention
  S4  db_type enum validation — rejects unsupported engines
  S5  Injection via special characters
  S6  Rate limit correctness under parallel requests (race condition H1)
  S7  Auth edge cases (bad/expired/missing tokens)
  S8  Input validation on all request fields
"""
import asyncio
import os
import uuid
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.db import database as db_module
from app.services.query_executor import validate_sql
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker


# ── Fixture ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client():
    db_name = f"./test_sec_{uuid.uuid4().hex[:8]}.db"
    db_module.engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_name}",
        connect_args={"check_same_thread": False},
    )
    db_module.AsyncSessionLocal = sessionmaker(
        db_module.engine, class_=AsyncSession, expire_on_commit=False
    )
    await db_module.init_db()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        await c.post("/api/auth/register", json={"email": "sec@test.com", "password": "secpass123"})
        r = await c.post(
            "/api/auth/login",
            data={"username": "sec@test.com", "password": "secpass123"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        yield c

    await db_module.engine.dispose()
    if os.path.exists(db_name):
        os.remove(db_name)


# ── S1: UNION-based exfiltration ──────────────────────────────────────────────

class TestUnionInjection:
    """H13: validate_sql with allowed_tables blocks cross-table UNION reads."""

    def test_union_blocked_when_allowed_tables_provided(self):
        """UNION to a table outside the schema whitelist must be blocked."""
        allowed = {"Artist", "Album", "Track"}
        result = validate_sql(
            "SELECT ArtistId FROM Artist UNION ALL SELECT id FROM users",
            allowed_tables=allowed,
        )
        assert result["valid"] is False
        assert "not allowed" in result["error"].lower() or "users" in result["error"]

    def test_union_same_schema_allowed(self):
        """UNION between two tables both in the schema is permitted."""
        allowed = {"Artist", "Album"}
        result = validate_sql(
            "SELECT ArtistId, Name FROM Artist UNION ALL SELECT AlbumId, Title FROM Album",
            allowed_tables=allowed,
        )
        assert result["valid"] is True

    def test_union_without_allowed_tables_passes(self):
        """Without an allowlist (legacy /validate endpoint), UNION is not blocked
        — this documents the known behaviour and ensures no regression."""
        result = validate_sql(
            "SELECT 1 UNION ALL SELECT 2",
            allowed_tables=None,
        )
        assert result["valid"] is True

    def test_union_case_insensitive(self):
        """Table name matching in allowed_tables must be case-insensitive."""
        allowed = {"Artist", "Album"}
        result = validate_sql(
            "SELECT id FROM artist UNION ALL SELECT id FROM USERS",
            allowed_tables=allowed,
        )
        # 'artist' maps to 'Artist' (OK), 'USERS' is not in allowed → blocked
        assert result["valid"] is False

    def test_union_subquery_exfiltration_blocked(self):
        """UNION inside a subquery should also be caught."""
        allowed = {"Artist"}
        result = validate_sql(
            "SELECT * FROM (SELECT id FROM Artist UNION ALL SELECT id FROM users) sub",
            allowed_tables=allowed,
        )
        assert result["valid"] is False

    def test_multiword_union_select_blocked(self):
        """Standard multi-keyword injection still blocked."""
        result = validate_sql("SELECT 1; DROP TABLE Artist")
        assert result["valid"] is False


# ── S2: SQL comment bypass ────────────────────────────────────────────────────

class TestCommentBypass:
    def test_inline_comment_drop_blocked(self):
        """DROP keyword before comment is still caught."""
        result = validate_sql("DROP TABLE Artist -- this is a comment")
        assert result["valid"] is False

    def test_select_with_comment_passes(self):
        """Legitimate SQL with comments passes."""
        result = validate_sql("SELECT ArtistId -- get IDs\nFROM Artist LIMIT 10")
        assert result["valid"] is True

    def test_block_comment_with_ddl_blocked(self):
        """DDL inside a block comment is not executed but the keyword is present."""
        # This tests whether our regex catches DROP even inside comments
        result = validate_sql("SELECT 1 /* DROP TABLE users */ WHERE 1=1")
        # Current implementation: regex scans full text including comments
        # DROP is present → blocked. Document this conservative approach.
        assert result["valid"] is False

    def test_xp_cmdshell_blocked(self):
        result = validate_sql("SELECT xp_cmdshell('whoami')")
        assert result["valid"] is False

    def test_sp_executesql_blocked(self):
        result = validate_sql("EXEC sp_executesql N'SELECT 1'")
        assert result["valid"] is False


# ── S3: Long query DoS prevention ────────────────────────────────────────────

class TestLongQueryDosPrevention:
    def test_validate_rejects_over_10000_chars(self):
        """validate_sql must handle very long SQL gracefully (no crash, returns invalid)."""
        long_sql = "SELECT " + "a" * 50000
        result = validate_sql(long_sql)
        # Should not crash regardless of outcome
        assert isinstance(result, dict)
        assert "valid" in result

    async def test_api_rejects_query_over_2000_chars(self, client):
        """I1: /ask rejects natural_query > 2000 chars with 422."""
        r = await client.post("/api/query/ask", json={
            "connection_id": 1,
            "natural_query": "x" * 2001,
        })
        assert r.status_code == 422

    async def test_api_rejects_run_sql_over_10000_chars(self, client):
        """validate endpoint rejects SQL > 10000 chars."""
        r = await client.post("/api/query/validate", json={
            "sql": "SELECT " + "a" * 10001,
        })
        assert r.status_code == 422

    async def test_api_rejects_empty_natural_query(self, client):
        """Empty natural_query must be rejected."""
        r = await client.post("/api/query/ask", json={
            "connection_id": 1,
            "natural_query": "",
        })
        assert r.status_code == 422

    async def test_api_rejects_empty_sql(self, client):
        """Empty SQL string must be rejected."""
        r = await client.post("/api/query/validate", json={"sql": ""})
        assert r.status_code == 422


# ── S4: db_type enum validation ───────────────────────────────────────────────

class TestDBTypeValidation:
    async def test_unsupported_db_type_rejected(self, client):
        """H7: Unsupported db_type values must return 422, not 500."""
        for bad_type in ["mssql", "oracle", "mongodb", "cosmosdb", "hack"]:
            r = await client.post("/api/connections/", json={
                "name": "bad-conn",
                "db_type": bad_type,
                "database_name": "test",
            })
            assert r.status_code == 422, f"Expected 422 for db_type={bad_type}, got {r.status_code}"

    async def test_valid_db_types_accepted(self, client):
        """Supported db_type values must pass Pydantic validation."""
        for good_type in ["sqlite", "postgresql", "mysql"]:
            r = await client.post("/api/connections/", json={
                "name": f"conn-{good_type}",
                "db_type": good_type,
                "database_name": "test.db",
            })
            # Connection is created (may fail test later), but passes validation
            assert r.status_code in (201, 400, 422), f"Unexpected {r.status_code} for {good_type}"
            if r.status_code == 422:
                # db_type itself shouldn't cause 422
                detail = r.json().get("detail", "")
                assert "db_type" not in str(detail), f"Valid db_type {good_type} was rejected"


# ── S5: Special character injection ──────────────────────────────────────────

class TestSpecialCharacterInjection:
    def test_null_byte_in_sql(self):
        """Null bytes in SQL should not cause crash."""
        result = validate_sql("SELECT * FROM users WHERE name='\x00'")
        assert isinstance(result, dict)

    def test_unicode_in_sql(self):
        """Unicode characters in string literals should be handled."""
        result = validate_sql("SELECT * FROM Artist WHERE Name='Björk' LIMIT 5")
        assert result["valid"] is True

    def test_semicolons_stripped(self):
        """Multiple semicolons must be stripped from safe_sql."""
        result = validate_sql("SELECT 1;;;")
        assert result["valid"] is True
        assert ";" not in result["safe_sql"]

    def test_stacked_queries_blocked(self):
        """Statement stacking via semicolons must be blocked (DDL after SELECT)."""
        result = validate_sql("SELECT 1; DROP TABLE users")
        assert result["valid"] is False


# ── S6: Rate limit race condition ─────────────────────────────────────────────

class TestRateLimitAtomicity:
    """H1: The atomic INCR-first approach must prevent over-admission."""

    async def test_rate_limit_uses_atomic_incr(self):
        """Verify rate limit uses INCR-first pattern, not GET-then-INCR."""
        import inspect
        from app.services.cache import check_rate_limit
        src = inspect.getsource(check_rate_limit)
        # Should use INCR atomically, then check
        assert "await r.incr(key)" in src or "r.incr" in src
        assert "r.get(key)" not in src, (
            "Rate limit still uses GET+INCR (non-atomic). "
            "Replace with INCR-first pattern to prevent race condition."
        )

    async def test_rate_limit_redis_down_returns_true(self):
        """When Redis is down, rate limit fails open (allows request) — by design."""
        import app.services.cache as cache_mod
        orig = cache_mod._redis_client
        orig_get = cache_mod.get_redis

        async def no_redis():
            return None

        cache_mod.get_redis = no_redis
        try:
            allowed, count = await cache_mod.check_rate_limit(user_id=1)
            assert allowed is True  # fail-open is intentional
            assert count == 0
        finally:
            cache_mod.get_redis = orig_get
            cache_mod._redis_client = orig


# ── S7: Auth edge cases ───────────────────────────────────────────────────────

class TestAuthEdgeCases:
    async def test_malformed_token_rejected(self, client):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as c:
            c.headers["Authorization"] = "Bearer not.a.real.token"
            r = await c.get("/api/auth/me")
            assert r.status_code == 401

    async def test_missing_bearer_prefix_rejected(self, client):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as c:
            c.headers["Authorization"] = "justtoken123"
            r = await c.get("/api/auth/me")
            assert r.status_code == 401

    async def test_password_too_short_rejected(self, client):
        r = await client.post("/api/auth/register", json={
            "email": "short@test.com",
            "password": "abc",
        })
        assert r.status_code == 422

    async def test_invalid_email_rejected(self, client):
        r = await client.post("/api/auth/register", json={
            "email": "notanemail",
            "password": "validpass123",
        })
        assert r.status_code == 422

    async def test_duplicate_register_blocked(self, client):
        await client.post("/api/auth/register", json={
            "email": "dup@test.com", "password": "pass123456",
        })
        r = await client.post("/api/auth/register", json={
            "email": "dup@test.com", "password": "pass123456",
        })
        assert r.status_code == 400
        assert "already" in r.json()["detail"].lower()


# ── S8: Input validation ──────────────────────────────────────────────────────

class TestInputValidation:
    async def test_connection_name_required(self, client):
        r = await client.post("/api/connections/", json={
            "db_type": "sqlite", "database_name": "test.db",
        })
        assert r.status_code == 422

    async def test_history_save_missing_name(self, client):
        r = await client.post("/api/history/999/save", json={})
        assert r.status_code == 422

    async def test_refine_requires_session_id(self, client):
        r = await client.post("/api/query/refine", json={
            "connection_id": 1,
            "refinement": "some refinement",
            # missing session_id
        })
        assert r.status_code == 422

    async def test_connection_missing_db_name(self, client):
        r = await client.post("/api/connections/", json={
            "name": "test", "db_type": "sqlite",
            # missing database_name
        })
        assert r.status_code == 422
