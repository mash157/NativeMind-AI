"""Document service for processing uploaded files.

Handles:
- Image validation and base64 preparation
- PDF text extraction (PyMuPDF)
- PDF page rendering to images for scanned/visual PDFs
- Scanned PDF detection
- Intelligent text selection for large PDFs

Edge case handling:
- Corrupted/encrypted PDFs → clear error message
- Very large PDFs → page count and text length limits
- Large rendered images → per-page size cap
- Resource cleanup → context managers for fitz docs
"""

import base64
import re
import logging
import time
from typing import Optional

logger = logging.getLogger(__name__)

# Minimum characters of extracted text per page to consider it "text-based"
MIN_TEXT_PER_PAGE = 30

# Safety limits
MAX_TEXT_EXTRACT_PAGES = 150   # Don't extract text from more than 150 pages
MAX_RENDER_PAGES = 4          # Max pages to render as images (reduced for VL model)
MAX_RENDERED_IMAGE_BYTES = 4_000_000  # ~4MB per rendered page (PNG)
MAX_TOTAL_RENDER_B64_CHARS = 12_000_000  # ~12MB total base64 for all rendered pages
MAX_TOTAL_EXTRACT_CHARS = 80_000      # Cap total extracted text

# Context limits (chars, ~4 chars per token)
MAX_CONTEXT_CHARS = 12000     # Safe for 16K context: ~3000 tokens for text
MAX_CONTEXT_CHARS_VL = 2800   # Safe for 4K context: ~700 tokens for VL

# Rendering DPI — lower for smaller images that Ollama can process
RENDER_DPI = 100              # 100 DPI for scanned PDF pages (was 150)


def _import_pymupdf():
    """Import pymupdf, falling back to legacy fitz if needed."""
    try:
        import pymupdf
        return pymupdf
    except ImportError:
        pass
    try:
        import fitz
        logger.warning("[PDF] Using deprecated 'fitz' import. Run: pip install --upgrade PyMuPDF")
        return fitz
    except ImportError:
        return None


def extract_pdf_text(pdf_bytes: bytes) -> Optional[str]:
    """Extract text from a PDF using PyMuPDF.

    Returns extracted text or None on failure.
    Limits extraction to MAX_TEXT_EXTRACT_PAGES to avoid memory issues.
    """
    pymupdf = _import_pymupdf()
    if pymupdf is None:
        logger.error("PyMuPDF not installed. Run: pip install PyMuPDF")
        return None

    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        text_parts = []
        total_pages = len(doc)
        pages_to_extract = min(total_pages, MAX_TEXT_EXTRACT_PAGES)

        for page_num in range(pages_to_extract):
            page = doc[page_num]
            page_text = page.get_text()
            if page_text and page_text.strip():
                text_parts.append(f"--- Page {page_num + 1} ---\n{page_text.strip()}")
        doc.close()

        if not text_parts:
            return None

        result = "\n\n".join(text_parts)

        if total_pages > MAX_TEXT_EXTRACT_PAGES:
            logger.warning(
                "[PDF] Extracted text from first %d of %d pages (limit: %d)",
                pages_to_extract, total_pages, MAX_TEXT_EXTRACT_PAGES,
            )

        return result
    except Exception as e:
        error_msg = str(e).lower()
        if "encrypted" in error_msg or "password" in error_msg:
            logger.error("[PDF] PDF is password-protected: %s", str(e))
        elif "corrupt" in error_msg or "invalid" in error_msg or "malformed" in error_msg:
            logger.error("[PDF] PDF appears corrupted: %s", str(e))
        else:
            logger.error("[PDF] Text extraction failed: %s", str(e))
        return None


def is_scanned_pdf(pdf_bytes: bytes) -> bool:
    """Detect if a PDF is scanned/image-only by checking text content per page.

    Returns True if most pages have little or no extractable text.
    Uses improved detection: checks meaningful (non-whitespace) character count.
    """
    pymupdf = _import_pymupdf()
    if pymupdf is None:
        return False

    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        total_pages = len(doc)
        if total_pages == 0:
            doc.close()
            return True

        scanned_pages = 0
        pages_to_check = min(total_pages, MAX_TEXT_EXTRACT_PAGES)

        for page_num in range(pages_to_check):
            page = doc[page_num]
            page_text = page.get_text()
            # Count meaningful characters (non-whitespace)
            meaningful_chars = len(re.sub(r'\s+', '', page_text))
            if meaningful_chars < MIN_TEXT_PER_PAGE:
                scanned_pages += 1
        doc.close()

        is_scanned = scanned_pages > pages_to_check / 2
        logger.info(
            "[PDF] Scanned detection: %d/%d pages have < %d meaningful chars -> %s",
            scanned_pages, pages_to_check, MIN_TEXT_PER_PAGE,
            "scanned" if is_scanned else "text-based",
        )
        return is_scanned
    except Exception as e:
        logger.warning("[PDF] Scanned detection failed, assuming text-based: %s", str(e))
        return False


def render_pdf_pages_to_images(
    pdf_bytes: bytes,
    max_pages: int = MAX_RENDER_PAGES,
    dpi: int = RENDER_DPI,
) -> list[str]:
    """Render PDF pages to base64-encoded PNG images.

    Returns a list of base64 strings, one per rendered page.
    Caps total base64 at MAX_TOTAL_RENDER_B64_CHARS to prevent Ollama overload.
    """
    pymupdf = _import_pymupdf()
    if pymupdf is None:
        logger.error("PyMuPDF not installed, cannot render pages")
        return []

    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        images = []
        total_b64_chars = 0
        total_pages = len(doc)
        pages_to_render = min(total_pages, max_pages)

        for page_num in range(pages_to_render):
            try:
                # Check cumulative size limit
                if total_b64_chars >= MAX_TOTAL_RENDER_B64_CHARS:
                    logger.warning("[PDF] Stopping rendering at page %d — total size limit reached (%d chars)",
                                   page_num + 1, total_b64_chars)
                    break

                page = doc[page_num]
                zoom = dpi / 72.0
                mat = pymupdf.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat)

                # If image is too large, reduce DPI
                estimated_size = pix.width * pix.height * 3
                if estimated_size > MAX_RENDERED_IMAGE_BYTES * 2:
                    low_zoom = (dpi / 2.0) / 72.0
                    low_mat = pymupdf.Matrix(low_zoom, low_zoom)
                    pix = page.get_pixmap(matrix=low_mat)
                    logger.info("[PDF] Page %d re-rendered at lower DPI", page_num + 1)

                png_bytes = pix.tobytes("png")

                # Per-page check: skip if single page exceeds limit
                if len(png_bytes) > MAX_RENDERED_IMAGE_BYTES * 3:
                    logger.warning("[PDF] Skipping page %d — too large (%d bytes)", page_num + 1, len(png_bytes))
                    continue

                b64 = base64.b64encode(png_bytes).decode("utf-8")
                total_b64_chars += len(b64)
                images.append(b64)
                logger.info("[PDF] Rendered page %d: %dx%d, PNG=%d bytes, b64=%d chars (cumulative=%d)",
                            page_num + 1, pix.width, pix.height, len(png_bytes),
                            len(b64), total_b64_chars)
            except Exception as e:
                logger.warning("[PDF] Failed to render page %d: %s", page_num + 1, str(e))
                continue

        doc.close()

        if total_pages > max_pages:
            logger.warning("[PDF] Rendered first %d of %d pages (limit: %d)", len(images), total_pages, max_pages)

        logger.info("[PDF] Rendering complete: %d pages, total b64=%d chars (%.1f MB)",
                    len(images), total_b64_chars, total_b64_chars * 3 / 4 / 1024 / 1024)
        return images
    except Exception as e:
        error_msg = str(e).lower()
        if "encrypted" in error_msg or "password" in error_msg:
            logger.error("[PDF] Cannot render encrypted PDF: %s", str(e))
        elif "corrupt" in error_msg or "invalid" in error_msg:
            logger.error("[PDF] Cannot render corrupted PDF: %s", str(e))
        else:
            logger.error("[PDF] Page rendering failed: %s", str(e))
        return []


def select_relevant_text(full_text: str, question: str, max_chars: int = MAX_CONTEXT_CHARS) -> str:
    """Select the most relevant sections from extracted PDF text.

    Strategy:
    1. Split text into page-based chunks
    2. Score each chunk by keyword overlap with the question
    3. Select top-scoring chunks until we hit the char limit
    4. Always include first and last chunk for context
    """
    if not full_text or len(full_text) <= max_chars:
        return full_text

    # Split into page chunks
    chunks = re.split(r'--- Page \d+ ---\n', full_text)
    chunks = [c.strip() for c in chunks if c.strip()]

    if not chunks:
        return full_text[:max_chars]

    # Extract meaningful keywords from the question (3+ chars, lowercase)
    question_words = set(
        w.lower() for w in re.findall(r'[a-zA-Z]{3,}', question)
    )

    # Score each chunk by keyword overlap
    scored = []
    for i, chunk in enumerate(chunks):
        chunk_words = set(w.lower() for w in re.findall(r'[a-zA-Z]{3,}', chunk))
        overlap = len(question_words & chunk_words)
        scored.append((overlap, i, chunk))

    # Sort by score descending, then by original order
    scored.sort(key=lambda x: (-x[0], x[1]))

    # Always include first and last chunk
    selected_indices = set()
    selected_indices.add(0)
    if len(chunks) > 1:
        selected_indices.add(len(chunks) - 1)

    # Add top-scored chunks until we hit the limit
    available = max_chars
    # Reserve space for first/last chunks
    for idx in sorted(selected_indices):
        available -= len(chunks[idx]) + 100  # 100 for separators

    for score, idx, chunk in scored:
        if idx in selected_indices:
            continue
        if available <= 0:
            break
        chunk_len = len(chunk) + 100
        if chunk_len <= available:
            selected_indices.add(idx)
            available -= chunk_len

    # Build result in original order
    selected = [chunks[i] for i in sorted(selected_indices)]
    result = "\n\n---\n\n".join(selected)

    # Final safety truncation
    if len(result) > max_chars:
        result = result[:max_chars] + "\n\n[Content truncated to fit context limits]"

    logger.info(
        "[PDF] Selected %d/%d chunks (%d chars) for question: '%s'",
        len(selected), len(chunks), len(result), question[:50],
    )
    return result


def process_pdf(
    pdf_base64: str,
    filename: str = "document.pdf",
) -> dict:
    """Process a PDF attachment: extract text, detect scanned, render pages.

    Returns a dict with:
        - text: extracted text (or None)
        - is_scanned: bool
        - rendered_images: list of base64 PNG strings (for scanned PDFs)
        - error: error message (or None)
    """
    try:
        pdf_bytes = base64.b64decode(pdf_base64)
    except Exception as e:
        return {
            "text": None,
            "is_scanned": False,
            "rendered_images": [],
            "error": f"Failed to decode PDF data: {e}",
        }

    file_size_mb = len(pdf_bytes) / (1024 * 1024)
    logger.info("[PDF] Processing: %s (%.1f MB)", filename, file_size_mb)

    if len(pdf_bytes) < 100:
        return {
            "text": None,
            "is_scanned": False,
            "rendered_images": [],
            "error": "File is too small to be a valid PDF.",
        }

    # Step 1: Extract text
    logger.info("[PDF DEBUG] Text extraction started...")
    t_extract = time.time()
    text = extract_pdf_text(pdf_bytes)
    text_len = len(text) if text else 0
    logger.info("[PDF DEBUG] Text extraction completed in %.2fs: %d chars", time.time() - t_extract, text_len)

    # Step 2: Detect if scanned
    logger.info("[PDF DEBUG] Scanned detection started...")
    t_scan = time.time()
    scanned = is_scanned_pdf(pdf_bytes)
    logger.info("[PDF DEBUG] Scanned detection completed in %.2fs: is_scanned=%s", time.time() - t_scan, scanned)

    # Step 3: If scanned or text is sparse, render pages as images
    rendered_images = []
    if scanned or text_len < 100:
        logger.info("[PDF DEBUG] Rendering pages as images (DPI=%d, max_pages=%d)...", RENDER_DPI, MAX_RENDER_PAGES)
        t_render = time.time()
        rendered_images = render_pdf_pages_to_images(pdf_bytes, max_pages=MAX_RENDER_PAGES)
        logger.info("[PDF DEBUG] Rendering completed in %.2fs: %d page(s)", time.time() - t_render, len(rendered_images))

        if not rendered_images and not text:
            return {
                "text": None,
                "is_scanned": scanned,
                "rendered_images": [],
                "error": (
                    "Could not extract text or render pages from this PDF. "
                    "The file may be corrupted, encrypted, or not a valid PDF."
                ),
            }
    else:
        logger.info("[PDF] Text-based PDF, no page rendering needed")

    # Truncate text if it exceeds the cap
    if text and len(text) > MAX_TOTAL_EXTRACT_CHARS:
        text = text[:MAX_TOTAL_EXTRACT_CHARS] + "\n\n[Document truncated for storage limits]"
        logger.info("[PDF] Truncated extracted text to %d chars", MAX_TOTAL_EXTRACT_CHARS)

    return {
        "text": text,
        "is_scanned": scanned,
        "rendered_images": rendered_images,
        "error": None,
    }


def prepare_pdf_text_context(text: str, question: str = "", max_length: int = MAX_CONTEXT_CHARS) -> str:
    """Prepare extracted PDF text for AI context.

    If text exceeds max_length, uses relevance-based selection
    to pick the most relevant sections for the given question.
    """
    if not text:
        return ""

    if len(text) <= max_length:
        return text

    # Use relevance-based selection for large documents
    if question:
        return select_relevant_text(text, question, max_chars=max_length)
    else:
        # No question available — use beginning + end
        half = max_length // 2
        return (
            text[:half]
            + "\n\n[... middle section omitted for context limits ...]\n\n"
            + text[-half:]
            + "\n\n[Document truncated to fit context limits]"
        )
