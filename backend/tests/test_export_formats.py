"""Export format tests: PDF, DOCX, JSON, Markdown, Text.

Run from the backend directory:
    cd backend
    python tests/test_export_formats.py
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

TEST_DB = f"sqlite+aiosqlite:///./test_export_fmt_{uuid.uuid4().hex[:8]}.db"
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


async def _create_conversation_with_messages(client, tok, title="Test Chat", msg_count=3):
    """Helper: create a conversation with messages and return its ID."""
    resp = await client.post("/api/conversations", json={"title": title}, headers=_h(tok))
    assert resp.status_code == 201
    conv_id = resp.json()["id"]

    # Use /api/chat to create messages (but Ollama might not be running)
    # Instead, create messages via direct import into DB
    from app.models.conversation import Conversation, Message
    from app.database import async_session_factory

    async with async_session_factory() as session:
        for i in range(msg_count):
            role = "user" if i % 2 == 0 else "assistant"
            content = f"User message {i}" if role == "user" else f"AI response {i}: This is a helpful answer about topic {i}."
            model = None if role == "user" else "qwen3:8b"
            msg = Message(
                conversation_id=conv_id,
                role=role,
                content=content,
                model=model,
            )
            session.add(msg)
        await session.commit()

    return conv_id


def _h(token):
    return {"Authorization": f"Bearer {token}"}


# ── Tests ──────────────────────────────────────────────────────────────


def test_01_json_export():
    """JSON export produces valid backup."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "JSON Test")
            resp = await c.get(f"/api/conversations/{conv_id}/export", headers=_h(tok))
            assert resp.status_code == 200
            data = resp.json()
            assert data["format"] == "nativemind-backup"
            assert len(data["conversations"]) == 1
            assert len(data["conversations"][0]["messages"]) == 3
            return True
    return run_async(_run())


def test_02_pdf_export():
    """PDF export produces valid PDF bytes."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "PDF Test")
            resp = await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok))
            assert resp.status_code == 200
            assert resp.headers["content-type"] == "application/pdf"
            pdf_bytes = resp.content
            # Verify it starts with PDF header
            assert pdf_bytes[:5] == b"%PDF-", f"Not a valid PDF: {pdf_bytes[:20]}"
            assert len(pdf_bytes) > 100, "PDF is too small"
            # Verify filename in header
            disposition = resp.headers.get("content-disposition", "")
            assert "NativeMind" in disposition
            assert ".pdf" in disposition
            print(f"  PDF size: {len(pdf_bytes)} bytes")
            return True
    return run_async(_run())


def test_03_docx_export():
    """DOCX export produces valid Word document."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "Word Test")
            resp = await c.get(f"/api/conversations/{conv_id}/export/docx", headers=_h(tok))
            assert resp.status_code == 200
            assert "wordprocessingml" in resp.headers["content-type"]
            docx_bytes = resp.content
            # Verify it's a valid DOCX (ZIP with word/document.xml)
            import zipfile
            import io
            z = zipfile.ZipFile(io.BytesIO(docx_bytes))
            names = z.namelist()
            assert "word/document.xml" in names, f"Not a valid DOCX: {names}"
            assert len(docx_bytes) > 100, "DOCX is too small"
            # Verify filename
            disposition = resp.headers.get("content-disposition", "")
            assert "NativeMind" in disposition
            assert ".docx" in disposition
            print(f"  DOCX size: {len(docx_bytes)} bytes")
            return True
    return run_async(_run())


def test_04_markdown_export():
    """Markdown export produces correct format."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "MD Test")
            resp = await c.get(f"/api/conversations/{conv_id}/export/markdown", headers=_h(tok))
            assert resp.status_code == 200
            content = resp.text
            assert "# MD Test" in content
            assert "NativeMind" in content
            return True
    return run_async(_run())


def test_05_text_export():
    """Text export produces correct format."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "Text Test")
            resp = await c.get(f"/api/conversations/{conv_id}/export/text", headers=_h(tok))
            assert resp.status_code == 200
            content = resp.text
            assert "Text Test" in content
            return True
    return run_async(_run())


def test_06_empty_conversation_pdf():
    """PDF export works for empty conversation."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "Empty"}, headers=_h(tok))
            conv_id = resp.json()["id"]
            resp = await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok))
            assert resp.status_code == 200
            assert resp.content[:5] == b"%PDF-"
            return True
    return run_async(_run())


def test_07_empty_conversation_docx():
    """DOCX export works for empty conversation."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "Empty"}, headers=_h(tok))
            conv_id = resp.json()["id"]
            resp = await c.get(f"/api/conversations/{conv_id}/export/docx", headers=_h(tok))
            assert resp.status_code == 200
            import zipfile, io
            z = zipfile.ZipFile(io.BytesIO(resp.content))
            assert "word/document.xml" in z.namelist()
            return True
    return run_async(_run())


def test_08_long_conversation_pdf():
    """PDF handles long conversations without errors."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "Long Chat", msg_count=50)
            resp = await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok))
            assert resp.status_code == 200
            assert resp.content[:5] == b"%PDF-"
            print(f"  Long conversation PDF: {len(resp.content)} bytes")
            return True
    return run_async(_run())


def test_09_long_conversation_docx():
    """DOCX handles long conversations without errors."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "Long Word", msg_count=50)
            resp = await c.get(f"/api/conversations/{conv_id}/export/docx", headers=_h(tok))
            assert resp.status_code == 200
            import zipfile, io
            z = zipfile.ZipFile(io.BytesIO(resp.content))
            assert "word/document.xml" in z.namelist()
            print(f"  Long conversation DOCX: {len(resp.content)} bytes")
            return True
    return run_async(_run())


def test_10_markdown_content_pdf():
    """PDF handles markdown formatting (headings, bullets, code)."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            # Create conversation
            resp = await c.post("/api/conversations", json={"title": "MD Content"}, headers=_h(tok))
            conv_id = resp.json()["id"]

            from app.models.conversation import Message
            from app.database import async_session_factory

            md_content = """## Heading\n\n**Bold text** and *italic text*\n\n- Bullet one\n- Bullet two\n\n1. First item\n2. Second item\n\n```python\nprint("Hello World")\n```\n\nRegular paragraph with `inline code`."""

            async with async_session_factory() as session:
                session.add(Message(conversation_id=conv_id, role="user", content="Show me some markdown"))
                session.add(Message(conversation_id=conv_id, role="assistant", content=md_content, model="qwen3:8b"))
                await session.commit()

            resp = await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok))
            assert resp.status_code == 200
            assert resp.content[:5] == b"%PDF-"
            return True
    return run_async(_run())


def test_11_markdown_content_docx():
    """DOCX handles markdown formatting."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "MD Word"}, headers=_h(tok))
            conv_id = resp.json()["id"]

            from app.models.conversation import Message
            from app.database import async_session_factory

            md_content = "## Heading\n\n- Bullet one\n- Bullet two\n\n```python\nprint('hello')\n```"

            async with async_session_factory() as session:
                session.add(Message(conversation_id=conv_id, role="user", content="Show markdown"))
                session.add(Message(conversation_id=conv_id, role="assistant", content=md_content, model="qwen3:8b"))
                await session.commit()

            resp = await c.get(f"/api/conversations/{conv_id}/export/docx", headers=_h(tok))
            assert resp.status_code == 200
            import zipfile, io
            z = zipfile.ZipFile(io.BytesIO(resp.content))
            assert "word/document.xml" in z.namelist()
            return True
    return run_async(_run())


def test_12_unicode_text_pdf():
    """PDF handles Unicode characters."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "Unicode Chat"}, headers=_h(tok))
            conv_id = resp.json()["id"]

            from app.models.conversation import Message
            from app.database import async_session_factory

            async with async_session_factory() as session:
                session.add(Message(conversation_id=conv_id, role="user", content="Hello in Chinese: \u4f60\u597d"))
                session.add(Message(conversation_id=conv_id, role="assistant", content="Hello! \u2764\ufe0f How can I help?", model="qwen3:8b"))
                await session.commit()

            resp = await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok))
            assert resp.status_code == 200
            assert resp.content[:5] == b"%PDF-"
            return True
    return run_async(_run())


def test_13_special_characters_pdf():
    """PDF handles special characters without corruption."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "Special <chars>"}, headers=_h(tok))
            conv_id = resp.json()["id"]

            from app.models.conversation import Message
            from app.database import async_session_factory

            async with async_session_factory() as session:
                session.add(Message(conversation_id=conv_id, role="user", content="Test & <special> \"chars\" 'single'"))
                session.add(Message(conversation_id=conv_id, role="assistant", content="Handled & properly <>&", model="qwen3:8b"))
                await session.commit()

            resp = await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok))
            assert resp.status_code == 200
            assert resp.content[:5] == b"%PDF-"
            return True
    return run_async(_run())


def test_14_filename_sanitization():
    """Export filenames are sanitized."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            resp = await c.post("/api/conversations", json={"title": "Chat/with\\bad:chars"}, headers=_h(tok))
            conv_id = resp.json()["id"]

            resp = await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok))
            assert resp.status_code == 200
            disposition = resp.headers.get("content-disposition", "")
            # Should not contain / or \ in filename
            assert "/" not in disposition.split("filename=")[-1] if "filename=" in disposition else True
            return True
    return run_async(_run())


def test_15_auth_required():
    """All export formats require authentication."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "Auth Test")

            # Test unauthenticated
            resp_json = await c.get(f"/api/conversations/{conv_id}/export")
            assert resp_json.status_code == 401

            resp_pdf = await c.get(f"/api/conversations/{conv_id}/export/pdf")
            assert resp_pdf.status_code == 401

            resp_docx = await c.get(f"/api/conversations/{conv_id}/export/docx")
            assert resp_docx.status_code == 401

            return True
    return run_async(_run())


def test_16_ownership_check():
    """User A cannot export User B's conversation."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok_a = await _create_user(c, email=f"a_{uuid.uuid4().hex[:8]}@e.com")
            tok_b = await _create_user(c, email=f"b_{uuid.uuid4().hex[:8]}@e.com")

            conv_id = await _create_conversation_with_messages(c, tok_b, "Private")

            # A trying to export B's conversation
            resp = await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok_a))
            assert resp.status_code == 403

            resp = await c.get(f"/api/conversations/{conv_id}/export/docx", headers=_h(tok_a))
            assert resp.status_code == 403

            return True
    return run_async(_run())


def test_17_nonexistent_conversation():
    """Export nonexistent conversation returns 404."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            fake_id = str(uuid.uuid4())

            resp = await c.get(f"/api/conversations/{fake_id}/export/pdf", headers=_h(tok))
            assert resp.status_code == 404

            resp = await c.get(f"/api/conversations/{fake_id}/export/docx", headers=_h(tok))
            assert resp.status_code == 404

            return True
    return run_async(_run())


def test_18_multiple_messages_chronological():
    """Export preserves chronological message order."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "Order Test", msg_count=10)

            # JSON export preserves order
            resp = await c.get(f"/api/conversations/{conv_id}/export", headers=_h(tok))
            data = resp.json()
            msgs = data["conversations"][0]["messages"]
            roles = [m["role"] for m in msgs]
            # Should alternate: user, assistant, user, assistant, ...
            for i in range(0, len(roles), 2):
                assert roles[i] == "user", f"Expected user at index {i}, got {roles[i]}"
            for i in range(1, len(roles), 2):
                assert roles[i] == "assistant", f"Expected assistant at index {i}, got {roles[i]}"
            return True
    return run_async(_run())


def test_19_export_preserves_data():
    """Export does not modify conversation data."""
    async def _run():
        await _setup()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            tok = await _create_user(c)
            conv_id = await _create_conversation_with_messages(c, tok, "Preserve Test")

            # Export PDF
            await c.get(f"/api/conversations/{conv_id}/export/pdf", headers=_h(tok))

            # Verify conversation unchanged
            resp = await c.get(f"/api/conversations/{conv_id}", headers=_h(tok))
            data = resp.json()
            assert data["title"] == "Preserve Test"
            assert len(data["messages"]) == 3

            # Export DOCX
            await c.get(f"/api/conversations/{conv_id}/export/docx", headers=_h(tok))

            # Still unchanged
            resp = await c.get(f"/api/conversations/{conv_id}", headers=_h(tok))
            data = resp.json()
            assert data["title"] == "Preserve Test"
            assert len(data["messages"]) == 3
            return True
    return run_async(_run())


def test_20_export_service_functions():
    """Export service functions work directly."""
    async def _run():
        from app.services.export_service import (
            export_conversation_to_pdf,
            export_conversation_to_docx,
            _sanitize_filename,
            _parse_markdown_paragraphs,
        )

        # Test sanitize
        assert _sanitize_filename("Hello/World") == "Hello_World"
        assert _sanitize_filename("../../../etc/passwd") == ".._.._.._etc_passwd"
        assert _sanitize_filename("") == "conversation"
        assert _sanitize_filename("a" * 200)[:80] == "a" * 80

        # Test markdown parser
        parsed = _parse_markdown_paragraphs("## Title\n\n- bullet\n\n```code```")
        types = [p[0] for p in parsed]
        assert "heading" in types
        assert "bullet" in types
        assert "code" in types

        # Test PDF
        msgs = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!", "model": "qwen3:8b"},
        ]
        pdf = export_conversation_to_pdf("Test", msgs)
        assert pdf[:5] == b"%PDF-"

        # Test DOCX
        docx = export_conversation_to_docx("Test", msgs)
        import zipfile, io
        z = zipfile.ZipFile(io.BytesIO(docx))
        assert "word/document.xml" in z.namelist()

        print("  All service functions work correctly")
        return True
    return run_async(_run())


# ── Run All Tests ─────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("NativeMind Export Format Test Suite")
    print("=" * 60)

    test("JSON export", test_01_json_export)
    test("PDF export", test_02_pdf_export)
    test("DOCX export", test_03_docx_export)
    test("Markdown export", test_04_markdown_export)
    test("Text export", test_05_text_export)
    test("Empty conversation PDF", test_06_empty_conversation_pdf)
    test("Empty conversation DOCX", test_07_empty_conversation_docx)
    test("Long conversation PDF", test_08_long_conversation_pdf)
    test("Long conversation DOCX", test_09_long_conversation_docx)
    test("Markdown content PDF", test_10_markdown_content_pdf)
    test("Markdown content DOCX", test_11_markdown_content_docx)
    test("Unicode text PDF", test_12_unicode_text_pdf)
    test("Special characters PDF", test_13_special_characters_pdf)
    test("Filename sanitization", test_14_filename_sanitization)
    test("Authentication required", test_15_auth_required)
    test("Ownership check", test_16_ownership_check)
    test("Nonexistent conversation", test_17_nonexistent_conversation)
    test("Multiple messages chronological", test_18_multiple_messages_chronological)
    test("Export preserves data", test_19_export_preserves_data)
    test("Export service functions", test_20_export_service_functions)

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
    for f in glob.glob("./test_export_fmt_*.db"):
        try:
            os.remove(f)
        except:
            pass

    sys.exit(1 if results["failed"] > 0 else 0)
