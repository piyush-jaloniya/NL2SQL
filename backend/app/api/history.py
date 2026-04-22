from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, delete

from app.db.database import get_db, QueryHistory
from app.core.security import get_current_user

router = APIRouter()


class HistoryItem(BaseModel):
    id: int
    natural_query: str
    generated_sql: Optional[str]
    row_count: Optional[int]
    duration_ms: Optional[int]
    status: str
    chart_type: Optional[str]
    saved_name: Optional[str]
    is_manual_sql: bool
    created_at: str


class SaveRequest(BaseModel):
    name: str


@router.get("/", response_model=List[HistoryItem])
async def get_history(
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    status: Optional[str] = None,
    connection_id: Optional[int] = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Paginated query history with optional filters."""
    query = (
        select(QueryHistory)
        .where(QueryHistory.user_id == current_user["user_id"])
        .order_by(QueryHistory.created_at.desc())
    )
    if status:
        query = query.where(QueryHistory.status == status)
    if connection_id:
        query = query.where(QueryHistory.connection_id == connection_id)

    result = await db.execute(query.limit(limit).offset(offset))
    rows = result.scalars().all()

    return [
        HistoryItem(
            id=r.id,
            natural_query=r.natural_query,
            generated_sql=r.generated_sql,
            row_count=r.row_count,
            duration_ms=r.duration_ms,
            status=r.status,
            chart_type=r.chart_type,
            saved_name=r.saved_name,
            is_manual_sql=r.is_manual_sql,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


@router.get("/saved", response_model=List[HistoryItem])
async def get_saved_queries(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return all bookmarked (named) queries."""
    result = await db.execute(
        select(QueryHistory)
        .where(
            QueryHistory.user_id == current_user["user_id"],
            QueryHistory.saved_name.is_not(None),
        )
        .order_by(QueryHistory.created_at.desc())
    )
    rows = result.scalars().all()
    return [
        HistoryItem(
            id=r.id,
            natural_query=r.natural_query,
            generated_sql=r.generated_sql,
            row_count=r.row_count,
            duration_ms=r.duration_ms,
            status=r.status,
            chart_type=r.chart_type,
            saved_name=r.saved_name,
            is_manual_sql=r.is_manual_sql,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


@router.post("/{history_id}/save")
async def save_query(
    history_id: int,
    req: SaveRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Bookmark a history entry with a custom name."""
    result = await db.execute(
        select(QueryHistory).where(
            QueryHistory.id == history_id,
            QueryHistory.user_id == current_user["user_id"],
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="History entry not found")

    await db.execute(
        update(QueryHistory)
        .where(QueryHistory.id == history_id)
        .values(saved_name=req.name)
    )
    await db.commit()
    return {"saved": True, "name": req.name}


@router.delete("/{history_id}/save")
async def unsave_query(
    history_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove bookmark from a history entry."""
    await db.execute(
        update(QueryHistory)
        .where(
            QueryHistory.id == history_id,
            QueryHistory.user_id == current_user["user_id"],
        )
        .values(saved_name=None)
    )
    await db.commit()
    return {"unsaved": True}


@router.delete("/")
async def clear_history(
    type: Optional[str] = Query(default=None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Clear query history for the current user."""
    query = delete(QueryHistory).where(QueryHistory.user_id == current_user["user_id"])
    if type == "error":
        query = query.where(QueryHistory.status == "error")
    
    await db.execute(query)
    await db.commit()
    return {"cleared": True}
