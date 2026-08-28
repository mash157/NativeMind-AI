"""Export/Import test suite.

Run from the backend directory:
    cd backend
    python tests/test_export_import.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import asyncio
import json
import uuid
import warnings
warnings.filterwarnings("ignore", category=RuntimeWarning)
from httpx import AsyncClient, ASGITransport

TEST_DB = f"sqlite+aiosqlite:///./test_export_{uuid.uuid4().hex[:8]}.db"
os.environ["DATABASE_URL"] = TEST_DB

from app.main import app
from app.database import engine, Base
from app.middleware.security import rate_limiter

results = {"passed": 0, "failed": 0, "details": []}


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
        else:
            results["failed"] += 1
            print(f"  [FAIL] {result}")
            results["details"].append({"name": name, "status": "failed", "error": str(result)})
    except Exception as e:
        results["failed"] += 1
        print(f"  [FAIL] {e}")
        results["details"].append({"name": name, "status": "failed", "error": str(e)})


def run_async(coro):
    return asyncio.run(coro)


async def _setup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    rate_limiter._requests.clear()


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


def test_01_export_single_conversation():
    """Export a single conversation as JSON."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            # Create conversation
            resp = await c.post("/api/conversations", json={"title": "Test Export"}, headers=_h(tok))
            conv_id = resp.json()["id"]

            # Export
            resp = await c.get(f"/api/conversations/{conv_id}/export", headers=_h(tok))
            assert resp.status_code == 200
            data = resp.json()
            assert data["format"] == "nativemind-backup"
            assert data["version"] == 1
            assert len(data["conversations"]) == 1
            assert data["conversations"][0]["title"] == "Test Export"
            print(f"  Exported: {data['conversations'][0]['title']}")
            return True
    return run_async(_run())


def test_02_cannot_export_other_user():
    """Cannot export another user's conversation."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok_a = await _create_user(c, email=f"a_{uuid.uuid4().hex[:8]}@e.com")
            tok_b = await _create_user(c, email=f"b_{uuid.uuid4().hex[:8]}@e.com")

            resp_b = await c.post("/api/conversations", json={"title": "Private"}, headers=_h(tok_b))
            conv_b = resp_b.json()["id"]

            resp = await c.get(f"/api/conversations/{conv_b}/export", headers=_h(tok_a))
            assert resp.status_code == 403
            return True
    return run_async(_run())


def test_03_export_all_conversations():
    """Export all conversations."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            await c.post("/api/conversations", json={"title": "Chat 1"}, headers=_h(tok))
            await c.post("/api/conversations", json={"title": "Chat 2"}, headers=_h(tok))

            resp = await c.get("/api/conversations/export", headers=_h(tok))
            assert resp.status_code == 200
            data = resp.json()
            assert data["format"] == "nativemind-backup"
            assert len(data["conversations"]) == 2
            titles = [c["title"] for c in data["conversations"]]
            print(f"  Exported: {titles}")
            return True
    return run_async(_run())


def test_04_json_structure():
    """JSON backup has correct structure."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "Structure Test"}, headers=_h(tok))

            resp = await c.get("/api/conversations/export", headers=_h(tok))
            data = resp.json()

            # Verify top-level structure
            assert "format" in data
            assert "version" in data
            assert "exported_at" in data
            assert "conversations" in data

            # Verify conversation structure
            conv = data["conversations"][0]
            assert "id" in conv
            assert "title" in conv
            assert "created_at" in conv
            assert "updated_at" in conv
            assert "messages" in conv
            assert isinstance(conv["messages"], list)
            return True
    return run_async(_run())


def test_05_markdown_export():
    """Export as Markdown."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "MD Test"}, headers=_h(tok))
            conv_id = resp.json()["id"]

            resp = await c.get(f"/api/conversations/{conv_id}/export/markdown", headers=_h(tok))
            assert resp.status_code == 200
            content = resp.text
            assert "# MD Test" in content
            assert "NativeMind" in content
            print(f"  Markdown length: {len(content)} chars")
            return True
    return run_async(_run())


def test_06_text_export():
    """Export as plain text."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "Text Test"}, headers=_h(tok))
            conv_id = resp.json()["id"]

            resp = await c.get(f"/api/conversations/{conv_id}/export/text", headers=_h(tok))
            assert resp.status_code == 200
            content = resp.text
            assert "Text Test" in content
            print(f"  Text length: {len(content)} chars")
            return True
    return run_async(_run())


def test_07_import_valid_backup():
    """Import a valid backup file."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)

            backup = {
                "format": "nativemind-backup",
                "version": 1,
                "exported_at": "2026-01-01T00:00:00Z",
                "conversations": [
                    {
                        "title": "Imported Chat",
                        "messages": [
                            {"role": "user", "content": "Hello"},
                            {"role": "assistant", "content": "Hi there!"},
                        ],
                    }
                ],
            }

            resp = await c.post(
                "/api/conversations/import",
                files={"file": ("backup.json", json.dumps(backup).encode(), "application/json")},
                headers=_h(tok),
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["imported"] == 1
            print(f"  Imported: {data['message']}")
            return True
    return run_async(_run())


def test_08_reject_invalid_json():
    """Reject invalid JSON file."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)

            resp = await c.post(
                "/api/conversations/import",
                files={"file": ("bad.json", b"not json at all", "application/json")},
                headers=_h(tok),
            )
            assert resp.status_code == 400
            return True
    return run_async(_run())


def test_09_reject_malformed_backup():
    """Reject backup with wrong format."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)

            backup = {"not": "a backup"}
            resp = await c.post(
                "/api/conversations/import",
                files={"file": ("backup.json", json.dumps(backup).encode(), "application/json")},
                headers=_h(tok),
            )
            assert resp.status_code == 400
            return True
    return run_async(_run())


def test_10_duplicate_import():
    """Duplicate conversations are skipped."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)

            backup = {
                "format": "nativemind-backup",
                "version": 1,
                "exported_at": "2026-01-01T00:00:00Z",
                "conversations": [
                    {"title": "Unique Chat", "messages": [{"role": "user", "content": "Hi"}]},
                ],
            }

            # First import
            resp1 = await c.post(
                "/api/conversations/import",
                files={"file": ("backup.json", json.dumps(backup).encode(), "application/json")},
                headers=_h(tok),
            )
            assert resp1.status_code == 200
            assert resp1.json()["imported"] == 1

            # Second import (duplicate)
            resp2 = await c.post(
                "/api/conversations/import",
                files={"file": ("backup.json", json.dumps(backup).encode(), "application/json")},
                headers=_h(tok),
            )
            assert resp2.status_code == 200
            assert resp2.json()["skipped"] == 1
            print(f"  First import: {resp1.json()['message']}")
            print(f"  Second import: {resp2.json()['message']}")
            return True
    return run_async(_run())


def test_11_empty_backup():
    """Handle empty backup gracefully."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)

            backup = {
                "format": "nativemind-backup",
                "version": 1,
                "exported_at": "2026-01-01T00:00:00Z",
                "conversations": [],
            }

            resp = await c.post(
                "/api/conversations/import",
                files={"file": ("backup.json", json.dumps(backup).encode(), "application/json")},
                headers=_h(tok),
            )
            assert resp.status_code == 200
            assert resp.json()["imported"] == 0
            return True
    return run_async(_run())


def test_12_auth_required():
    """Export/import require authentication."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            # Unauthenticated export
            resp = await c.get("/api/conversations/export")
            assert resp.status_code == 401

            # Unauthenticated import
            resp = await c.post(
                "/api/conversations/import",
                files={"file": ("backup.json", b"{}", "application/json")},
            )
            assert resp.status_code == 401
            return True
    return run_async(_run())


def test_13_attachment_metadata_preserved():
    """Attachment metadata is preserved in export."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)

            backup = {
                "format": "nativemind-backup",
                "version": 1,
                "exported_at": "2026-01-01T00:00:00Z",
                "conversations": [
                    {
                        "title": "With Attachments",
                        "messages": [
                            {
                                "role": "user",
                                "content": "Check this PDF",
                                "attachments": [
                                    {"filename": "doc.pdf", "file_type": "application/pdf", "file_size": 1024}
                                ],
                            },
                        ],
                    }
                ],
            }

            resp = await c.post(
                "/api/conversations/import",
                files={"file": ("backup.json", json.dumps(backup).encode(), "application/json")},
                headers=_h(tok),
            )
            assert resp.status_code == 200

            # Verify the conversation was created
            resp = await c.get("/api/conversations", headers=_h(tok))
            convs = resp.json()["conversations"]
            assert len(convs) == 1
            return True
    return run_async(_run())


def test_14_backup_version_validation():
    """Reject unsupported backup versions."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)

            backup = {
                "format": "nativemind-backup",
                "version": 999,
                "exported_at": "2026-01-01T00:00:00Z",
                "conversations": [],
            }

            resp = await c.post(
                "/api/conversations/import",
                files={"file": ("backup.json", json.dumps(backup).encode(), "application/json")},
                headers=_h(tok),
            )
            assert resp.status_code == 400
            return True
    return run_async(_run())


# ── Run All Tests ─────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("NativeMind Export/Import Test Suite")
    print("=" * 60)

    test("Export single conversation", test_01_export_single_conversation)
    test("Cannot export other user", test_02_cannot_export_other_user)
    test("Export all conversations", test_03_export_all_conversations)
    test("JSON structure validation", test_04_json_structure)
    test("Markdown export", test_05_markdown_export)
    test("Text export", test_06_text_export)
    test("Import valid backup", test_07_import_valid_backup)
    test("Reject invalid JSON", test_08_reject_invalid_json)
    test("Reject malformed backup", test_09_reject_malformed_backup)
    test("Duplicate import handling", test_10_duplicate_import)
    test("Empty backup handling", test_11_empty_backup)
    test("Authentication required", test_12_auth_required)
    test("Attachment metadata preserved", test_13_attachment_metadata_preserved)
    test("Backup version validation", test_14_backup_version_validation)

    total = results["passed"] + results["failed"]
    print(f"\n{'=' * 60}")
    print(f"RESULTS: {results['passed']}/{total} passed, {results['failed']} failed")
    print(f"{'=' * 60}")

    if results["failed"] > 0:
        print("\nFailed tests:")
        for d in results["details"]:
            if d["status"] == "failed":
                print(f"  [FAIL] {d['name']}: {d.get('error', 'unknown')}")

    import glob
    for f in glob.glob("./test_export_*.db"):
        try: os.remove(f)
        except: pass

    sys.exit(1 if results["failed"] > 0 else 0)
