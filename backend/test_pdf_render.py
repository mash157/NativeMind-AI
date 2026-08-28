"""Test PDF page rendering + Ollama timing for results.pdf."""
import sys
import time
import base64

def test_render(pdf_path: str):
    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()
    
    print(f"PDF: {len(pdf_bytes)} bytes")
    
    import pymupdf
    
    # Test rendering
    print(f"\n[RENDER TEST]")
    t0 = time.time()
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    page_count = len(doc)
    print(f"  Pages: {page_count}")
    
    images_b64 = []
    for i in range(page_count):
        t_page = time.time()
        page = doc[i]
        zoom = 150 / 72.0
        mat = pymupdf.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        png_bytes = pix.tobytes("png")
        b64 = base64.b64encode(png_bytes).decode("utf-8")
        images_b64.append(b64)
        t_page_end = time.time()
        print(f"  Page {i+1}: {pix.width}x{pix.height}, PNG={len(png_bytes)} bytes, b64={len(b64)} chars, time={t_page_end-t_page:.2f}s")
    
    doc.close()
    t1 = time.time()
    total_b64_chars = sum(len(b) for b in images_b64)
    print(f"  Total render time: {t1-t0:.2f}s")
    print(f"  Total images: {len(images_b64)}")
    print(f"  Total base64 chars: {total_b64_chars} ({total_b64_chars*3/4/1024:.0f} KB)")
    
    # Test Ollama direct with one image
    print(f"\n[OLLAMA TEST - single image]")
    import httpx
    import json
    
    test_msg = {
        "role": "user",
        "content": "What do you see? Reply in one sentence.",
        "images": [images_b64[0]]
    }
    payload = {
        "model": "qwen3-vl:4b",
        "messages": [
            {"role": "system", "content": "You are a helpful assistant."},
            test_msg
        ],
        "stream": True,
        "options": {"num_ctx": 4096},
    }
    
    t0 = time.time()
    first_token_time = None
    full_response = ""
    
    try:
        with httpx.Client(timeout=120.0) as client:
            with client.stream("POST", "http://localhost:11434/api/chat", json=payload) as resp:
                print(f"  Status: {resp.status_code}")
                if resp.status_code != 200:
                    print(f"  Error: {resp.read()[:500]}")
                    return
                for line in resp.iter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except:
                        continue
                    msg = chunk.get("message", {})
                    content = msg.get("content", "")
                    done = chunk.get("done", False)
                    if done:
                        break
                    if content:
                        if first_token_time is None:
                            first_token_time = time.time() - t0
                        full_response += content
        t1 = time.time()
        print(f"  Time to first token: {first_token_time:.2f}s")
        print(f"  Total time: {t1-t0:.2f}s")
        print(f"  Response length: {len(full_response)} chars")
        print(f"  Response preview: {full_response[:200]}")
    except Exception as e:
        print(f"  Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_pdf_render.py <path_to_pdf>")
        sys.exit(1)
    test_render(sys.argv[1])
