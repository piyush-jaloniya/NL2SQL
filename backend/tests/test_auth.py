"""
Auth API tests — Phase 4.
"""
import pytest
import pytest_asyncio
import uuid
import os
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.db import database as db_module
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

TEST_EMAIL    = "test_phase4@example.com"
TEST_PASSWORD = "securepass123"


@pytest_asyncio.fixture
async def client():
    """Fresh in-memory SQLite DB with a pre-registered user."""
    db_name = f"./test_{uuid.uuid4().hex[:8]}.db"
    db_module.engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_name}",
        connect_args={"check_same_thread": False},
    )
    db_module.AsyncSessionLocal = sessionmaker(
        db_module.engine, class_=AsyncSession, expire_on_commit=False
    )
    await db_module.init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        # Pre-register the test user
        await c.post("/api/auth/register", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
        yield c
    await db_module.engine.dispose()
    if os.path.exists(db_name):
        os.remove(db_name)


async def _login(client):
    r = await client.post(
        "/api/auth/login",
        data={"username": TEST_EMAIL, "password": TEST_PASSWORD},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    return r.json().get("access_token")


class TestRegister:
    async def test_register_new_user(self, client):
        r = await client.post("/api/auth/register", json={"email": "new@example.com", "password": "newpass123"})
        assert r.status_code == 201
        assert r.json()["user_id"] > 0

    async def test_register_duplicate_email(self, client):
        r = await client.post("/api/auth/register", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
        assert r.status_code == 400
        assert "already" in r.json()["detail"].lower()

    async def test_register_weak_password(self, client):
        r = await client.post("/api/auth/register", json={"email": "weak@test.com", "password": "short"})
        assert r.status_code == 422

    async def test_register_invalid_email(self, client):
        r = await client.post("/api/auth/register", json={"email": "not-an-email", "password": "password123"})
        assert r.status_code == 422


class TestLogin:
    async def test_login_success(self, client):
        r = await client.post(
            "/api/auth/login",
            data={"username": TEST_EMAIL, "password": TEST_PASSWORD},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert r.status_code == 200
        data = r.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["email"] == TEST_EMAIL

    async def test_login_wrong_password(self, client):
        r = await client.post(
            "/api/auth/login",
            data={"username": TEST_EMAIL, "password": "wrongpassword"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert r.status_code == 401

    async def test_login_unknown_email(self, client):
        r = await client.post(
            "/api/auth/login",
            data={"username": "nobody@example.com", "password": "anypass123"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert r.status_code == 401


class TestProtectedRoutes:
    async def test_me_with_valid_token(self, client):
        token = await _login(client)
        r = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["email"] == TEST_EMAIL

    async def test_me_without_token(self, client):
        r = await client.get("/api/auth/me")
        assert r.status_code == 401

    async def test_me_with_bad_token(self, client):
        r = await client.get("/api/auth/me", headers={"Authorization": "Bearer bad.token.here"})
        assert r.status_code == 401

    async def test_refresh_token(self, client):
        token = await _login(client)
        r = await client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert "access_token" in r.json()

    async def test_connections_requires_auth(self, client):
        assert (await client.get("/api/connections/")).status_code == 401

    async def test_history_requires_auth(self, client):
        assert (await client.get("/api/history/")).status_code == 401

    async def test_analytics_requires_auth(self, client):
        assert (await client.get("/api/analytics/stats")).status_code == 401

    async def test_query_validate_requires_auth(self, client):
        assert (await client.post("/api/query/validate", json={"sql": "SELECT 1"})).status_code == 401


class TestHealth:
    async def test_health_endpoint(self, client):
        r = await client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
