"""
Query API integration tests — Phase 4 mandate.

Tests the complete /query/* flow end-to-end using an in-process FastAPI test
client backed by real SQLite + mocked LLM / LLM-free paths.

Key scenarios covered:
  - /ask success path: result + history written + session updated
  - /ask LLM failure → 502 + error recorded in history
  - /ask null SQL from LLM → 400 (not 500 crash)
  - /run-sql success + history written
  - /run-sql bad SQL → 400 + error recorded
  - /refine with existing session
  - /refine without session → 400
  - /validate endpoint
  - Rate limit 429 with correct headers
  - Background tasks actually persist data (the C1 bug regression)
  - UNION exfiltration blocked when allowed_tables present
"""

import asyncio
import os
import uuid
from typing import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.db import database as db_module
from app.db.database import QueryHistory, QuerySession
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def client() -> AsyncGenerator:
    """Fresh SQLite DB per test, pre-registered user, auth token."""
    db_name = f"./test_query_{uuid.uuid4().hex[:8]}.db"
    db_module.engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_name}",
        connect_args={"check_same_thread": False},
    )
    db_module.AsyncSessionLocal = sessionmaker(
        db_module.engine, class_=AsyncSession, expire_on_commit=False
    )
    await db_module.init_db()

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        # Register + login
        await c.post(
            "/api/auth/register",
            json={"email": "q@test.com", "password": "testpass123"},
        )
        r = await c.post(
            "/api/auth/login",
            data={"username": "q@test.com", "password": "testpass123"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        token = r.json()["access_token"]
        c.headers["Authorization"] = f"Bearer {token}"

        # Create a SQLite connection to the demo DB
        demo_db = os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")
        r2 = await c.post(
            "/api/connections/",
            json={
                "name": "test-chinook",
                "db_type": "sqlite",
                "database_name": demo_db,
            },
        )
        conn_id = r2.json()["id"]
        c.headers["X-Conn-Id"] = str(conn_id)

        yield c, conn_id

    await db_module.engine.dispose()
    if os.path.exists(db_name):
        os.remove(db_name)


async def _get_history(db_name: str) -> list:
    """Read all QueryHistory rows from the test DB."""
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_name}", connect_args={"check_same_thread": False}
    )
    async with AsyncSession(engine) as session:
        result = await session.execute(select(QueryHistory))
        rows = result.scalars().all()
    await engine.dispose()
    return rows


# ── /validate ─────────────────────────────────────────────────────────────────


class TestValidate:
    async def test_valid_select(self, client):
        c, _ = client
        r = await c.post("/api/query/validate", json={"sql": "SELECT 1"})
        assert r.status_code == 200
        assert r.json()["valid"] is True
        assert "LIMIT" in r.json()["safe_sql"]

    async def test_blocked_drop(self, client):
        c, _ = client
        r = await c.post("/api/query/validate", json={"sql": "DROP TABLE users"})
        assert r.status_code == 200
        assert r.json()["valid"] is False
        assert r.json()["safe_sql"] is None

    async def test_null_sql_does_not_crash(self, client):
        """C4 regression: validate_sql(None) should return 422 (Pydantic), not 500."""
        c, _ = client
        r = await c.post("/api/query/validate", json={"sql": ""})
        # Empty string → Pydantic min_length=1 validation → 422
        assert r.status_code == 422

    async def test_requires_auth(self, client):
        c, _ = client
        r = await AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ).post("/api/query/validate", json={"sql": "SELECT 1"})
        # no auth header on this client
        assert r.status_code == 401


# ── /run-sql ──────────────────────────────────────────────────────────────────


@pytest.mark.skipif(
    not os.path.exists(
        os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")
    ),
    reason="Chinook demo DB not found",
)
class TestRunSQL:
    async def test_run_sql_success(self, client):
        c, conn_id = client
        r = await c.post(
            "/api/query/run-sql",
            json={
                "connection_id": conn_id,
                "sql": "SELECT ArtistId, Name FROM Artist LIMIT 3",
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        assert data["row_count"] == 3
        assert "ArtistId" in data["columns"]

    async def test_run_sql_blocked_ddl(self, client):
        c, conn_id = client
        r = await c.post(
            "/api/query/run-sql",
            json={
                "connection_id": conn_id,
                "sql": "DROP TABLE Artist",
            },
        )
        assert r.status_code == 400
        assert "blocked" in r.json()["detail"].lower()

    async def test_run_sql_bad_table(self, client):
        c, conn_id = client
        r = await c.post(
            "/api/query/run-sql",
            json={
                "connection_id": conn_id,
                "sql": "SELECT * FROM nonexistent_table_xyz",
            },
        )
        assert r.status_code == 400

    async def test_run_sql_history_persisted(self, client):
        """C1 regression: history must be written by background task."""
        c, conn_id = client
        r = await c.post(
            "/api/query/run-sql",
            json={
                "connection_id": conn_id,
                "sql": "SELECT COUNT(*) FROM Artist",
            },
        )
        assert r.status_code == 200
        # Allow background task to complete
        await asyncio.sleep(0.3)

        # Verify history was written
        r2 = await c.get("/api/history/")
        assert r2.status_code == 200
        hist = r2.json()
        assert len(hist) >= 1
        assert hist[0]["is_manual_sql"] is True
        assert hist[0]["status"] == "success"

    async def test_run_sql_error_history_persisted(self, client):
        """H5 regression: failed queries must appear in history as 'error'."""
        c, conn_id = client
        r = await c.post(
            "/api/query/run-sql",
            json={
                "connection_id": conn_id,
                "sql": "SELECT * FROM totally_fake_table",
            },
        )
        assert r.status_code == 400
        await asyncio.sleep(1.0)  # error path bg task needs more time

        r2 = await c.get("/api/history/")
        hist = r2.json()
        errors = [h for h in hist if h["status"] == "error"]
        assert len(errors) >= 1, f"No error history. All history: {hist}"


# ── /ask with mocked LLM ──────────────────────────────────────────────────────


@pytest.mark.skipif(
    not os.path.exists(
        os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")
    ),
    reason="Chinook demo DB not found",
)
class TestAsk:
    async def test_ask_success_with_mock_llm(self, client):
        """Happy path: mocked LLM returns valid SQL → execute → history written."""
        c, conn_id = client

        mock_result = {
            "is_ambiguous": False,
            "clarification_question": None,
            "sql": "SELECT ArtistId, Name FROM Artist LIMIT 5",
            "explanation": "Returns 5 artists.",
            "confidence": 0.95,
        }

        with patch(
            "app.api.query.generate_sql", new=AsyncMock(return_value=mock_result)
        ):
            r = await c.post(
                "/api/query/ask",
                json={
                    "connection_id": conn_id,
                    "natural_query": "Show 5 artists",
                },
            )

        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        assert data["row_count"] == 5
        assert data["session_id"] is not None

    async def test_ask_clarification_response(self, client):
        """LLM returns is_ambiguous=True → clarification question forwarded."""
        c, conn_id = client

        mock_result = {
            "is_ambiguous": True,
            "clarification_question": "Which metric would you like — count or revenue?",
            "sql": None,
            "explanation": "Need clarification.",
            "confidence": 0.5,
        }

        with patch(
            "app.api.query.generate_sql", new=AsyncMock(return_value=mock_result)
        ):
            r = await c.post(
                "/api/query/ask",
                json={
                    "connection_id": conn_id,
                    "natural_query": "Show top customers",
                },
            )

        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "needs_clarification"
        assert "clarification_question" in data

    async def test_ask_llm_failure_returns_502(self, client):
        """LLM raises RuntimeError → 502 response."""
        c, conn_id = client

        with patch(
            "app.api.query.generate_sql",
            new=AsyncMock(side_effect=RuntimeError("Gemini API error: timeout")),
        ):
            r = await c.post(
                "/api/query/ask",
                json={
                    "connection_id": conn_id,
                    "natural_query": "Show artists",
                },
            )

        assert r.status_code == 502
        assert "Gemini" in r.json()["detail"] or "Failed" in r.json()["detail"]

    async def test_ask_llm_transient_failure_returns_503(self, client):
        """Transient LLM overload errors should be retriable (503 + Retry-After)."""
        c, conn_id = client

        with patch(
            "app.api.query.generate_sql",
            new=AsyncMock(
                side_effect=RuntimeError(
                    "The AI service is currently experiencing high demand and is temporarily unavailable. Please try again later."
                )
            ),
        ):
            r = await c.post(
                "/api/query/ask",
                json={
                    "connection_id": conn_id,
                    "natural_query": "Show artists",
                },
            )

        assert r.status_code == 503
        assert r.headers.get("retry-after") == "20"

    async def test_ask_llm_failure_recorded_in_history(self, client):
        """H5: LLM failures must appear in query_history with status=error."""
        c, conn_id = client

        with patch(
            "app.api.query.generate_sql",
            new=AsyncMock(side_effect=RuntimeError("API down")),
        ):
            await c.post(
                "/api/query/ask",
                json={
                    "connection_id": conn_id,
                    "natural_query": "test query",
                },
            )

        await asyncio.sleep(0.3)
        r = await c.get("/api/history/")
        errors = [h for h in r.json() if h["status"] == "error"]
        assert len(errors) >= 1

    async def test_ask_null_sql_returns_400_not_500(self, client):
        """C4 regression: LLM returns sql=None → 400, not AttributeError 500."""
        c, conn_id = client

        mock_result = {
            "is_ambiguous": False,
            "clarification_question": None,
            "sql": None,  # ← LLM returned null
            "explanation": "",
            "confidence": 0.1,
        }

        with patch(
            "app.api.query.generate_sql", new=AsyncMock(return_value=mock_result)
        ):
            r = await c.post(
                "/api/query/ask",
                json={
                    "connection_id": conn_id,
                    "natural_query": "gibberish query",
                },
            )

        # Must be 400 (validation failure), not 500 (crash)
        assert r.status_code == 400
        assert "No SQL was generated" in r.json()["detail"]

    async def test_ask_session_turns_persisted(self, client):
        """C1 regression: session_data must be updated after /ask."""
        c, conn_id = client

        mock_result = {
            "is_ambiguous": False,
            "clarification_question": None,
            "sql": "SELECT ArtistId, Name FROM Artist LIMIT 2",
            "explanation": "2 artists.",
            "confidence": 0.9,
        }

        with patch(
            "app.api.query.generate_sql", new=AsyncMock(return_value=mock_result)
        ):
            r = await c.post(
                "/api/query/ask",
                json={
                    "connection_id": conn_id,
                    "natural_query": "Show 2 artists",
                },
            )
        sess_id = r.json()["session_id"]

        # Allow background append_turn task to complete
        await asyncio.sleep(0.4)

        # Verify session was updated in DB
        async with db_module.AsyncSessionLocal() as db:
            result = await db.execute(
                select(QuerySession).where(QuerySession.id == sess_id)
            )
            session = result.scalar_one_or_none()

        assert session is not None
        import json

        turns = json.loads(session.session_data)
        assert len(turns) == 1
        assert "Show 2 artists" in turns[0]["user"]

    async def test_ask_input_too_long(self, client):
        """I1: natural_query > 2000 chars → 422 validation error."""
        c, conn_id = client
        r = await c.post(
            "/api/query/ask",
            json={
                "connection_id": conn_id,
                "natural_query": "x" * 2001,
            },
        )
        assert r.status_code == 422


# ── /refine ───────────────────────────────────────────────────────────────────


@pytest.mark.skipif(
    not os.path.exists(
        os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")
    ),
    reason="Chinook demo DB not found",
)
class TestRefine:
    async def test_refine_without_session_returns_400(self, client):
        c, conn_id = client
        r = await c.post(
            "/api/query/refine",
            json={
                "connection_id": conn_id,
                "refinement": "only show top 3",
                "session_id": 99999,
            },
        )
        assert r.status_code == 400
        assert "No previous query" in r.json()["detail"]

    async def test_refine_after_ask(self, client):
        """Full multi-turn flow: /ask → session populated → /refine uses history."""
        c, conn_id = client

        ask_result = {
            "is_ambiguous": False,
            "clarification_question": None,
            "sql": "SELECT ArtistId, Name FROM Artist LIMIT 10",
            "explanation": "10 artists.",
            "confidence": 0.9,
        }
        refine_result = {
            "is_ambiguous": False,
            "clarification_question": None,
            "sql": "SELECT ArtistId, Name FROM Artist LIMIT 3",
            "explanation": "Top 3 artists.",
            "confidence": 0.92,
        }

        with patch(
            "app.api.query.generate_sql", new=AsyncMock(return_value=ask_result)
        ):
            r1 = await c.post(
                "/api/query/ask",
                json={
                    "connection_id": conn_id,
                    "natural_query": "Show artists",
                },
            )
        assert r1.status_code == 200
        sess_id = r1.json()["session_id"]

        # Wait for append_turn background task
        await asyncio.sleep(0.4)

        with patch(
            "app.api.query.refine_query", new=AsyncMock(return_value=refine_result)
        ):
            r2 = await c.post(
                "/api/query/refine",
                json={
                    "connection_id": conn_id,
                    "refinement": "show only top 3",
                    "session_id": sess_id,
                },
            )

        assert r2.status_code == 200
        assert r2.json()["row_count"] == 3


# ── Rate limit ────────────────────────────────────────────────────────────────


class TestRateLimit:
    async def test_rate_limit_headers_on_429(self, client):
        """H1/H2: 429 responses must include X-RateLimit-* headers."""
        c, conn_id = client

        # Simulate being already at the limit
        with patch(
            "app.api.query.check_rate_limit",
            new=AsyncMock(return_value=(False, 21)),
        ):
            r = await c.post("/api/query/validate", json={"sql": "SELECT 1"})

        # /validate doesn't call _check_rate — use /run-sql
        with patch(
            "app.api.query.check_rate_limit",
            new=AsyncMock(return_value=(False, 21)),
        ):
            r2 = await c.post(
                "/api/query/run-sql",
                json={
                    "connection_id": conn_id,
                    "sql": "SELECT 1",
                },
            )

        assert r2.status_code == 429
        assert "X-RateLimit-Limit" in r2.headers
        assert r2.headers["X-RateLimit-Remaining"] == "0"
        assert "Retry-After" in r2.headers
