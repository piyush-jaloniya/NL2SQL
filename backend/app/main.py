"""
NL2SQL Query Engine — FastAPI Application
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.db.database import init_db
from app.api import auth, connections, query, history, analytics, dashboards

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger("nl2sql")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting NL2SQL Query Engine v%s", settings.VERSION)
    await init_db()
    logger.info("Database initialised")
    yield
    logger.info("Shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="Natural Language to SQL — powered by Gemini 2.5 Flash",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router,        prefix="/api/auth",        tags=["Auth"])
app.include_router(connections.router, prefix="/api/connections",  tags=["Connections"])
app.include_router(query.router,       prefix="/api/query",        tags=["Query"])
app.include_router(history.router,     prefix="/api/history",      tags=["History"])
app.include_router(analytics.router,   prefix="/api/analytics",    tags=["Analytics"])
app.include_router(dashboards.router,  prefix="/api/dashboards",   tags=["Dashboards"])


@app.get("/health", tags=["System"])
async def health():
    return {"status": "ok", "version": settings.VERSION, "phase": 6}


@app.get("/", tags=["System"])
async def root():
    return {"app": settings.APP_NAME, "version": settings.VERSION, "docs": "/docs"}


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Check server logs."},
    )
