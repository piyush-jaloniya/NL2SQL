import logging
from pydantic_settings import BaseSettings
from typing import List

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    # ── App ───────────────────────────────────────────────────────────────────
    APP_NAME: str = "NL2SQL Query Engine"
    VERSION: str = "1.0.0"
    # PHASE 1 FIX C5: Default to False so production logs never expose credentials.
    # Set DEBUG=true in .env only for local development.
    DEBUG: bool = False

    # ── Auth ──────────────────────────────────────────────────────────────────
    # PHASE 2 FIX H6: Empty string default forces explicit .env configuration.
    # A warning is emitted at startup if not set. In production the app still
    # runs but tokens become invalid on every restart (intentionally documented).
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24    # 24 hours

    # ── Gemini ────────────────────────────────────────────────────────────────
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # ── App metadata DB (SQLite for dev, PostgreSQL for prod) ─────────────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./nl2sql.db"

    # ── Redis ─────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379"
    QUERY_CACHE_TTL: int = 300        # 5 min
    SCHEMA_CACHE_TTL: int = 3600      # 1 hour

    # ── Safety ────────────────────────────────────────────────────────────────
    MAX_QUERY_ROWS: int = 1000
    QUERY_TIMEOUT_SECONDS: int = 30
    RATE_LIMIT_PER_MINUTE: int = 20
    # PHASE 3 FIX I1: Maximum natural query length prevents LLM token abuse / DoS
    MAX_QUERY_LENGTH: int = 2000

    # ── Encryption ────────────────────────────────────────────────────────────
    FERNET_KEY: str = ""              # generate & set in .env

    # ── CORS ──────────────────────────────────────────────────────────────────
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
    ]

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()

# ── Startup warnings ──────────────────────────────────────────────────────────
# Run after settings are resolved so .env values are already loaded.

if not settings.SECRET_KEY:
    import secrets as _secrets
    settings.SECRET_KEY = _secrets.token_urlsafe(32)
    logger.warning(
        "SECRET_KEY not set in .env — generated ephemeral key. "
        "All JWT tokens will be invalidated on every server restart. "
        "Set SECRET_KEY in your .env file for production."
    )

if not settings.FERNET_KEY:
    logger.warning(
        "FERNET_KEY not set — using ephemeral Fernet key. "
        "Stored DB credentials will not survive a server restart. "
        "Set FERNET_KEY in your .env file for production."
    )

if not settings.GEMINI_API_KEY:
    logger.warning(
        "GEMINI_API_KEY not set — AI query features will be unavailable. "
        "Set GEMINI_API_KEY in your .env file."
    )

if settings.DEBUG:
    logger.warning(
        "DEBUG=true is set. SQL queries will be logged. "
        "Never use DEBUG=true in production — it exposes credentials in logs."
    )
