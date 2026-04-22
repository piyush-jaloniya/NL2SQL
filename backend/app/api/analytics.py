"""
Analytics API.


"""
import asyncio
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.database import get_db, QueryHistory
from app.core.security import get_current_user
from app.services.cache import get_cache_stats

router = APIRouter()


@router.get("/stats")
async def usage_stats(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Overall usage statistics for the current user.
    """
    uid = current_user["user_id"]

    # Run all four DB queries and the Redis stat concurrently
    total_q      = select(func.count()).where(QueryHistory.user_id == uid)
    errors_q     = select(func.count()).where(QueryHistory.user_id == uid, QueryHistory.status == "error")
    avg_dur_q    = select(func.avg(QueryHistory.duration_ms)).where(
                       QueryHistory.user_id == uid, QueryHistory.status == "success")
    saved_q      = select(func.count()).where(
                       QueryHistory.user_id == uid, QueryHistory.saved_name.is_not(None))

    total_r = await db.execute(total_q)
    errors_r = await db.execute(errors_q)
    avg_dur_r = await db.execute(avg_dur_q)
    saved_r = await db.execute(saved_q)
    cache_info = await get_cache_stats()

    total_val = total_r.scalar() or 0
    error_val = errors_r.scalar() or 0

    return {
        "total_queries":      total_val,
        "successful_queries": total_val - error_val,
        "failed_queries":     error_val,
        "success_rate":       round((total_val - error_val) / total_val * 100, 1) if total_val else 0,
        "avg_duration_ms":    round(avg_dur_r.scalar() or 0),
        "saved_queries":      saved_r.scalar() or 0,
        "cache":              cache_info,
    }


@router.get("/errors")
async def error_log(
    limit: int = 50,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Recent failed queries with error messages for debugging."""
    result = await db.execute(
        select(QueryHistory)
        .where(
            QueryHistory.user_id == current_user["user_id"],
            QueryHistory.status == "error",
        )
        .order_by(QueryHistory.created_at.desc())
        .limit(limit)
    )
    rows = result.scalars().all()
    return {
        "count": len(rows),
        "errors": [
            {
                "id":            r.id,
                "natural_query": r.natural_query,
                "generated_sql": r.generated_sql,
                "error_message": r.error_message,
                "created_at":    r.created_at.isoformat(),
            }
            for r in rows
        ],
    }
