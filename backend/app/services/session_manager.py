"""
Session manager for multi-turn query conversations.

PHASE 1 FIX C1 (partial): append_turn and clear_session now create their own
DB sessions instead of accepting one from the caller. Background tasks in
FastAPI run AFTER the response is sent — by that point the request-scoped
session injected via Depends(get_db) has already been closed. Passing that
closed session to a background task causes InvalidRequestError. Each function
here is self-contained with its own AsyncSessionLocal() context.
"""
import json
import logging
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update
from app.db.database import QuerySession
import app.db.database as _db_mod

logger = logging.getLogger(__name__)


async def get_or_create_session(
    db: AsyncSession,
    user_id: int,
    connection_id: int,
    session_id: Optional[int] = None,
) -> tuple[int, list[dict]]:
    """
    Return (session_id, conversation_history).
    Creates a new session if session_id is None or not found.
    Uses the request-scoped session (safe — called during the request, not in bg task).
    """
    if session_id:
        result = await db.execute(
            select(QuerySession).where(
                QuerySession.id == session_id,
                QuerySession.user_id == user_id,
            )
        )
        session = result.scalar_one_or_none()
        if session:
            turns = json.loads(session.session_data or "[]")
            return session.id, turns

    result = await db.execute(
        insert(QuerySession).values(
            user_id=user_id,
            connection_id=connection_id,
            session_data="[]",
            turn_count=0,
        )
    )
    await db.commit()
    return result.inserted_primary_key[0], []


async def append_turn(
    session_id: int,
    user_query: str,
    sql: str,
    result_summary: Optional[str] = None,
) -> None:
    """
    Append a completed query turn to the session history.
    Keeps the last 10 turns to bound storage growth.

    PHASE 1 FIX C1: Creates its own session — safe to call from background tasks.
    """
    async with _db_mod.AsyncSessionLocal() as db:
        result = await db.execute(
            select(QuerySession).where(QuerySession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            logger.warning("append_turn: session %d not found", session_id)
            return

        turns: list[dict] = json.loads(session.session_data or "[]")
        turns.append({"user": user_query, "sql": sql, "result_summary": result_summary})
        turns = turns[-10:]

        await db.execute(
            update(QuerySession)
            .where(QuerySession.id == session_id)
            .values(session_data=json.dumps(turns), turn_count=len(turns))
        )
        await db.commit()


async def clear_session(session_id: int, user_id: int) -> None:
    """
    Reset a session's conversation history.
    PHASE 1 FIX C1: Creates its own session — safe to call from background tasks.
    """
    async with _db_mod.AsyncSessionLocal() as db:
        await db.execute(
            update(QuerySession)
            .where(QuerySession.id == session_id, QuerySession.user_id == user_id)
            .values(session_data="[]", turn_count=0)
        )
        await db.commit()
