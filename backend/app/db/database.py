from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean
from app.core.config import settings


# ── Timezone-aware UTC default ─────────────────────────────────────────────────
# PHASE 3 FIX I2: Use timezone-aware timestamps throughout.
# All DateTime columns use UTC; serialised to ISO 8601 with 'Z' suffix.

def _utcnow() -> datetime:
    """Return current UTC time as a timezone-aware datetime."""
    return datetime.now(timezone.utc)


# ── Engine ─────────────────────────────────────────────────────────────────────
# PHASE 1 FIX C3: check_same_thread is a SQLite-only connect_arg.
# PostgreSQL/MySQL drivers raise TypeError when this kwarg is passed to them.
# Conditionally apply it based on the configured database URL.

def _make_connect_args() -> dict:
    if settings.DATABASE_URL.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


engine = create_async_engine(
    settings.DATABASE_URL,
    # Only echo SQL in DEBUG mode — prevents credential leakage in production logs.
    echo=settings.DEBUG,
    connect_args=_make_connect_args(),
)

AsyncSessionLocal = sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


# ── Base ───────────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ── Models ─────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id         = Column(Integer, primary_key=True, index=True)
    email      = Column(String(255), unique=True, index=True, nullable=False)
    hashed_pw  = Column(String(255), nullable=False)
    is_active  = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email}>"


class DBConnection(Base):
    __tablename__ = "db_connections"

    id                 = Column(Integer, primary_key=True, index=True)
    user_id            = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name               = Column(String(100), nullable=False)
    db_type            = Column(String(20), nullable=False)           # postgresql | mysql | sqlite
    host               = Column(String(255), nullable=True)
    port               = Column(Integer, nullable=True)
    database_name      = Column(String(255), nullable=False)
    username           = Column(String(255), nullable=True)
    encrypted_password = Column(Text, nullable=True)                  # Fernet-encrypted
    ssl_mode           = Column(String(20), nullable=True)
    is_active          = Column(Boolean, default=True)
    last_tested_at     = Column(DateTime(timezone=True), nullable=True)
    test_status        = Column(String(20), nullable=True)            # ok | error | untested
    created_at         = Column(DateTime(timezone=True), default=_utcnow)
    updated_at         = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class QueryHistory(Base):
    __tablename__ = "query_history"

    id              = Column(Integer, primary_key=True, index=True)
    user_id         = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    connection_id   = Column(Integer, ForeignKey("db_connections.id", ondelete="SET NULL"), nullable=True)
    natural_query   = Column(Text, nullable=False)
    generated_sql   = Column(Text, nullable=True)
    row_count       = Column(Integer, nullable=True)
    duration_ms     = Column(Integer, nullable=True)
    status          = Column(String(20), default="success")           # success | error | timeout | blocked
    error_message   = Column(Text, nullable=True)
    chart_type      = Column(String(20), nullable=True)
    saved_name      = Column(String(200), nullable=True)
    is_manual_sql   = Column(Boolean, default=False)
    created_at      = Column(DateTime(timezone=True), default=_utcnow, index=True)


class QuerySession(Base):
    """Stores multi-turn conversation history for contextual follow-up queries."""
    __tablename__ = "query_sessions"

    id            = Column(Integer, primary_key=True, index=True)
    user_id       = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    connection_id = Column(Integer, ForeignKey("db_connections.id", ondelete="SET NULL"), nullable=True)
    session_data  = Column(Text, default="[]")   # JSON array of {user, sql, result_summary}
    turn_count    = Column(Integer, default=0)
    created_at    = Column(DateTime(timezone=True), default=_utcnow)
    updated_at    = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class DashboardItem(Base):
    __tablename__ = "dashboard_items"

    id            = Column(Integer, primary_key=True, index=True)
    user_id       = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    connection_id = Column(Integer, ForeignKey("db_connections.id", ondelete="CASCADE"), nullable=False)
    title         = Column(String(200), nullable=False)
    generated_sql = Column(Text, nullable=False)
    chart_type    = Column(String(20), nullable=False)
    x_axis_col = Column(String(100), nullable=True)
    y_axis_col = Column(String(100), nullable=True)
    grid_x     = Column(Integer, default=0)
    grid_y     = Column(Integer, default=0)
    grid_w     = Column(Integer, default=6)
    grid_h     = Column(Integer, default=4)
    created_at = Column(DateTime(timezone=True), default=_utcnow)


# ── Helpers ────────────────────────────────────────────────────────────────────

async def init_db() -> None:
    """Create all tables on startup (idempotent)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db():
    """FastAPI dependency — yields an async DB session per request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
