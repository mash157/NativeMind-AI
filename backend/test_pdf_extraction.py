"""Direct PDF extraction diagnostic — test results.pdf independently."""
import sys
import time
import base64
import os

def test_pdf_extraction(pdf_path: str):
    print(f"{'='*60}")
    print(f"PDF EXTRACTION DIAGNOSTIC")
    print(f"{'='*60}")
    
    # 1. File existence and size
    if not os.path.exists(pdf_path):
        print(f"[FAIL] File not found: {pdf_path}")
        sys.exit(1)
    
    file_size = os.path.getsize(pdf_path)
    print(f"[1] File exists: {pdf_path}")
    print(f"[2] File size: {file_size} bytes ({file_size/1024:.1f} KB)")
    
    # 2. Read file
    print(f"[3] Reading file...")
    t0 = time.time()
    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()
    t1 = time.time()
    print(f"[4] Read complete: {len(pdf_bytes)} bytes in {t1-t0:.2f}s")
    
    # 3. Check PDF header
    header = pdf_bytes[:20]
    print(f"[5] PDF header: {header[:8]}")
    if not pdf_bytes.startswith(b'%PDF'):
        print(f"[FAIL] NOT a valid PDF (missing %PDF header)")
        sys.exit(1)
    print(f"[OK] Valid PDF header")
    
    # 4. Base64 encode (simulating what test does)
    print(f"[6] Base64 encoding...")
    t0 = time.time()
    pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    t1 = time.time()
    print(f"[7] Base64 size: {len(pdf_b64)} chars ({len(pdf_b64)*3/4/1024:.1f} KB decoded) in {t1-t0:.2f}s")
    
    # 5. Import PyMuPDF
    print(f"[8] Importing PyMuPDF...")
    t0 = time.time()
    try:
        import pymupdf
        print(f"[OK] pymupdf imported (version: {pymupdf.__version__})")
    except ImportError:
        try:
            import fitz as pymupdf
            print(f"[OK] fitz imported (legacy)")
        except ImportError:
            print(f"[FAIL] PyMuPDF not installed")
            sys.exit(1)
    t1 = time.time()
    print(f"[9] Import time: {t1-t0:.2f}s")
    
    # 6. Open PDF from bytes
    print(f"[10] Opening PDF from bytes...")
    t0 = time.time()
    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        t1 = time.time()
        print(f"[OK] PDF opened in {t1-t0:.2f}s")
    except Exception as e:
        print(f"[FAIL] Failed to open PDF: {e}")
        sys.exit(1)
    
    # 7. Page count
    page_count = len(doc)
    print(f"[11] Page count: {page_count}")
    
    # 8. Extract text from each page
    print(f"[12] Extracting text...")
    t0 = time.time()
    total_chars = 0
    pages_with_text = 0
    for i in range(min(page_count, 10)):  # Check first 10 pages
        page = doc[i]
        text = page.get_text()
        chars = len(text.strip()) if text else 0
        meaningful = len(__import__('re').sub(r'\s+', '', text)) if text else 0
        total_chars += chars
        if meaningful > 30:
            pages_with_text += 1
        print(f"    Page {i+1}: {chars} chars ({meaningful} meaningful)")
    
    t1 = time.time()
    print(f"[13] Text extraction time: {t1-t0:.2f}s")
    print(f"[14] Total chars (first 10 pages): {total_chars}")
    print(f"[15] Pages with text (>30 meaningful chars): {pages_with_text}/{min(page_count, 10)}")
    
    # 9. Classify
    if pages_with_text > min(page_count, 10) / 2:
        print(f"[16] Classification: TEXT-BASED PDF")
    else:
        print(f"[16] Classification: SCANNED/IMAGE PDF")
    
    # 10. Close
    doc.close()
    print(f"[17] PDF closed")
    print(f"{'='*60}")
    print(f"EXTRACTION DIAGNOSTIC COMPLETE")
    print(f"{'='*60}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_pdf_extraction.py <path_to_pdf>")
        sys.exit(1)
    test_pdf_extraction(sys.argv[1])
