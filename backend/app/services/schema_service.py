"""
Schema introspection service.

PHASE 1 FIX C2c: _introspect_live() is synchronous SQLAlchemy Inspector I/O.
Calling it directly from introspect_schema() (an async function) blocked the
event loop for the full introspection time (1–30s on large DBs).
The sync work now runs in a dedicated thread pool via run_in_executor.

PHASE 3 FIX (row count): _safe_row_count was opening a new DB connection per
table. Now a single connection is reused for all COUNT queries.

PHASE 3 FIX (NullPool): check_connection and _introspect_live use NullPool
to avoid creating unnecessary connection pools for one-shot engines.
"""
import asyncio
import functools
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import NullPool
from app.services.cache import get_cached_schema, set_cached_schema

logger = logging.getLogger(__name__)

# Dedicated thread pool for schema introspection I/O
_schema_executor = ThreadPoolExecutor(max_workers=5, thread_name_prefix="schema")


# ── Connection URL builder ────────────────────────────────────────────────────

def build_connection_url(conn: dict) -> str:
    """
    Build a SQLAlchemy connection URL from a connection dict.
    Raises ValueError for unsupported db_type values.
    """
    db_type = conn["db_type"]

    if db_type == "sqlite":
        return f"sqlite:///{conn['database_name']}"

    if db_type == "postgresql":
        pw   = conn.get("decrypted_password", "")
        user = conn.get("username", "")
        host = conn.get("host", "localhost")
        port = conn.get("port", 5432)
        return f"postgresql+psycopg2://{user}:{pw}@{host}:{port}/{conn['database_name']}"

    if db_type == "mysql":
        pw   = conn.get("decrypted_password", "")
        user = conn.get("username", "")
        host = conn.get("host", "localhost")
        port = conn.get("port", 3306)
        return f"mysql+pymysql://{user}:{pw}@{host}:{port}/{conn['database_name']}"

    raise ValueError(f"Unsupported db_type: {db_type!r}. Must be sqlite, postgresql, or mysql.")


# ── Introspection ─────────────────────────────────────────────────────────────

async def introspect_schema(connection_id: int, conn: dict) -> dict:
    """
    Return full schema dict — Redis cache first, live introspection on miss.

    Schema format:
    {
        "tables": {
            "<table>": {
                "columns": [{"name", "type", "nullable", "primary_key"}],
                "foreign_keys": [{"from_cols", "to_table", "to_cols"}],
                "row_count": int
            }
        },
        "relationships": [{"from_table", "from_cols", "to_table", "to_cols"}]
    }
    """
    cached = await get_cached_schema(connection_id)
    if cached:
        logger.debug("Schema cache hit for connection %d", connection_id)
        return cached

    logger.info(
        "Introspecting schema for connection %d (%s)",
        connection_id, conn["db_type"],
    )

    # PHASE 1 FIX C2c: Run synchronous introspection in a thread pool.
    loop = asyncio.get_event_loop()
    fn = functools.partial(_introspect_live, conn)
    schema = await loop.run_in_executor(_schema_executor, fn)

    await set_cached_schema(connection_id, schema)
    return schema


def _introspect_live(conn: dict) -> dict:
    """
    Synchronous schema introspection (runs in thread pool, never on event loop).
    Reuses a single engine connection for all per-table COUNT queries.
    """
    url = build_connection_url(conn)
    # NullPool: no pool overhead for a one-shot introspection engine
    engine = create_engine(url, poolclass=NullPool)

    try:
        inspector = inspect(engine)
        schema: dict[str, Any] = {"tables": {}, "relationships": []}

        table_names = inspector.get_table_names()

        # PHASE 3 FIX: Reuse one connection for all COUNT queries instead of
        # opening N connections for N tables.
        row_counts: dict[str, int] = {}
        with engine.connect() as conn_obj:
            for table_name in table_names:
                try:
                    result = conn_obj.execute(
                        text(f'SELECT COUNT(*) FROM "{table_name}"')
                    )
                    row_counts[table_name] = result.scalar() or 0
                except Exception:
                    row_counts[table_name] = -1

        for table_name in table_names:
            pk_cols = set(
                inspector.get_pk_constraint(table_name).get("constrained_columns", [])
            )
            columns = [
                {
                    "name": col["name"],
                    "type": str(col["type"]),
                    "nullable": col.get("nullable", True),
                    "primary_key": col["name"] in pk_cols,
                }
                for col in inspector.get_columns(table_name)
            ]

            fks = []
            for fk in inspector.get_foreign_keys(table_name):
                entry = {
                    "from_cols": fk["constrained_columns"],
                    "to_table":  fk["referred_table"],
                    "to_cols":   fk["referred_columns"],
                }
                fks.append(entry)
                schema["relationships"].append({"from_table": table_name, **entry})

            schema["tables"][table_name] = {
                "columns":      columns,
                "foreign_keys": fks,
                "row_count":    row_counts.get(table_name, -1),
            }

        return schema

    finally:
        engine.dispose()


# ── Connection test ───────────────────────────────────────────────────────────

def check_connection(conn: dict) -> dict:
    """
    Test a DB connection synchronously.
    Called via check_connection_async() in async handlers.
    Returns {"ok": bool, "error": str|None, "table_count": int}.
    """
    try:
        url = build_connection_url(conn)
        connect_args: dict = {} if conn["db_type"] == "sqlite" else {"connect_timeout": 6}
        engine = create_engine(url, poolclass=NullPool, connect_args=connect_args)
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        inspector = inspect(engine)
        table_count = len(inspector.get_table_names())
        engine.dispose()
        return {"ok": True, "error": None, "table_count": table_count}
    except Exception as e:
        return {"ok": False, "error": str(e), "table_count": 0}


async def check_connection_async(conn: dict) -> dict:
    """
    Async wrapper for check_connection.
    PHASE 1 FIX C2d: Runs the blocking connection test in a thread pool.
    """
    loop = asyncio.get_event_loop()
    fn = functools.partial(check_connection, conn)
    return await loop.run_in_executor(_schema_executor, fn)


# ── LLM context formatters ────────────────────────────────────────────────────

def schema_to_prompt_context(schema: dict, max_tables: int = 30, dialect: str = "") -> str:
    """Format full schema as a compact LLM-prompt string."""
    lines = ["DATABASE SCHEMA (use ONLY these table/column names):"]
    if dialect:
        lines.append(f"TARGET SQL DIALECT: {dialect.upper()}")
    lines.append("")
    tables = list(schema["tables"].items())[:max_tables]

    for table_name, info in tables:
        col_parts = []
        for col in info["columns"]:
            tags = []
            if col["primary_key"]:
                tags.append("PK")
            if not col["nullable"]:
                tags.append("NOT NULL")
            tag_str = f" [{', '.join(tags)}]" if tags else ""
            col_parts.append(f"  {col['name']} {col['type']}{tag_str}")

        lines.append(f"TABLE {table_name} ({info.get('row_count', '?')} rows)")
        lines.extend(col_parts)

        for fk in info["foreign_keys"]:
            from_c = ", ".join(fk["from_cols"])
            to_c   = ", ".join(fk["to_cols"])
            lines.append(f"  FK: {from_c} → {fk['to_table']}.{to_c}")

        lines.append("")

    if schema.get("relationships"):
        lines.append("RELATIONSHIPS (for JOINs):")
        for rel in schema["relationships"][:20]:
            lines.append(
                f"  {rel['from_table']}.{rel['from_cols']} → "
                f"{rel['to_table']}.{rel['to_cols']}"
            )

    return "\n".join(lines)


def schema_to_prompt_context_smart(
    schema: dict,
    query: str,
    max_tables: int = 15,
    dialect: str = "",
) -> str:
    """
    Smart schema context: rank tables by semantic relevance to the query,
    include top N + FK-connected neighbours.

    Scoring:
        +3  table name appears in query
        +2  column name appears in query
        +1  table is FK-connected to a high-scoring table
    """
    query_lower = query.lower()
    tables = schema.get("tables", {})
    relationships = schema.get("relationships", [])

    scores: dict[str, float] = {}
    for table_name, info in tables.items():
        score = 0.0
        if table_name.lower() in query_lower:
            score += 3
        for col in info.get("columns", []):
            if col["name"].lower() in query_lower:
                score += 2
        scores[table_name] = score

    for rel in relationships:
        ft, tt = rel["from_table"], rel["to_table"]
        if scores.get(ft, 0) > 0:
            scores[tt] = scores.get(tt, 0) + 1
        if scores.get(tt, 0) > 0:
            scores[ft] = scores.get(ft, 0) + 1

    ranked = sorted(
        tables.items(),
        key=lambda item: (
            -scores.get(item[0], 0),
            -(item[1].get("row_count") or 0),
        ),
    )

    selected = dict(ranked[:max_tables])
    trimmed_schema = {
        "tables": selected,
        "relationships": [
            r for r in relationships
            if r["from_table"] in selected and r["to_table"] in selected
        ],
    }
    ctx = schema_to_prompt_context(trimmed_schema, max_tables=max_tables, dialect=dialect)

    if len(tables) > max_tables:
        ctx += (
            f"\n\n[Note: {len(tables) - max_tables} less-relevant tables omitted. "
            "Mention specific table names in your question to include them.]"
        )

    return ctx
