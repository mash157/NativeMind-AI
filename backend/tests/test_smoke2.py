"""Quick smoke test for conversation API (no Ollama needed)."""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import asyncio, uuid, warnings
warnings.filterwarnings("ignore", category=RuntimeWarning)
from httpx import AsyncClient, ASGITransport

TEST_DB = f"sqlite+aiosqlite:///./test_smoke2_{uuid.uuid4().hex[:8]}.db"
os.environ["DATABASE_URL"] = TEST_DB

from app.main import app
from app.database import engine, Base


async def run():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    passed = failed = 0

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        def _h(t): return {"Authorization": f"Bearer {t}"}

        # Create user
        r = await c.post("/api/auth/signup", json={"name":"A","email":f"a_{uuid.uuid4().hex[:8]}@e.com","password":"securepass123"})
        tok_a = r.json()["access_token"]

        r = await c.post("/api/auth/signup", json={"name":"B","email":f"b_{uuid.uuid4().hex[:8]}@e.com","password":"securepass123"})
        tok_b = r.json()["access_token"]

        def check(name, ok):
            nonlocal passed, failed
            if ok: passed += 1; print(f"  [PASS] {name}")
            else: failed += 1; print(f"  [FAIL] {name}")

        # 1. Create
        r = await c.post("/api/conversations", json={"title":"Chat1"}, headers=_h(tok_a))
        check("Create conversation", r.status_code == 201 and r.json()["title"] == "Chat1")
        cid = r.json()["id"]

        # 2. List
        r = await c.get("/api/conversations", headers=_h(tok_a))
        check("List conversations", r.status_code == 200 and len(r.json()["conversations"]) == 1)

        # 3. Get
        r = await c.get(f"/api/conversations/{cid}", headers=_h(tok_a))
        check("Get conversation", r.status_code == 200 and r.json()["id"] == cid)

        # 4. Update
        r = await c.patch(f"/api/conversations/{cid}", json={"title":"New"}, headers=_h(tok_a))
        check("Update title", r.status_code == 200 and r.json()["title"] == "New")

        # 5. Delete
        r = await c.delete(f"/api/conversations/{cid}", headers=_h(tok_a))
        check("Delete conversation", r.status_code == 204)

        # 6. Verify deleted
        r = await c.get(f"/api/conversations/{cid}", headers=_h(tok_a))
        check("Deleted returns 404", r.status_code == 404)

        # 7. Cross-user: create for B
        r = await c.post("/api/conversations", json={"title":"B's Chat"}, headers=_h(tok_b))
        cid_b = r.json()["id"]

        # 8. A can't read B
        r = await c.get(f"/api/conversations/{cid_b}", headers=_h(tok_a))
        check("A can't read B", r.status_code == 403)

        # 9. A can't rename B
        r = await c.patch(f"/api/conversations/{cid_b}", json={"title":"X"}, headers=_h(tok_a))
        check("A can't rename B", r.status_code == 403)

        # 10. A can't delete B
        r = await c.delete(f"/api/conversations/{cid_b}", headers=_h(tok_a))
        check("A can't delete B", r.status_code == 403)

        # 11. Unauthenticated rejected
        r = await c.get("/api/conversations")
        check("Unauth rejected", r.status_code == 401)

        # 12. Not found
        r = await c.get("/api/conversations/fake-id", headers=_h(tok_a))
        check("Not found 404", r.status_code == 404)

        # 13. Search
        await c.post("/api/conversations", json={"title":"ML Basics"}, headers=_h(tok_a))
        await c.post("/api/conversations", json={"title":"Python Tips"}, headers=_h(tok_a))
        r = await c.get("/api/conversations/search?q=Python", headers=_h(tok_a))
        check("Search", r.status_code == 200 and len(r.json()["conversations"]) == 1)

        # 14. User A only sees own
        r = await c.get("/api/conversations", headers=_h(tok_a))
        titles = [x["title"] for x in r.json()["conversations"]]
        check("A only sees own", all(t != "B's Chat" for t in titles))

    print(f"\n{'='*40}")
    print(f"RESULTS: {passed}/{passed+failed} passed, {failed} failed")

    for f in glob.glob("./test_smoke2_*.db"):
        try: os.remove(f)
        except: pass

    return failed

import glob
sys.exit(asyncio.run(run()))
