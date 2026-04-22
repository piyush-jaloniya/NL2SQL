"""
Background task isolation tests.

The most critical regression suite: verifies that _persist_history and
append_turn create their own sessions and succeed AFTER the request-scoped
session has been closed.

This is the C1 bug: FastAPI BackgroundTasks run after the response is sent,
after get_db() has called session.close(). Passing that closed session to a
background task causes InvalidRequestError — history is never written.

These tests confirm the fix holds.
"""
import asyncio
import os
import uuid
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select

from app.main import app
from app.db import database as db_module
from app.db.database import QueryHistory, QuerySession
from app.services.session_manager import append_turn, clear_session


@pytest_asyncio.fixture
async def fresh_db():
    """Yield a fresh SQLite DB and its session factory."""
    # Dispose old engine first so we start clean
    if db_module.engine is not None:
        await db_module.engine.dispose()

    db_name = f"./test_bg_{uuid.uuid4().hex[:8]}.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_name}",
        connect_args={"check_same_thread": False},
    )
    SessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    # Wire into the app so _db_mod.AsyncSessionLocal picks up the new factory
    db_module.engine = engine
    db_module.AsyncSessionLocal = SessionLocal
    await db_module.init_db()
    yield engine, SessionLocal
    await engine.dispose()
    if os.path.exists(db_name):
        os.remove(db_name)


@pytest_asyncio.fixture
async def authed_client(fresh_db):
    """Test client with auth token and connection pre-created."""
    engine, SessionLocal = fresh_db
    demo_db = os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        await c.post("/api/auth/register", json={"email": "bg@test.com", "password": "testpass123"})
        r = await c.post(
            "/api/auth/login",
            data={"username": "bg@test.com", "password": "testpass123"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        token = r.json()["access_token"]
        c.headers["Authorization"] = f"Bearer {token}"

        r2 = await c.post("/api/connections/", json={
            "name": "bg-test", "db_type": "sqlite", "database_name": demo_db,
        })
        conn_id = r2.json()["id"]
        yield c, conn_id


@pytest.mark.skipif(
    not os.path.exists(os.path.join(os.path.dirname(__file__), "..", "demo", "chinook.db")),
    reason="Chinook demo DB not found",
)
class TestBackgroundTaskPersistence:
    async def test_run_sql_writes_history(self, authed_client, fresh_db):
        """After /run-sql, query_history must contain the row."""
        c, conn_id = authed_client
        engine, _ = fresh_db

        r = await c.post("/api/query/run-sql", json={
            "connection_id": conn_id,
            "sql": "SELECT 1 AS val",
        })
        assert r.status_code == 200

        # Background task runs async — give it time
        await asyncio.sleep(0.5)

        async with AsyncSession(engine) as session:
            result = await session.execute(select(QueryHistory))
            rows = result.scalars().all()

        assert len(rows) == 1, (
            f"Expected 1 history row after /run-sql, got {len(rows)}. "
            "This is the C1 regression — background task using closed session."
        )
        assert rows[0].status == "success"

    async def test_failed_query_writes_error_history(self, authed_client, fresh_db):
        """Failed /run-sql must write history with status=error."""
        c, conn_id = authed_client
        engine, _ = fresh_db

        r = await c.post("/api/query/run-sql", json={
            "connection_id": conn_id,
            "sql": "SELECT * FROM table_that_does_not_exist",
        })
        assert r.status_code == 400

        await asyncio.sleep(1.0)  # error path goes through thread pool + bg task

        async with AsyncSession(engine) as session:
            result = await session.execute(select(QueryHistory))
            rows = result.scalars().all()

        assert len(rows) == 1, f"No history rows written. Background task may have failed."
        assert rows[0].status == "error"
        assert rows[0].error_message is not None

    async def test_ask_with_mock_llm_writes_history(self, authed_client, fresh_db):
        """After /ask, query_history must contain the row."""
        c, conn_id = authed_client
        engine, _ = fresh_db

        mock_result = {
            "is_ambiguous": False, "clarification_question": None,
            "sql": "SELECT ArtistId FROM Artist LIMIT 1",
            "explanation": "test", "confidence": 0.9,
        }
        with patch("app.api.query.generate_sql", new=AsyncMock(return_value=mock_result)):
            r = await c.post("/api/query/ask", json={
                "connection_id": conn_id, "natural_query": "test",
            })
        assert r.status_code == 200

        await asyncio.sleep(0.5)

        async with AsyncSession(engine) as session:
            result = await session.execute(select(QueryHistory))
            rows = result.scalars().all()

        assert len(rows) == 1
        assert rows[0].status == "success"
        assert rows[0].natural_query == "test"

    async def test_session_turns_written_after_ask(self, authed_client, fresh_db):
        """After /ask, QuerySession.session_data must contain the turn."""
        c, conn_id = authed_client
        engine, _ = fresh_db

        mock_result = {
            "is_ambiguous": False, "clarification_question": None,
            "sql": "SELECT ArtistId FROM Artist LIMIT 1",
            "explanation": "test", "confidence": 0.9,
        }
        with patch("app.api.query.generate_sql", new=AsyncMock(return_value=mock_result)):
            r = await c.post("/api/query/ask", json={
                "connection_id": conn_id, "natural_query": "find artists",
            })
        sess_id = r.json()["session_id"]

        await asyncio.sleep(0.5)

        async with AsyncSession(engine) as session:
            result = await session.execute(
                select(QuerySession).where(QuerySession.id == sess_id)
            )
            qs = result.scalar_one_or_none()

        import json
        turns = json.loads(qs.session_data)
        assert len(turns) == 1, (
            f"Expected 1 session turn, got {len(turns)}. "
            "This is the C1 regression — append_turn using closed session."
        )
        assert turns[0]["user"] == "find artists"

    async def test_analytics_shows_data_after_query(self, authed_client, fresh_db):
        """Analytics must return non-zero counts after queries are run."""
        c, conn_id = authed_client

        await c.post("/api/query/run-sql", json={
            "connection_id": conn_id, "sql": "SELECT 1",
        })
        await asyncio.sleep(0.5)

        r = await c.get("/api/analytics/stats")
        assert r.status_code == 200
        data = r.json()
        assert data["total_queries"] >= 1, (
            "Analytics shows 0 queries even after /run-sql. "
            "Background task history persistence is broken."
        )


class TestAppendTurnStandaloneSession:
    """Unit tests for session_manager without a request context."""

    async def test_append_turn_standalone(self, fresh_db):
        """append_turn creates its own session — no need for a passed session."""
        engine, _ = fresh_db

        # Create a session row directly
        async with AsyncSession(engine) as session:
            from sqlalchemy import insert
            from app.db.database import QuerySession
            result = await session.execute(
                insert(QuerySession).values(
                    user_id=1, connection_id=1,
                    session_data="[]", turn_count=0,
                )
            )
            await session.commit()
            sess_id = result.inserted_primary_key[0]

        # Call append_turn with no external session — it creates its own
        await append_turn(sess_id, "test query", "SELECT 1", "1 row")
        await asyncio.sleep(0.1)

        async with AsyncSession(engine) as session:
            result = await session.execute(
                select(QuerySession).where(QuerySession.id == sess_id)
            )
            qs = result.scalar_one_or_none()

        import json
        turns = json.loads(qs.session_data)
        assert len(turns) == 1
        assert turns[0]["sql"] == "SELECT 1"

    async def test_clear_session_standalone(self, fresh_db):
        """clear_session creates its own session."""
        engine, _ = fresh_db

        async with AsyncSession(engine) as session:
            from sqlalchemy import insert
            from app.db.database import QuerySession
            import json
            result = await session.execute(
                insert(QuerySession).values(
                    user_id=1, connection_id=1,
                    session_data=json.dumps([{"user": "q", "sql": "SELECT 1"}]),
                    turn_count=1,
                )
            )
            await session.commit()
            sess_id = result.inserted_primary_key[0]

        await clear_session(sess_id, user_id=1)

        async with AsyncSession(engine) as session:
            result = await session.execute(
                select(QuerySession).where(QuerySession.id == sess_id)
            )
            qs = result.scalar_one_or_none()

        assert qs.session_data == "[]"
        assert qs.turn_count == 0
