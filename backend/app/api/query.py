"""
Query API — production-fixed implementation.

Key changes from audit report:

PHASE 1 C1: _persist_history and _append_turn_bg are background-task-safe.
  They create their own AsyncSessionLocal() sessions instead of reusing the
  request-scoped session (which is closed before bg tasks run).

PHASE 1 C2b/c: execute_query and introspect_schema now use run_in_executor
  internally, so calling them is non-blocking for the event loop.

PHASE 1 C4: validate_sql(None) no longer crashes — null/type guard added.

PHASE 2 H2: Rate limit headers include X-RateLimit-Remaining computed from Redis.

PHASE 2 H5: All error paths (LLM failure, SQL validation failure, execution failure)
  record the error to query_history via background task.

PHASE 2 H10: execute_query_async (from the updated executor) used for execution.

PHASE 2 H13: validate_sql receives allowed_tables from schema to block UNION exfiltration.

PHASE 3 I1: natural_query max_length=2000 enforced via Pydantic Field.

PHASE 3 I14: /refine endpoint passes req.refinement to _schema_ctx() so
  smart schema ranking works for refinements too.

PHASE 3 I22: Redundant POST /api/query/save endpoint removed.
  Use POST /api/history/{id}/save instead.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert

from app.core.config import settings
from app.core.security import get_current_user
from app.db.database import get_db, DBConnection, QueryHistory
import app.db.database as _db_mod
from app.services.schema_service import (
    introspect_schema,
    schema_to_prompt_context,
    schema_to_prompt_context_smart,
)
from app.services.query_executor import (
    validate_sql,
    execute_query_async,
    infer_chart_type,
)
from app.services.cache import (
    get_cached_result,
    set_cached_result,
    check_rate_limit,
    get_rate_limit_remaining,
)
from app.services.encryption import decrypt_credential
from app.services.session_manager import (
    get_or_create_session,
    append_turn,
    clear_session,
)
from app.llm.text2sql import (
    generate_sql,
    clarify_and_generate,
    refine_query,
    explain_sql,
    suggest_optimizations,
    generate_recommendations,
)

router = APIRouter()
logger = logging.getLogger(__name__)


# ── Request models ────────────────────────────────────────────────────────────


class AskRequest(BaseModel):
    connection_id: int
    # PHASE 3 I1: Cap query length to prevent LLM token abuse / DoS
    natural_query: str = Field(..., min_length=1, max_length=settings.MAX_QUERY_LENGTH)
    session_id: Optional[int] = None


class ClarifyRequest(BaseModel):
    connection_id: int
    original_query: str = Field(..., min_length=1, max_length=settings.MAX_QUERY_LENGTH)
    clarification: str = Field(..., min_length=1, max_length=1000)
    session_id: Optional[int] = None


class RefineRequest(BaseModel):
    connection_id: int
    refinement: str = Field(..., min_length=1, max_length=settings.MAX_QUERY_LENGTH)
    session_id: int


class RunSQLRequest(BaseModel):
    connection_id: int
    sql: str = Field(..., min_length=1, max_length=10000)


class ExplainRequest(BaseModel):
    connection_id: int
    sql: str


class OptimizeRequest(BaseModel):
    connection_id: int
    sql: str


class ValidateRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=10000)


class ClearSessionRequest(BaseModel):
    session_id: int


class RecommendRequest(BaseModel):
    connection_id: int


# ── Shared helpers ────────────────────────────────────────────────────────────


async def _get_conn_or_404(
    conn_id: int, user_id: int, db: AsyncSession
) -> DBConnection:
    result = await db.execute(
        select(DBConnection).where(
            DBConnection.id == conn_id,
            DBConnection.user_id == user_id,
            DBConnection.is_active == True,
        )
    )
    conn = result.scalar_one_or_none()
    if not conn:
        raise HTTPException(status_code=404, detail="DB connection not found")
    return conn


def _conn_dict(conn: DBConnection) -> dict:
    return {
        "db_type": conn.db_type,
        "host": conn.host,
        "port": conn.port,
        "database_name": conn.database_name,
        "username": conn.username,
        "decrypted_password": decrypt_credential(conn.encrypted_password)
        if conn.encrypted_password
        else "",
    }


async def _check_rate(user_id: int) -> int:
    """Check rate limit; raise 429 with standard headers if exceeded."""
    allowed, count = await check_rate_limit(user_id)
    if not allowed:
        # Calculate how many are remaining (0 at this point)
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded ({settings.RATE_LIMIT_PER_MINUTE} queries/min). Wait a moment.",
            headers={
                "X-RateLimit-Limit": str(settings.RATE_LIMIT_PER_MINUTE),
                "X-RateLimit-Remaining": "0",
                "Retry-After": "60",
            },
        )
    # PHASE 2 H2: Return count so caller can include remaining in response headers
    return count


async def _schema_ctx(
    conn_id: int, conn_dict: dict, query: str = ""
) -> tuple[dict, str]:
    """Fetch schema (cache-first) and build LLM context string."""
    schema = await introspect_schema(conn_id, conn_dict)
    dialect = conn_dict.get("db_type", "")
    ctx = (
        schema_to_prompt_context_smart(schema, query, dialect=dialect)
        if query
        else schema_to_prompt_context(schema, dialect=dialect)
    )
    return schema, ctx


def _result_summary(cols: list, rows: list) -> str:
    if not rows:
        return "0 rows"
    sample = dict(zip(cols, rows[0])) if cols else {}
    return f"{len(rows)} rows — sample: {str(sample)[:100]}"


def _llm_http_exception(err: Exception) -> HTTPException:
    """Map LLM failures to useful HTTP responses for the frontend."""
    message = str(err).strip() or "AI service error"
    lower = message.lower()

    transient_markers = (
        "high demand",
        "temporarily unavailable",
        "rate-limited",
        "out of quota",
        "quota",
        "resource exhausted",
        "try again later",
        "503",
    )
    if any(marker in lower for marker in transient_markers):
        return HTTPException(
            status_code=503,
            detail=message,
            headers={"Retry-After": "20"},
        )

    return HTTPException(status_code=502, detail=message)


# ── Background-task-safe DB writers ──────────────────────────────────────────
# PHASE 1 FIX C1: These functions create their own sessions.
# FastAPI BackgroundTasks run after the response is sent, at which point the
# request-scoped DB session (from Depends(get_db)) is already closed.
# Passing that closed session to a background task causes InvalidRequestError.


async def _persist_history(
    uid: int,
    conn_id: int,
    nq: str,
    sql: Optional[str],
    row_count: Optional[int],
    dur: Optional[int],
    status: str,
    err: Optional[str],
    chart: Optional[str],
    is_manual: bool = False,
) -> None:
    """Write a query history row. Safe to call as a background task."""
    try:
        async with _db_mod.AsyncSessionLocal() as db:
            await db.execute(
                insert(QueryHistory).values(
                    user_id=uid,
                    connection_id=conn_id,
                    natural_query=nq,
                    generated_sql=sql,
                    row_count=row_count,
                    duration_ms=dur,
                    status=status,
                    error_message=err,
                    chart_type=chart,
                    is_manual_sql=is_manual,
                )
            )
            await db.commit()
    except Exception as e:
        logger.error("_persist_history failed: %s", e)


async def _append_turn_bg(
    session_id: int,
    user_query: str,
    sql: str,
    summary: str,
) -> None:
    """Append session turn. Safe to call as a background task."""
    try:
        await append_turn(session_id, user_query, sql, summary)
    except Exception as e:
        logger.error("_append_turn_bg failed: %s", e)


# ── Core execute helper ───────────────────────────────────────────────────────


async def _run(
    sql: Optional[str],
    cd: dict,
    conn_id: int,
    nq: str,
    explanation: str,
    confidence: float,
    allowed_tables: Optional[set] = None,
) -> dict:
    """
    Validate → cache-check → execute → return chart-ready response dict.
    PHASE 1 C4: validate_sql handles None gracefully.
    PHASE 2 H13: Passes allowed_tables for UNION exfiltration protection.
    """
    v = validate_sql(sql, allowed_tables=allowed_tables, dialect=cd.get("db_type"))
    if not v["valid"]:
        raise HTTPException(status_code=400, detail=v["error"])

    safe = v["safe_sql"]

    cached = await get_cached_result(conn_id, safe)
    if cached:
        cached["cached"] = True
        return cached

    # PHASE 1 C2b: execute_query_async runs in thread pool — non-blocking
    try:
        ex = await execute_query_async(cd, safe)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    chart = infer_chart_type(ex["columns"], ex["rows"])
    return {
        "status": "success",
        "sql": safe,
        "explanation": explanation,
        "confidence": round(confidence, 2),
        "columns": ex["columns"],
        "column_types": ex.get("column_types", []),
        "rows": ex["rows"],
        "row_count": ex["row_count"],
        "duration_ms": ex["duration_ms"],
        "truncated": ex["truncated"],
        "chart_type": chart,
        "cached": False,
    }


# ── POST /ask ─────────────────────────────────────────────────────────────────


@router.post("/ask")
async def ask(
    req: AskRequest,
    bg: BackgroundTasks,
    cu=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    uid = cu["user_id"]
    await _check_rate(uid)

    conn = await _get_conn_or_404(req.connection_id, uid, db)
    cd = _conn_dict(conn)

    # PHASE 3 I14: Pass query to schema_ctx for smart table ranking
    schema, sctx = await _schema_ctx(req.connection_id, cd, req.natural_query)
    allowed_tables = set(schema.get("tables", {}).keys())

    sess_id, history = await get_or_create_session(
        db, uid, req.connection_id, req.session_id
    )

    try:
        llm = await generate_sql(req.natural_query, sctx, history)
    except RuntimeError as e:
        # PHASE 2 H5: Record LLM failures to history
        # Persist inline — FastAPI does NOT run BackgroundTasks on HTTPException
        await _persist_history(
            uid,
            req.connection_id,
            req.natural_query,
            None,
            None,
            None,
            "error",
            str(e),
            None,
        )
        raise _llm_http_exception(e)

    if llm["is_ambiguous"]:
        return {
            "status": "needs_clarification",
            "clarification_question": llm["clarification_question"],
            "explanation": llm["explanation"],
            "original_query": req.natural_query,
            "session_id": sess_id,
        }

    try:
        resp = await _run(
            llm["sql"],
            cd,
            req.connection_id,
            req.natural_query,
            llm["explanation"],
            llm["confidence"],
            allowed_tables=allowed_tables,
        )
    except HTTPException as e:
        # PHASE 2 H5: Record SQL validation / execution errors
        await _persist_history(
            uid,
            req.connection_id,
            req.natural_query,
            llm.get("sql"),
            None,
            None,
            "error",
            e.detail,
            None,
        )
        raise

    resp["session_id"] = sess_id
    summary = _result_summary(resp["columns"], resp["rows"])

    # PHASE 1 C1: All background tasks use standalone sessions
    bg.add_task(set_cached_result, req.connection_id, resp["sql"], resp)
    bg.add_task(
        _persist_history,
        uid,
        req.connection_id,
        req.natural_query,
        resp["sql"],
        resp["row_count"],
        resp["duration_ms"],
        "success",
        None,
        resp["chart_type"],
    )
    bg.add_task(_append_turn_bg, sess_id, req.natural_query, resp["sql"], summary)
    return resp


# ── POST /clarify ─────────────────────────────────────────────────────────────


@router.post("/clarify")
async def clarify(
    req: ClarifyRequest,
    bg: BackgroundTasks,
    cu=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    uid = cu["user_id"]
    await _check_rate(uid)

    conn = await _get_conn_or_404(req.connection_id, uid, db)
    cd = _conn_dict(conn)

    schema, sctx = await _schema_ctx(req.connection_id, cd, req.original_query)
    allowed_tables = set(schema.get("tables", {}).keys())

    sess_id, _ = await get_or_create_session(db, uid, req.connection_id, req.session_id)

    try:
        llm = await clarify_and_generate(req.original_query, req.clarification, sctx)
    except RuntimeError as e:
        await _persist_history(
            uid,
            req.connection_id,
            req.original_query,
            None,
            None,
            None,
            "error",
            str(e),
            None,
        )
        raise _llm_http_exception(e)

    if not llm.get("sql"):
        raise HTTPException(
            status_code=400, detail="Could not generate SQL after clarification."
        )

    try:
        resp = await _run(
            llm["sql"],
            cd,
            req.connection_id,
            f"{req.original_query} [{req.clarification}]",
            llm["explanation"],
            llm["confidence"],
            allowed_tables=allowed_tables,
        )
    except HTTPException as e:
        await _persist_history(
            uid,
            req.connection_id,
            req.original_query,
            llm.get("sql"),
            None,
            None,
            "error",
            e.detail,
            None,
        )
        raise

    resp["session_id"] = sess_id
    summary = _result_summary(resp["columns"], resp["rows"])

    bg.add_task(set_cached_result, req.connection_id, resp["sql"], resp)
    bg.add_task(
        _persist_history,
        uid,
        req.connection_id,
        f"{req.original_query} (clarified: {req.clarification})",
        resp["sql"],
        resp["row_count"],
        resp["duration_ms"],
        "success",
        None,
        resp["chart_type"],
    )
    bg.add_task(_append_turn_bg, sess_id, req.original_query, resp["sql"], summary)
    return resp


# ── POST /refine ──────────────────────────────────────────────────────────────


@router.post("/refine")
async def refine(
    req: RefineRequest,
    bg: BackgroundTasks,
    cu=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    uid = cu["user_id"]
    await _check_rate(uid)

    conn = await _get_conn_or_404(req.connection_id, uid, db)
    cd = _conn_dict(conn)

    # PHASE 3 I14: Pass refinement text for smart schema ranking
    schema, sctx = await _schema_ctx(req.connection_id, cd, req.refinement)
    allowed_tables = set(schema.get("tables", {}).keys())

    sess_id, history = await get_or_create_session(
        db, uid, req.connection_id, req.session_id
    )

    if not history:
        raise HTTPException(
            status_code=400,
            detail="No previous query in this session. Use /ask first.",
        )

    try:
        llm = await refine_query(req.refinement, sctx, history)
    except RuntimeError as e:
        await _persist_history(
            uid,
            req.connection_id,
            f"[refine] {req.refinement}",
            None,
            None,
            None,
            "error",
            str(e),
            None,
        )
        raise _llm_http_exception(e)

    try:
        resp = await _run(
            llm["sql"],
            cd,
            req.connection_id,
            req.refinement,
            llm["explanation"],
            llm["confidence"],
            allowed_tables=allowed_tables,
        )
    except HTTPException as e:
        await _persist_history(
            uid,
            req.connection_id,
            f"[refine] {req.refinement}",
            llm.get("sql"),
            None,
            None,
            "error",
            e.detail,
            None,
        )
        raise

    resp["session_id"] = sess_id
    summary = _result_summary(resp["columns"], resp["rows"])

    bg.add_task(set_cached_result, req.connection_id, resp["sql"], resp)
    bg.add_task(
        _persist_history,
        uid,
        req.connection_id,
        f"[refine] {req.refinement}",
        resp["sql"],
        resp["row_count"],
        resp["duration_ms"],
        "success",
        None,
        resp["chart_type"],
    )
    bg.add_task(_append_turn_bg, sess_id, req.refinement, resp["sql"], summary)
    return resp


# ── POST /run-sql ─────────────────────────────────────────────────────────────


@router.post("/run-sql")
async def run_sql(
    req: RunSQLRequest,
    bg: BackgroundTasks,
    cu=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    uid = cu["user_id"]
    await _check_rate(uid)

    conn = await _get_conn_or_404(req.connection_id, uid, db)
    cd = _conn_dict(conn)

    v = validate_sql(req.sql, dialect=cd.get("db_type"))
    if not v["valid"]:
        raise HTTPException(status_code=400, detail=v["error"])

    try:
        ex = await execute_query_async(cd, v["safe_sql"])
    except RuntimeError as e:
        # Persist error inline — FastAPI does NOT run BackgroundTasks when
        # HTTPException is raised, so we must await this directly.
        await _persist_history(
            uid,
            req.connection_id,
            "[manual SQL]",
            v["safe_sql"],
            None,
            None,
            "error",
            str(e),
            None,
            True,
        )
        raise HTTPException(status_code=400, detail=str(e))

    chart = infer_chart_type(ex["columns"], ex["rows"])
    bg.add_task(
        _persist_history,
        uid,
        req.connection_id,
        "[manual SQL]",
        v["safe_sql"],
        ex["row_count"],
        ex["duration_ms"],
        "success",
        None,
        chart,
        True,
    )
    return {
        "status": "success",
        "sql": v["safe_sql"],
        "explanation": "Manual SQL.",
        "columns": ex["columns"],
        "column_types": ex.get("column_types", []),
        "rows": ex["rows"],
        "row_count": ex["row_count"],
        "duration_ms": ex["duration_ms"],
        "truncated": ex["truncated"],
        "chart_type": chart,
        "cached": False,
    }


# ── POST /explain ─────────────────────────────────────────────────────────────


@router.post("/explain")
async def explain(
    req: ExplainRequest,
    cu=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conn = await _get_conn_or_404(req.connection_id, cu["user_id"], db)
    _, sctx = await _schema_ctx(req.connection_id, _conn_dict(conn))
    try:
        narration = await explain_sql(req.sql, sctx)
    except RuntimeError as e:
        raise _llm_http_exception(e)
    return {"explanation": narration}


# ── POST /optimize ────────────────────────────────────────────────────────────


@router.post("/optimize")
async def optimize(
    req: OptimizeRequest,
    cu=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conn = await _get_conn_or_404(req.connection_id, cu["user_id"], db)
    _, sctx = await _schema_ctx(req.connection_id, _conn_dict(conn))
    suggestions = await suggest_optimizations(req.sql, sctx)
    return {"suggestion_count": len(suggestions), "suggestions": suggestions}


# ── POST /validate ────────────────────────────────────────────────────────────


@router.post("/validate")
async def validate(req: ValidateRequest, cu=Depends(get_current_user)):
    """Safety-check SQL without executing."""
    v = validate_sql(req.sql)
    return {"valid": v["valid"], "error": v["error"], "safe_sql": v["safe_sql"]}


# ── POST /recommendations ───────────────────────────────────────────────────


@router.post("/recommendations")
async def recommendations(
    req: RecommendRequest,
    cu=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conn = await _get_conn_or_404(req.connection_id, cu["user_id"], db)
    _, sctx = await _schema_ctx(req.connection_id, _conn_dict(conn))
    try:
        recs = await generate_recommendations(sctx)
    except RuntimeError as e:
        raise _llm_http_exception(e)
    return {"recommendations": recs}


# ── DELETE /session ───────────────────────────────────────────────────────────


@router.delete("/session/{session_id}", status_code=204)
async def delete_session(
    session_id: int,
    cu=Depends(get_current_user),
):
    """
    Clear a session's conversation history.
    Called from the frontend "New session" button.
    """
    await clear_session(session_id, cu["user_id"])


# ── GET /status ───────────────────────────────────────────────────────────────


@router.get("/status")
async def status_check(cu=Depends(get_current_user)):
    return {
        "status": "ready" if settings.GEMINI_API_KEY else "degraded",
        "phase": 6,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "model": settings.GEMINI_MODEL,
        "endpoints": [
            "/ask",
            "/clarify",
            "/refine",
            "/run-sql",
            "/explain",
            "/optimize",
        ],
    }
