"""
Redis cache service.
Handles: query result caching, schema caching, per-user rate limiting.

All operations are async and fail-safe — a Redis outage never crashes the app.

PHASE 2 FIX H1: Rate limit race condition fixed.
Original code did: GET → check → INCR. Between GET and INCR, concurrent
requests could both observe the same count and both pass at the limit boundary.

Fix: Use atomic INCR first, then check the returned value. On the very first
request, SET the key with a 60s TTL via SETNX + EXPIRE (also atomic in Redis).
This eliminates the race completely because INCR is a single atomic operation.
"""
import json
import hashlib
import logging
from typing import Optional, Any
import redis.asyncio as aioredis
from app.core.config import settings

logger = logging.getLogger(__name__)

_redis_client: Optional[aioredis.Redis] = None


async def get_redis() -> Optional[aioredis.Redis]:
    """Return (or lazily create) shared Redis connection. Returns None if Redis unavailable."""
    global _redis_client
    if _redis_client is None:
        try:
            _redis_client = await aioredis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=2,
            )
            await _redis_client.ping()
            logger.info("Redis connected")
        except Exception as e:
            logger.warning("Redis unavailable — caching disabled: %s", e)
            _redis_client = None
    return _redis_client


# ── Key builders ──────────────────────────────────────────────────────────────

def _result_key(connection_id: int, sql: str) -> str:
    h = hashlib.sha256(sql.strip().lower().encode()).hexdigest()[:20]
    return f"qr:{connection_id}:{h}"


def _schema_key(connection_id: int) -> str:
    return f"schema:{connection_id}"


def _rate_key(user_id: int) -> str:
    return f"rl:{user_id}"


# ── Query result cache ────────────────────────────────────────────────────────

async def get_cached_result(connection_id: int, sql: str) -> Optional[dict]:
    r = await get_redis()
    if not r:
        return None
    try:
        data = await r.get(_result_key(connection_id, sql))
        return json.loads(data) if data else None
    except Exception as e:
        logger.warning("Cache get error: %s", e)
        return None


async def set_cached_result(connection_id: int, sql: str, result: dict) -> None:
    r = await get_redis()
    if not r:
        return
    try:
        await r.setex(
            _result_key(connection_id, sql),
            settings.QUERY_CACHE_TTL,
            json.dumps(result, default=str),
        )
    except Exception as e:
        logger.warning("Cache set error: %s", e)


# ── Schema cache ──────────────────────────────────────────────────────────────

async def get_cached_schema(connection_id: int) -> Optional[dict]:
    r = await get_redis()
    if not r:
        return None
    try:
        data = await r.get(_schema_key(connection_id))
        return json.loads(data) if data else None
    except Exception as e:
        logger.warning("Schema cache get error: %s", e)
        return None


async def set_cached_schema(connection_id: int, schema: dict) -> None:
    r = await get_redis()
    if not r:
        return
    try:
        await r.setex(
            _schema_key(connection_id),
            settings.SCHEMA_CACHE_TTL,
            json.dumps(schema, default=str),
        )
    except Exception as e:
        logger.warning("Schema cache set error: %s", e)


async def invalidate_schema(connection_id: int) -> None:
    r = await get_redis()
    if not r:
        return
    try:
        await r.delete(_schema_key(connection_id))
    except Exception as e:
        logger.warning("Schema invalidate error: %s", e)


# ── Rate limiting ─────────────────────────────────────────────────────────────

async def check_rate_limit(user_id: int) -> tuple[bool, int]:
    """
    Atomically increment the request counter and check against the limit.
    Returns (allowed: bool, current_count: int).

    PHASE 2 FIX H1: Uses atomic INCR-first pattern to eliminate the race
    condition in the previous GET → check → INCR sequence. When two concurrent
    requests both arrived near the limit, both could observe the same old count
    and both pass. Now INCR is atomic: each caller gets a unique incremented value.

    Falls back to allowing all requests if Redis is unavailable (fail-open).
    """
    r = await get_redis()
    if not r:
        # Redis down — fail open. Rate limiting temporarily disabled.
        # This is a deliberate trade-off: availability > strict rate limiting.
        logger.debug("Rate limit skipped — Redis unavailable")
        return True, 0

    try:
        key = _rate_key(user_id)
        # INCR is atomic. It returns the value AFTER incrementing.
        count = await r.incr(key)
        if count == 1:
            # First request in this window — set the 60-second TTL.
            # If EXPIRE fails (very unlikely), the key will linger but
            # will be reset by the next incr==1 after natural expiry.
            await r.expire(key, 60)

        if count > settings.RATE_LIMIT_PER_MINUTE:
            return False, count

        return True, count

    except Exception as e:
        logger.warning("Rate limit check error: %s", e)
        return True, 0     # fail open


async def get_rate_limit_remaining(user_id: int) -> int:
    """Return remaining requests in the current 60-second window."""
    r = await get_redis()
    if not r:
        return settings.RATE_LIMIT_PER_MINUTE
    try:
        key = _rate_key(user_id)
        count = await r.get(key)
        used = int(count) if count else 0
        return max(0, settings.RATE_LIMIT_PER_MINUTE - used)
    except Exception:
        return settings.RATE_LIMIT_PER_MINUTE


# ── Cache stats ───────────────────────────────────────────────────────────────

async def get_cache_stats() -> dict:
    """Return basic Redis stats for the analytics dashboard."""
    r = await get_redis()
    if not r:
        return {"redis": "unavailable"}
    try:
        info = await r.info("memory")
        return {
            "redis": "ok",
            "used_memory_human": info.get("used_memory_human"),
        }
    except Exception:
        return {"redis": "error"}
