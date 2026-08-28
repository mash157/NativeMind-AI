"""Backend authentication test suite.

Run from the backend directory:
    cd backend
    python tests/test_auth.py

Tests:
1.  Signup successful
2.  Duplicate email rejected
3.  Invalid email rejected
4.  Weak password rejected
5.  Login successful
6.  Wrong password rejected
7.  /api/auth/me authenticated
8.  /api/auth/me unauthenticated rejected
9.  /api/chat unauthenticated rejected
10. /api/chat authenticated works (schema check)
11. Logout works
12. Invalid/expired token rejected
"""

import sys
import os

# Add backend to path so "app" is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import asyncio
import uuid
import warnings
warnings.filterwarnings("ignore", category=RuntimeWarning)
from httpx import AsyncClient, ASGITransport

# We need a fresh app with a test database for each run
# Override DATABASE_URL before importing app
TEST_DB = f"sqlite+aiosqlite:///./test_auth_{uuid.uuid4().hex[:8]}.db"
os.environ["DATABASE_URL"] = TEST_DB

from app.main import app  # noqa: E402
from app.database import engine, Base  # noqa: E402


# ─── Test helpers ────────────────────────────────────────────────────

results = {"passed": 0, "failed": 0, "skipped": 0, "details": []}


def test(name, fn):
    print(f"\n{'=' * 60}")
    print(f"TEST: {name}")
    print(f"{'=' * 60}")
    try:
        result = fn()
        if result is True:
            results["passed"] += 1
            print("  [PASS]")
            results["details"].append({"name": name, "status": "passed"})
        elif result is None:
            results["skipped"] += 1
            print("  [SKIP]")
            results["details"].append({"name": name, "status": "skipped"})
        else:
            results["failed"] += 1
            print(f"  [FAIL] {result}")
            results["details"].append({"name": name, "status": "failed", "error": str(result)})
    except Exception as e:
        results["failed"] += 1
        print(f"  [FAIL] {e}")
        results["details"].append({"name": name, "status": "failed", "error": str(e)})


# ─── Async test runner ───────────────────────────────────────────────

def run_async(coro):
    """Run an async function synchronously."""
    return asyncio.run(coro)


# ─── Tests ───────────────────────────────────────────────────────────

def test_import():
    """Verify all auth modules can be imported."""
    try:
        from app.auth.security import hash_password, verify_password, create_access_token, decode_access_token
        from app.auth.dependencies import get_current_user
        from app.auth.routes import router
        from app.schemas.auth import SignupRequest, LoginRequest, TokenResponse, UserResponse
        from app.models.user import User
        print("  All auth modules imported successfully")
    except ImportError as e:
        return f"Import failed: {e}"
    return True


async def _setup():
    """Create tables before tests."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    # Reset rate limiter between tests
    try:
        from app.middleware.security import rate_limiter
        rate_limiter._requests.clear()
    except ImportError:
        pass


def test_signup_success():
    """POST /api/auth/signup with valid data returns 201 + token."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/auth/signup", json={
                "name": "Test User",
                "email": "test@example.com",
                "password": "securepass123",
            })
            print(f"  Status: {resp.status_code}")
            data = resp.json()
            print(f"  Response keys: {list(data.keys())}")
            assert resp.status_code == 201, f"Expected 201, got {resp.status_code}: {data}"
            assert "access_token" in data, "Response must contain access_token"
            assert data["token_type"] == "bearer"
            return True
    return run_async(_run())


def test_signup_duplicate_email():
    """POST /api/auth/signup with duplicate email returns 409."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            payload = {"name": "User", "email": "dup@example.com", "password": "securepass123"}
            await client.post("/api/auth/signup", json=payload)
            resp = await client.post("/api/auth/signup", json=payload)
            print(f"  Status: {resp.status_code}")
            assert resp.status_code == 409, f"Expected 409, got {resp.status_code}"
            return True
    return run_async(_run())


def test_signup_invalid_email():
    """POST /api/auth/signup with invalid email returns 422."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/auth/signup", json={
                "name": "User",
                "email": "not-an-email",
                "password": "securepass123",
            })
            print(f"  Status: {resp.status_code}")
            assert resp.status_code == 422, f"Expected 422, got {resp.status_code}"
            return True
    return run_async(_run())


def test_signup_weak_password():
    """POST /api/auth/signup with short password returns 422."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/auth/signup", json={
                "name": "User",
                "email": "weak@example.com",
                "password": "short",
            })
            print(f"  Status: {resp.status_code}")
            assert resp.status_code == 422, f"Expected 422, got {resp.status_code}"
            return True
    return run_async(_run())


def test_login_success():
    """POST /api/auth/login with correct credentials returns 200 + token."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Signup first
            await client.post("/api/auth/signup", json={
                "name": "Login User",
                "email": "login@example.com",
                "password": "securepass123",
            })
            # Login
            resp = await client.post("/api/auth/login", json={
                "email": "login@example.com",
                "password": "securepass123",
            })
            print(f"  Status: {resp.status_code}")
            data = resp.json()
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {data}"
            assert "access_token" in data
            return True
    return run_async(_run())


def test_login_wrong_password():
    """POST /api/auth/login with wrong password returns 401."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            await client.post("/api/auth/signup", json={
                "name": "User",
                "email": "wrong@example.com",
                "password": "securepass123",
            })
            resp = await client.post("/api/auth/login", json={
                "email": "wrong@example.com",
                "password": "wrongpassword",
            })
            print(f"  Status: {resp.status_code}")
            assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
            return True
    return run_async(_run())


def test_me_authenticated():
    """GET /api/auth/me with valid token returns user profile."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            signup_resp = await client.post("/api/auth/signup", json={
                "name": "Profile User",
                "email": "profile@example.com",
                "password": "securepass123",
            })
            token = signup_resp.json()["access_token"]

            resp = await client.get("/api/auth/me", headers={
                "Authorization": f"Bearer {token}",
            })
            print(f"  Status: {resp.status_code}")
            data = resp.json()
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {data}"
            assert data["email"] == "profile@example.com"
            assert data["name"] == "Profile User"
            assert "id" in data
            return True
    return run_async(_run())


def test_me_unauthenticated():
    """GET /api/auth/me without token returns 401."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/auth/me")
            print(f"  Status: {resp.status_code}")
            assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
            return True
    return run_async(_run())


def test_chat_unauthenticated():
    """POST /api/chat without token returns 401."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/chat", json={
                "model": "auto",
                "messages": [{"role": "user", "content": "Hello"}],
            })
            print(f"  Status: {resp.status_code}")
            assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
            return True
    return run_async(_run())


def test_chat_authenticated():
    """POST /api/chat with valid token passes auth (may fail on Ollama, but not 401)."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            signup_resp = await client.post("/api/auth/signup", json={
                "name": "Chat User",
                "email": "chattest@example.com",
                "password": "securepass123",
            })
            token = signup_resp.json()["access_token"]

            resp = await client.post("/api/chat", json={
                "model": "auto",
                "messages": [{"role": "user", "content": "Hello"}],
            }, headers={"Authorization": f"Bearer {token}"})
            print(f"  Status: {resp.status_code}")
            # We expect either 200 (Ollama running) or 500+ (Ollama not running)
            # but NOT 401
            assert resp.status_code != 401, "Should NOT be 401 when authenticated"
            return True
    return run_async(_run())


def test_logout():
    """POST /api/auth/logout with valid token returns 200."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            signup_resp = await client.post("/api/auth/signup", json={
                "name": "Logout User",
                "email": "logout@example.com",
                "password": "securepass123",
            })
            token = signup_resp.json()["access_token"]

            resp = await client.post("/api/auth/logout", headers={
                "Authorization": f"Bearer {token}",
            })
            print(f"  Status: {resp.status_code}")
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
            data = resp.json()
            assert "message" in data
            return True
    return run_async(_run())


def test_invalid_token():
    """GET /api/auth/me with garbage token returns 401."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/auth/me", headers={
                "Authorization": "Bearer this.is.not.a.valid.jwt",
            })
            print(f"  Status: {resp.status_code}")
            assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
            return True
    return run_async(_run())


# ─── Run All Tests ───────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("NativeMind Authentication Test Suite")
    print("=" * 60)

    test("Module imports", test_import)
    test("Signup successful", test_signup_success)
    test("Duplicate email rejected", test_signup_duplicate_email)
    test("Invalid email rejected", test_signup_invalid_email)
    test("Weak password rejected", test_signup_weak_password)
    test("Login successful", test_login_success)
    test("Wrong password rejected", test_login_wrong_password)
    test("/api/auth/me authenticated", test_me_authenticated)
    test("/api/auth/me unauthenticated rejected", test_me_unauthenticated)
    test("/api/chat unauthenticated rejected", test_chat_unauthenticated)
    test("/api/chat authenticated works", test_chat_authenticated)
    test("Logout works", test_logout)
    test("Invalid token rejected", test_invalid_token)

    # Summary
    total = results["passed"] + results["failed"] + results["skipped"]
    print(f"\n{'=' * 60}")
    print(f"RESULTS: {results['passed']}/{total} passed, {results['failed']} failed, {results['skipped']} skipped")
    print(f"{'=' * 60}")

    if results["failed"] > 0:
        print("\nFailed tests:")
        for d in results["details"]:
            if d["status"] == "failed":
                print(f"  [FAIL] {d['name']}: {d.get('error', 'unknown')}")

    # Cleanup test DB
    import glob
    for f in glob.glob("./test_auth_*.db"):
        try:
            os.remove(f)
        except Exception:
            pass

    sys.exit(1 if results["failed"] > 0 else 0)
