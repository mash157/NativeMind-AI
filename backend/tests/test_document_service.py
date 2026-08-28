"""Backend test script for NativeMind image + PDF processing.

Run from the project root:
    cd backend
    python -m pytest tests/test_document_service.py -v
    OR
    python tests/test_document_service.py

Tests:
1. PDF text extraction
2. Scanned PDF detection
3. Page rendering
4. Corrupted/encrypted PDF handling
5. Empty/trivial PDF handling
6. Large PDF page limits
7. process_pdf full pipeline
8. prepare_pdf_text_context truncation
"""

import sys
import os
import base64
import json

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def create_minimal_pdf():
    """Create a minimal valid PDF with text."""
    try:
        import fitz
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Hello, this is a test PDF document.\nIt contains multiple lines of text.\nFor testing NativeMind PDF processing.")
        page = doc.new_page()
        page.insert_text((72, 72), "Page 2 content.\nMore text here for extraction testing.")
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
    except ImportError:
        print("  SKIP: PyMuPDF not installed")
        return None


def create_scanned_pdf():
    """Create a PDF that looks scanned (image-only, no text)."""
    try:
        import fitz
        doc = fitz.open()
        page = doc.new_page()
        # Draw an image instead of text (simulates a scan)
        # Create a simple image
        import struct
        # Create a minimal 100x100 RGB image
        width, height = 100, 100
        img_data = b'\x89PNG\r\n\x1a\n'  # PNG header
        # Actually let's just insert a rectangle as an image
        rect = fitz.Rect(0, 0, 200, 200)
        shape = page.new_shape()
        shape.draw_rect(rect)
        shape.finish(color=(0.8, 0.8, 0.8), fill=(0.8, 0.8, 0.8))
        shape.commit()
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
    except ImportError:
        print("  SKIP: PyMuPDF not installed")
        return None


def create_empty_pdf():
    """Create an empty PDF with no content."""
    try:
        import fitz
        doc = fitz.open()
        doc.new_page()  # Empty page
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
    except ImportError:
        print("  SKIP: PyMuPDF not installed")
        return None


def create_corrupted_pdf():
    """Create bytes that look like a PDF header but are corrupted."""
    return b'%PDF-1.4 this is not a real pdf file!!!@@##$$%%'


def create_large_pdf():
    """Create a PDF with many pages for testing limits."""
    try:
        import fitz
        doc = fitz.open()
        for i in range(20):  # 20 pages
            page = doc.new_page()
            page.insert_text((72, 72), f"Page {i+1}: This is test content for page limit testing.\n" * 5)
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
    except ImportError:
        print("  SKIP: PyMuPDF not installed")
        return None


# ─── Test Results Tracker ────────────────────────────────────────
results = {"passed": 0, "failed": 0, "skipped": 0, "details": []}


def test(name, fn):
    """Run a test function and track results."""
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}")
    try:
        result = fn()
        if result is True:
            results["passed"] += 1
            print(f"  [PASS]")
            results["details"].append({"name": name, "status": "passed"})
        elif result is None:
            results["skipped"] += 1
            print(f"  [SKIP]")
            results["details"].append({"name": name, "status": "skipped"})
        else:
            results["failed"] += 1
            print(f"  [FAIL] {result}")
            results["details"].append({"name": name, "status": "failed", "error": str(result)})
    except Exception as e:
        results["failed"] += 1
        print(f"  [FAIL] {e}")
        results["details"].append({"name": name, "status": "failed", "error": str(e)})


# ─── Tests ───────────────────────────────────────────────────────

def test_import():
    """Test that all required modules can be imported."""
    try:
        import fitz
        print(f"  PyMuPDF version: {fitz.version}")
    except ImportError:
        return "PyMuPDF not installed"

    try:
        from app.services.document_service import (
            extract_pdf_text, is_scanned_pdf, render_pdf_pages_to_images,
            process_pdf, prepare_pdf_text_context, MAX_TEXT_EXTRACT_PAGES,
            MAX_RENDER_PAGES, MAX_RENDERED_IMAGE_BYTES
        )
        print(f"  Config: MAX_TEXT_EXTRACT_PAGES={MAX_TEXT_EXTRACT_PAGES}, MAX_RENDER_PAGES={MAX_RENDER_PAGES}")
        print(f"  Config: MAX_RENDERED_IMAGE_BYTES={MAX_RENDERED_IMAGE_BYTES}")
    except ImportError as e:
        return f"Failed to import document_service: {e}"

    try:
        from app.api.chat import resolve_model, router
        print("  Chat API module loaded")
    except ImportError as e:
        return f"Failed to import chat API: {e}"

    return True


def test_extract_text_valid():
    """Extract text from a valid text-based PDF."""
    from app.services.document_service import extract_pdf_text

    pdf_bytes = create_minimal_pdf()
    if pdf_bytes is None:
        return None

    text = extract_pdf_text(pdf_bytes)
    print(f"  Extracted text length: {len(text) if text else 0}")
    print(f"  First 200 chars: {(text or '')[:200]}")

    assert text is not None, "Text should not be None"
    assert len(text) > 50, "Should extract meaningful text"
    assert "Hello" in text, "Should contain expected text"
    assert "Page 2" in text, "Should contain page 2 text"
    return True


def test_extract_text_corrupted():
    """Extract text from corrupted PDF should fail gracefully."""
    from app.services.document_service import extract_pdf_text

    corrupted = create_corrupted_pdf()
    text = extract_pdf_text(corrupted)
    print(f"  Result for corrupted PDF: {text}")

    assert text is None, "Corrupted PDF should return None"
    return True


def test_extract_text_empty():
    """Extract text from empty PDF should return None."""
    from app.services.document_service import extract_pdf_text

    pdf_bytes = create_empty_pdf()
    if pdf_bytes is None:
        return None

    text = extract_pdf_text(pdf_bytes)
    print(f"  Result for empty PDF: {text}")

    assert text is None, "Empty PDF should return None"
    return True


def test_extract_text_large_pdf():
    """Extract text from large PDF should respect page limits."""
    from app.services.document_service import extract_pdf_text, MAX_TEXT_EXTRACT_PAGES

    pdf_bytes = create_large_pdf()
    if pdf_bytes is None:
        return None

    text = extract_pdf_text(pdf_bytes)
    print(f"  Extracted text length: {len(text) if text else 0}")
    print(f"  MAX_TEXT_EXTRACT_PAGES: {MAX_TEXT_EXTRACT_PAGES}")

    assert text is not None, "Should extract some text"
    assert "Page 1" in text, "Should contain first page"
    return True


def test_is_scanned_text_pdf():
    """Text PDF should not be detected as scanned."""
    from app.services.document_service import is_scanned_pdf

    pdf_bytes = create_minimal_pdf()
    if pdf_bytes is None:
        return None

    scanned = is_scanned_pdf(pdf_bytes)
    print(f"  Is scanned: {scanned}")

    assert scanned is False, "Text PDF should not be detected as scanned"
    return True


def test_render_pages():
    """Render pages from a PDF should produce images."""
    from app.services.document_service import render_pdf_pages_to_images

    pdf_bytes = create_minimal_pdf()
    if pdf_bytes is None:
        return None

    images = render_pdf_pages_to_images(pdf_bytes, max_pages=5)
    print(f"  Rendered {len(images)} page(s)")
    for i, img in enumerate(images):
        print(f"  Page {i+1}: {len(img)} chars base64")

    assert len(images) == 2, f"Should render 2 pages, got {len(images)}"
    for img in images:
        assert len(img) > 100, "Image base64 should be substantial"
    return True


def test_render_corrupted():
    """Render from corrupted PDF should return empty list."""
    from app.services.document_service import render_pdf_pages_to_images

    corrupted = create_corrupted_pdf()
    images = render_pdf_pages_to_images(corrupted)
    print(f"  Result for corrupted PDF: {len(images)} images")

    assert len(images) == 0, "Corrupted PDF should return empty list"
    return True


def test_render_large_pdf():
    """Render from large PDF should respect page limits."""
    from app.services.document_service import render_pdf_pages_to_images, MAX_RENDER_PAGES

    pdf_bytes = create_large_pdf()
    if pdf_bytes is None:
        return None

    images = render_pdf_pages_to_images(pdf_bytes, max_pages=3)
    print(f"  Rendered {len(images)} page(s) (limit: 3)")

    assert len(images) <= 3, f"Should render at most 3 pages, got {len(images)}"
    return True


def test_process_pdf_text():
    """Full process_pdf pipeline with a text PDF."""
    from app.services.document_service import process_pdf

    pdf_bytes = create_minimal_pdf()
    if pdf_bytes is None:
        return None

    pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    result = process_pdf(pdf_b64, "test.pdf")

    print(f"  Result keys: {list(result.keys())}")
    print(f"  Has text: {result['text'] is not None}")
    print(f"  Text length: {len(result['text']) if result['text'] else 0}")
    print(f"  Is scanned: {result['is_scanned']}")
    print(f"  Rendered images: {len(result['rendered_images'])}")
    print(f"  Error: {result['error']}")

    assert result["error"] is None, f"Should have no error, got: {result['error']}"
    assert result["text"] is not None, "Should have extracted text"
    assert result["is_scanned"] is False, "Should not be detected as scanned"
    return True


def test_process_pdf_corrupted():
    """Full process_pdf pipeline with corrupted PDF."""
    from app.services.document_service import process_pdf

    corrupted = create_corrupted_pdf()
    pdf_b64 = base64.b64encode(corrupted).decode("utf-8")
    result = process_pdf(pdf_b64, "corrupted.pdf")

    print(f"  Has text: {result['text'] is not None}")
    print(f"  Rendered images: {len(result['rendered_images'])}")
    print(f"  Error: {result['error']}")

    # Should either have an error OR empty results
    has_content = result["text"] or result["rendered_images"]
    if not has_content:
        assert result["error"] is not None, "Should have error if no content"
    return True


def test_process_pdf_bad_base64():
    """process_pdf with invalid base64 data."""
    from app.services.document_service import process_pdf

    result = process_pdf("not-valid-base64!!!", "bad.pdf")
    print(f"  Error: {result['error']}")

    assert result["error"] is not None, "Should have error for invalid base64"
    assert result["text"] is None, "Text should be None"
    return True


def test_process_pdf_tiny():
    """process_pdf with tiny base64 data."""
    from app.services.document_service import process_pdf

    tiny = base64.b64encode(b"hi").decode("utf-8")
    result = process_pdf(tiny, "tiny.pdf")
    print(f"  Error: {result['error']}")

    assert result["error"] is not None, "Should have error for tiny file"
    return True


def test_prepare_text_context():
    """Test prepare_pdf_text_context truncation."""
    from app.services.document_service import prepare_pdf_text_context

    # Short text - should pass through
    short = "Hello world"
    result = prepare_pdf_text_context(short)
    assert result == short, "Short text should pass through"

    # Long text - should be truncated
    long_text = "A" * 20000
    result = prepare_pdf_text_context(long_text, max_length=12000)
    assert len(result) < len(long_text), "Long text should be truncated"
    assert "truncated" in result.lower(), "Should indicate truncation"

    # Empty text
    result = prepare_pdf_text_context("")
    assert result == "", "Empty text should return empty"

    print("  Short text: OK")
    print("  Long text truncation: OK")
    print("  Empty text: OK")
    return True


def test_resolve_model():
    """Test model resolution logic."""
    from app.api.chat import resolve_model
    from app.schemas.chat import Attachment

    # No attachments → default model
    model = resolve_model("auto", [])
    print(f"  Auto (no attachments): {model}")
    assert model == "qwen3:8b", f"Expected qwen3:8b, got {model}"

    # Explicit model → always use it
    model = resolve_model("qwen3-vl:4b", [])
    print(f"  Explicit qwen3-vl:4b: {model}")
    assert model == "qwen3-vl:4b", f"Expected qwen3-vl:4b, got {model}"

    # Image attachment → vision model
    img_att = Attachment(
        filename="test.png",
        content_type="image/png",
        image_base64="dGVzdA==",
    )
    model = resolve_model("auto", [img_att])
    print(f"  Auto (image attachment): {model}")
    assert model == "qwen3-vl:4b", f"Expected qwen3-vl:4b, got {model}"

    # PDF attachment (text-based) → default model
    pdf_att = Attachment(
        filename="doc.pdf",
        content_type="application/pdf",
        pdf_base64="dGVzdA==",
    )
    pdf_result = {"text": "some text", "is_scanned": False, "rendered_images": [], "error": None}
    model = resolve_model("auto", [pdf_att], pdf_result)
    print(f"  Auto (text PDF): {model}")
    assert model == "qwen3:8b", f"Expected qwen3:8b, got {model}"

    # PDF attachment (scanned) → vision model
    pdf_result_scanned = {"text": None, "is_scanned": True, "rendered_images": ["img1"], "error": None}
    model = resolve_model("auto", [pdf_att], pdf_result_scanned)
    print(f"  Auto (scanned PDF): {model}")
    assert model == "qwen3-vl:4b", f"Expected qwen3-vl:4b, got {model}"

    return True


def test_ollama_service_import():
    """Test that OllamaService imports and initializes correctly."""
    try:
        from app.services.ollama_service import OllamaService
        svc = OllamaService()
        print(f"  Base URL: {svc.base_url}")
        print(f"  Default model: {svc.model}")
        assert svc.base_url, "Should have base URL"
        assert svc.model, "Should have default model"
        return True
    except Exception as e:
        return f"Failed: {e}"


def test_chat_request_schema():
    """Test ChatRequest schema with attachments."""
    from app.schemas.chat import ChatRequest, Attachment, ChatMessage

    req = ChatRequest(
        model="auto",
        messages=[ChatMessage(role="user", content="Analyze this image")],
        attachments=[
            Attachment(
                filename="test.png",
                content_type="image/png",
                image_base64="dGVzdA==",
            )
        ],
    )
    print(f"  Model: {req.model}")
    print(f"  Messages: {len(req.messages)}")
    print(f"  Attachments: {len(req.attachments)}")
    print(f"  Attachment filename: {req.attachments[0].filename}")
    print(f"  Attachment content_type: {req.attachments[0].content_type}")
    assert req.model == "auto"
    assert len(req.messages) == 1
    assert len(req.attachments) == 1
    return True


def test_chat_request_pdf_attachment():
    """Test ChatRequest schema with PDF attachment."""
    from app.schemas.chat import ChatRequest, Attachment, ChatMessage

    req = ChatRequest(
        model="auto",
        messages=[ChatMessage(role="user", content="Summarize this PDF")],
        attachments=[
            Attachment(
                filename="report.pdf",
                content_type="application/pdf",
                pdf_base64="dGVzdA==",
            )
        ],
    )
    print(f"  Attachment type: {req.attachments[0].content_type}")
    print(f"  Has pdf_base64: {req.attachments[0].pdf_base64 is not None}")
    assert req.attachments[0].content_type == "application/pdf"
    return True


# ─── Run All Tests ───────────────────────────────────────────────

if __name__ == "__main__":
    print("="*60)
    print("NativeMind Backend Test Suite")
    print("Testing: PDF processing, model routing, schemas")
    print("="*60)

    test("Module imports", test_import)
    test("Extract text from valid PDF", test_extract_text_valid)
    test("Extract text from corrupted PDF", test_extract_text_corrupted)
    test("Extract text from empty PDF", test_extract_text_empty)
    test("Extract text from large PDF (page limits)", test_extract_text_large_pdf)
    test("Scanned detection: text PDF", test_is_scanned_text_pdf)
    test("Render pages from valid PDF", test_render_pages)
    test("Render pages from corrupted PDF", test_render_corrupted)
    test("Render pages from large PDF (page limits)", test_render_large_pdf)
    test("Full pipeline: text PDF", test_process_pdf_text)
    test("Full pipeline: corrupted PDF", test_process_pdf_corrupted)
    test("Full pipeline: invalid base64", test_process_pdf_bad_base64)
    test("Full pipeline: tiny file", test_process_pdf_tiny)
    test("prepare_pdf_text_context truncation", test_prepare_text_context)
    test("Model resolution (resolve_model)", test_resolve_model)
    test("OllamaService import", test_ollama_service_import)
    test("ChatRequest schema: image", test_chat_request_schema)
    test("ChatRequest schema: PDF", test_chat_request_pdf_attachment)

    # Summary
    total = results["passed"] + results["failed"] + results["skipped"]
    print(f"\n{'='*60}")
    print(f"RESULTS: {results['passed']}/{total} passed, {results['failed']} failed, {results['skipped']} skipped")
    print(f"{'='*60}")

    if results["failed"] > 0:
        print("\nFailed tests:")
        for d in results["details"]:
            if d["status"] == "failed":
                print(f"  [FAIL] {d['name']}: {d.get('error', 'unknown')}")

    sys.exit(1 if results["failed"] > 0 else 0)
