"""
Connections API.

PHASE 1 FIX C2d: test_connection_endpoint now calls check_connection_async()
which runs the blocking socket I/O in a thread pool instead of blocking the
event loop for up to 8 seconds.

PHASE 2 FIX H7: db_type is validated as an enum — only sqlite, postgresql,
mysql are accepted. Invalid values are rejected at the Pydantic validation
layer before any DB write.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update

from app.db.database import get_db, DBConnection
from app.core.security import get_current_user
from app.services.encryption import encrypt_credential, decrypt_credential
from app.services.schema_service import check_connection_async, introspect_schema
from app.services.cache import invalidate_schema

router = APIRouter()


# ── Enum validation ───────────────────────────────────────────────────────────

class DBType(str, Enum):
    """Supported database types. Unknown types are rejected at validation."""
    sqlite     = "sqlite"
    postgresql = "postgresql"
    mysql      = "mysql"


# ── Schemas ───────────────────────────────────────────────────────────────────

class ConnectionCreate(BaseModel):
    name:          str = Field(..., min_length=1, max_length=100)
    db_type:       DBType          # validated enum — rejects oracle, mssql, etc.
    host:          Optional[str]  = None
    port:          Optional[int]  = None
    database_name: str = Field(..., min_length=1, max_length=255)
    username:      Optional[str]  = None
    password:      Optional[str]  = None


class ConnectionResponse(BaseModel):
    id:             int
    name:           str
    db_type:        str
    host:           Optional[str]
    port:           Optional[int]
    database_name:  str
    username:       Optional[str]
    test_status:    Optional[str]
    last_tested_at: Optional[datetime]
    created_at:     datetime


class TestResult(BaseModel):
    ok:          bool
    error:       Optional[str]
    table_count: int


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_conn_or_404(conn_id: int, user_id: int, db: AsyncSession) -> DBConnection:
    result = await db.execute(
        select(DBConnection).where(
            DBConnection.id == conn_id,
            DBConnection.user_id == user_id,
            DBConnection.is_active == True,
        )
    )
    conn = result.scalar_one_or_none()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")
    return conn


def _conn_to_dict(conn: DBConnection) -> dict:
    """Build a plain dict with decrypted password for service calls."""
    return {
        "db_type":            conn.db_type,
        "host":               conn.host,
        "port":               conn.port,
        "database_name":      conn.database_name,
        "username":           conn.username,
        "decrypted_password": (
            decrypt_credential(conn.encrypted_password)
            if conn.encrypted_password else ""
        ),
    }


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/", response_model=List[ConnectionResponse])
async def list_connections(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all active DB connections for the current user."""
    result = await db.execute(
        select(DBConnection)
        .where(DBConnection.user_id == current_user["user_id"], DBConnection.is_active == True)
        .order_by(DBConnection.created_at.desc())
    )
    conns = result.scalars().all()
    return [
        ConnectionResponse(
            id=c.id, name=c.name, db_type=c.db_type,
            host=c.host, port=c.port, database_name=c.database_name,
            username=c.username, test_status=c.test_status,
            last_tested_at=c.last_tested_at, created_at=c.created_at,
        )
        for c in conns
    ]


@router.post("/", status_code=201)
async def create_connection(
    req: ConnectionCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a new DB connection. Password stored Fernet-encrypted."""
    encrypted_pw = encrypt_credential(req.password) if req.password else None
    result = await db.execute(
        insert(DBConnection).values(
            user_id=current_user["user_id"],
            name=req.name,
            db_type=req.db_type.value,  # store enum value (string)
            host=req.host,
            port=req.port,
            database_name=req.database_name,
            username=req.username,
            encrypted_password=encrypted_pw,
            test_status="untested",
        )
    )
    await db.commit()
    return {"id": result.inserted_primary_key[0], "message": "Connection created"}


@router.post("/{conn_id}/test", response_model=TestResult)
async def test_connection_endpoint(
    conn_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Test connectivity to a saved DB connection.
    PHASE 1 FIX C2d: Uses check_connection_async() — non-blocking.
    """
    conn = await _get_conn_or_404(conn_id, current_user["user_id"], db)
    conn_dict = _conn_to_dict(conn)

    # Run the blocking TCP connect + inspector in a thread pool
    result = await check_connection_async(conn_dict)

    await db.execute(
        update(DBConnection)
        .where(DBConnection.id == conn_id)
        .values(
            test_status="ok" if result["ok"] else "error",
            last_tested_at=datetime.now(timezone.utc),
        )
    )
    await db.commit()
    return TestResult(**result)


@router.get("/{conn_id}/schema")
async def get_schema(
    conn_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the full introspected schema (Redis cache-first)."""
    conn = await _get_conn_or_404(conn_id, current_user["user_id"], db)
    return await introspect_schema(conn_id, _conn_to_dict(conn))


@router.delete("/{conn_id}", status_code=204)
async def delete_connection(
    conn_id: int,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete a connection and invalidate its schema cache."""
    await _get_conn_or_404(conn_id, current_user["user_id"], db)
    await db.execute(
        update(DBConnection)
        .where(DBConnection.id == conn_id, DBConnection.user_id == current_user["user_id"])
        .values(is_active=False)
    )
    await db.commit()
    background_tasks.add_task(invalidate_schema, conn_id)
