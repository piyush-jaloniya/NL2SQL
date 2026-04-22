"""
Query validation and execution service.

PHASE 1 FIX C2b: execute_query() is synchronous SQLAlchemy I/O.
Calling it directly inside an async handler blocks the event loop.
It is now exposed as execute_query_async() which uses run_in_executor.
The sync execute_query() is kept for internal use and direct test access.

PHASE 1 FIX C4: validate_sql(None) raised AttributeError. Added null/type guard.

PHASE 2 FIX H13: Added UNION-based exfiltration protection via allowed_tables
parameter.  When the set of schema table names is provided, any UNION branch
that references a table outside the schema is blocked.

PHASE 3 FIX (NullPool): Each query creates its own engine for the user's
external DB. Using NullPool avoids the overhead of pool management for
single-use engines and prevents resource leaks.
"""
import re
import time
import asyncio
import functools
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional, Set
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
from app.core.config import settings
from app.services.schema_service import build_connection_url
import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

logger = logging.getLogger(__name__)

# Dedicated pool for query execution — keeps DB I/O off the event loop.
_db_executor = ThreadPoolExecutor(max_workers=20, thread_name_prefix="db_exec")

# ── Blocked SQL patterns ──────────────────────────────────────────────────────

_BLOCKED = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|TRUNCATE|ALTER|CREATE|GRANT|REVOKE"
    r"|EXEC(?:UTE)?|MERGE|REPLACE|CALL|LOAD\s+DATA|INTO\s+OUTFILE)\b"
    r"|(?<!\w)(xp_|sp_)\w+",
    re.IGNORECASE,
)


# ── Validation ────────────────────────────────────────────────────────────────

def validate_sql(sql: Any, allowed_tables: Optional[Set[str]] = None, dialect: Optional[str] = None) -> dict:
    """
    Validate SQL for safety using sqlglot AST parsing.

    Args:
        sql:            The SQL string to validate.
        allowed_tables: Optional set of table names from the user's schema.
                        When provided, UNION branches referencing other tables
                        are blocked (prevents cross-table data exfiltration).
        dialect:        Optional SQL dialect to parse with (e.g. "sqlite", "postgres").

    Returns:
        {"valid": bool, "error": str|None, "safe_sql": str|None}
    """
    if not sql or not isinstance(sql, str):
        return {
            "valid": False,
            "error": "No SQL was generated. Please rephrase your question.",
            "safe_sql": None,
        }

    stripped = sql.strip()

    # Block any destructive keywords anywhere in the query via heuristic regex
    match = _BLOCKED.search(stripped)
    if match:
        return {
            "valid": False,
            "error": f"Query contains a blocked keyword: {match.group().upper()}",
            "safe_sql": None,
        }

    # sqlglot expects "postgres" rather than "postgresql"
    if dialect == "postgresql":
        dialect = "postgres"

    try:
        parsed_statements = sqlglot.parse(stripped, read=dialect)
        statements = [stmt for stmt in parsed_statements if stmt is not None]
        
        if not statements:
            return {"valid": False, "error": "No valid SQL statement found.", "safe_sql": None}
            
        if len(statements) > 1:
            return {"valid": False, "error": "Multiple statements are not allowed.", "safe_sql": None}
            
        stmt = statements[0]

        # 1. Must be SELECT, UNION, or Subquery (CTE)
        if not isinstance(stmt, (exp.Select, exp.Union, exp.Subquery)):
            return {
                "valid": False,
                "error": "Only SELECT queries are permitted. INSERT, UPDATE, DELETE, and DDL are blocked.",
                "safe_sql": None,
            }

        # Block any unexpected database commands
        for node in stmt.find_all(exp.Command):
            return {
                "valid": False,
                "error": "Database commands are not permitted.",
                "safe_sql": None,
            }

        # 2. UNION and cross-table exfiltration protection
        if allowed_tables:
            allowed_lower = {t.lower() for t in allowed_tables}
            unknown = set()
            for table in stmt.find_all(exp.Table):
                table_name = table.name.lower()
                if table_name and table_name not in allowed_lower:
                    unknown.add(table.name)
            
            if unknown:
                if isinstance(stmt, exp.Union) or any(isinstance(node, exp.Union) for node in stmt.walk()):
                    prefix = "UNION query"
                else:
                    prefix = "Query"
                
                return {
                    "valid": False,
                    "error": (
                        f"{prefix} references tables not in your connected schema: "
                        f"{', '.join(sorted(unknown))}. "
                        "This is blocked to prevent cross-table data exposure."
                    ),
                    "safe_sql": None,
                }

        # 3. Auto-inject limit if missing
        has_limit = any(isinstance(node, exp.Limit) for node in stmt.walk())
        if not has_limit:
            stmt = stmt.limit(settings.MAX_QUERY_ROWS)

        safe_sql = stmt.sql(dialect=dialect)
        return {"valid": True, "error": None, "safe_sql": safe_sql}

    except ParseError as e:
        return {
            "valid": False,
            "error": "Failed to parse SQL. Syntax may be invalid or unsupported.",
            "safe_sql": None,
        }


# ── Execution — synchronous core ──────────────────────────────────────────────

def execute_query(conn: dict, sql: str) -> dict:
    """
    Execute a validated SQL query against the user's database (synchronous).

    Uses NullPool to avoid pool management overhead for single-use engines.
    Called via execute_query_async() in async contexts to avoid event loop blocking.

    Returns:
        {"columns", "rows", "row_count", "duration_ms", "truncated"}
    Raises:
        RuntimeError on execution failure.
    """
    start = time.perf_counter()
    url = build_connection_url(conn)

    # SQLite doesn't support connect_timeout
    connect_args: dict = {}
    if conn["db_type"] != "sqlite":
        connect_args["connect_timeout"] = settings.QUERY_TIMEOUT_SECONDS

    # PHASE 3 FIX (NullPool): Don't create a connection pool for single-use engines.
    # NullPool does not accept pool_timeout — only add it for non-SQLite
    engine_kwargs: dict = {"poolclass": NullPool, "connect_args": connect_args}
    engine = create_engine(url, **engine_kwargs)
    try:
        with engine.connect() as connection:
            result = connection.execute(text(sql))
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchall()]
            
            # Infer column types (dimension vs measure) for discovery tools
            column_types = []
            if rows:
                sample_row = rows[0]
                for i, col_name in enumerate(columns):
                    val = sample_row[i]
                    if isinstance(val, (int, float)):
                        column_types.append("numeric")
                    elif "date" in col_name.lower() or "time" in col_name.lower():
                        column_types.append("datetime")
                    else:
                        column_types.append("categorical")
            else:
                column_types = ["categorical"] * len(columns)

            duration_ms = int((time.perf_counter() - start) * 1000)
            return {
                "columns": columns,
                "column_types": column_types,
                "rows": rows,
                "row_count": len(rows),
                "duration_ms": duration_ms,
                "truncated": len(rows) >= settings.MAX_QUERY_ROWS,
            }
    except Exception as e:
        logger.error("Query execution error: %s", e)
        raise RuntimeError(str(e))
    finally:
        engine.dispose()


async def execute_query_async(conn: dict, sql: str) -> dict:
    """
    Async wrapper for execute_query.
    PHASE 1 FIX C2b: Runs the blocking SQL execution in a thread pool so the
    event loop remains free during database I/O.
    """
    loop = asyncio.get_event_loop()
    fn = functools.partial(execute_query, conn, sql)
    return await loop.run_in_executor(_db_executor, fn)


# ── Chart type inference ──────────────────────────────────────────────────────

def infer_chart_type(columns: list, rows: list) -> str:
    """
    Heuristic to select the best visualisation for a result set.
    Returns one of: "stat" | "bar" | "line" | "pie" | "table"
    """
    if not rows:
        return "table"

    n_cols = len(columns)

    # Single value → big stat card
    if len(rows) == 1 and n_cols == 1:
        return "stat"

    # Two columns: label + number
    if n_cols == 2:
        numeric_vals = [r[1] for r in rows if r[1] is not None]
        is_numeric = all(isinstance(v, (int, float)) for v in numeric_vals[:10])
        if is_numeric:
            date_hints = {"date", "month", "year", "week", "day", "time", "period", "quarter"}
            if any(h in columns[0].lower() for h in date_hints):
                return "line"
            if len(rows) <= 6:
                return "pie"
            return "bar"

    return "table"
