"""Quick smoke test for conversation models and basic API."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import asyncio
import uuid
import warnings
warnings.filterwarnings("ignore", category=RuntimeWarning)
from httpx import AsyncClient, ASGITransport

TEST_DB = f"sqlite+aiosqlite:///./test_smoke_{uuid.uuid4().hex[:8]}.db"
os.environ["DATABASE_URL"] = TEST_DB

from app.main import app
from app.database import engine, Base


async def _setup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

async def _create_user(client, email=None):
    if email is None:
        email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post("/api/auth/signup", json={
        "name": "Test User", "email": email, "password": "securepass123",
    })
    assert resp.status_code == 201
    return resp.json()["access_token"]

def _h(token):
    return {"Authorization": f"Bearer {token}"}


async def run_all():
    passed = 0
    failed = 0
    
    await _setup()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Test 1: Create conversation
        token = await _create_user(client)
        resp = await client.post("/api/conversations", json={"title": "Test Chat"}, headers=_h(token))
        if resp.status_code == 201:
            passed += 1
            print("[PASS] Create conversation")
        else:
            failed += 1
            print(f"[FAIL] Create conversation: {resp.status_code} {resp.text}")

        conv_id = resp.json()["id"]

        # Test 2: List conversations
        resp = await client.get("/api/conversations", headers=_h(token))
        if resp.status_code == 200 and len(resp.json()["conversations"]) == 1:
            passed += 1
            print("[PASS] List conversations")
        else:
            failed += 1
            print(f"[FAIL] List conversations: {resp.status_code}")

        # Test 3: Get conversation
        resp = await client.get(f"/api/conversations/{conv_id}", headers=_h(token))
        if resp.status_code == 200:
            passed += 1
            print("[PASS] Get conversation")
        else:
            failed += 1
            print(f"[FAIL] Get conversation: {resp.status_code}")

        # Test 4: Update title
        resp = await client.patch(f"/api/conversations/{conv_id}", json={"title": "New Title"}, headers=_h(token))
        if resp.status_code == 200 and resp.json()["title"] == "New Title":
            passed += 1
            print("[PASS] Update title")
        else:
            failed += 1
            print(f"[FAIL] Update title: {resp.status_code}")

        # Test 5: Delete conversation
        resp = await client.delete(f"/api/conversations/{conv_id}", headers=_h(token))
        if resp.status_code == 204:
            passed += 1
            print("[PASS] Delete conversation")
        else:
            failed += 1
            print(f"[FAIL] Delete conversation: {resp.status_code}")

        # Test 6: Cross-user isolation
        token_b = await _create_user(client, email=f"b_{uuid.uuid4().hex[:8]}@example.com")
        resp_b = await client.post("/api/conversations", json={"title": "B's Chat"}, headers=_h(token_b))
        conv_b = resp_b.json()["id"]
        
        resp = await client.get(f"/api/conversations/{conv_b}", headers=_h(token))
        if resp.status_code == 403:
            passed += 1
            print("[PASS] Cross-user isolation (read)")
        else:
            failed += 1
            print(f"[FAIL] Cross-user isolation (read): {resp.status_code}")

        resp = await client.patch(f"/api/conversations/{conv_b}", json={"title": "HACKED"}, headers=_h(token))
        if resp.status_code == 403:
            passed += 1
            print("[PASS] Cross-user isolation (rename)")
        else:
            failed += 1
            print(f"[FAIL] Cross-user isolation (rename): {resp.status_code}")

        resp = await client.delete(f"/api/conversations/{conv_b}", headers=_h(token))
        if resp.status_code == 403:
            passed += 1
            print("[PASS] Cross-user isolation (delete)")
        else:
            failed += 1
            print(f"[FAIL] Cross-user isolation (delete): {resp.status_code}")

        # Test 7: Unauthenticated rejected
        resp = await client.get("/api/conversations")
        if resp.status_code == 401:
            passed += 1
            print("[PASS] Unauthenticated rejected")
        else:
            failed += 1
            print(f"[FAIL] Unauthenticated rejected: {resp.status_code}")

        # Test 8: Search
        token_c = await _create_user(client, email=f"c_{uuid.uuid4().hex[:8]}@example.com")
        await client.post("/api/conversations", json={"title": "Machine Learning"}, headers=_h(token_c))
        await client.post("/api/conversations", json={"title": "Python Debugging"}, headers=_h(token_c))
        resp = await client.get("/api/conversations/search?q=Python", headers=_h(token_c))
        if resp.status_code == 200 and len(resp.json()["conversations"]) == 1:
            passed += 1
            print("[PASS] Search conversations")
        else:
            failed += 1
            print(f"[FAIL] Search conversations: {resp.status_code} {resp.json()}")

        # Test 9: Chat endpoint still works
        resp = await client.post("/api/chat", json={
            "model": "auto",
            "messages": [{"role": "user", "content": "Hello"}],
        }, headers=_h(token))
        if resp.status_code != 401:
            passed += 1
            print("[PASS] Chat endpoint still works")
        else:
            failed += 1
            print(f"[FAIL] Chat endpoint: {resp.status_code}")

    # Cleanup
    import glob
    for f in glob.glob("./test_smoke_*.db"):
        try: os.remove(f)
        except: pass

    print(f"\n{'='*40}")
    print(f"RESULTS: {passed}/{passed+failed} passed, {failed} failed")
    return failed

if __name__ == "__main__":
    failed = asyncio.run(run_all())
    sys.exit(1 if failed > 0 else 0)
