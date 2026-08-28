"""Quick script to check Ollama status and model availability."""
import urllib.request
import json
import sys
import os

# Force UTF-8 output on Windows
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OLLAMA_URL = "http://localhost:11434"

def check_ollama():
    print("=" * 60)
    print("OLLAMA DIAGNOSTIC CHECK")
    print("=" * 60)

    # 1. Check if Ollama is reachable
    print("\n[1] Checking if Ollama is reachable at", OLLAMA_URL)
    data = None
    try:
        req = urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=5)
        data = json.loads(req.read().decode())
        print("    [OK] Ollama is running!")
    except ConnectionRefusedError:
        print("    [FAIL] Ollama is NOT running (connection refused)")
        print("    -> Start Ollama: ollama serve (or open Ollama app)")
        return
    except Exception as e:
        print(f"    [FAIL] Cannot reach Ollama: {e}")
        print("    -> Make sure Ollama is running on port 11434")
        return

    # 2. List installed models
    print("\n[2] Installed models:")
    models = data.get("models", [])
    if not models:
        print("    [WARN] No models installed!")
        print("    -> Install with: ollama pull qwen3-vl:4b")
        return

    for m in models:
        name = m.get("name", "unknown")
        size = m.get("size", 0)
        size_gb = size / (1024**3) if size else 0
        print(f"    * {name} ({size_gb:.1f} GB)")

    # 3. Check for qwen3-vl:4b specifically
    print("\n[3] Checking for qwen3-vl:4b:")
    model_names = [m.get("name", "") for m in models]
    vl_found = any("qwen3-vl" in n for n in model_names)
    qwen3_found = any("qwen3" in n and "vl" not in n for n in model_names)

    if vl_found:
        print("    [OK] qwen3-vl model is installed")
    else:
        print("    [FAIL] qwen3-vl model NOT found")
        print("    -> Install with: ollama pull qwen3-vl:4b")

    if qwen3_found:
        print("    [OK] qwen3 (text) model is installed")
    else:
        print("    [FAIL] qwen3 (text) model NOT found")
        print("    -> Install with: ollama pull qwen3:8b")

    # 4. Test a simple text chat with qwen3-vl:4b (no image)
    print("\n[4] Testing text-only chat with qwen3-vl:4b:")
    if not vl_found:
        print("    [SKIP] Model not installed")
    else:
        try:
            payload = json.dumps({
                "model": "qwen3-vl:4b",
                "messages": [{"role": "user", "content": "Say hello in one word."}],
                "stream": False,
            }).encode()
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/chat",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            resp = urllib.request.urlopen(req, timeout=30)
            result = json.loads(resp.read().decode())
            content = result.get("message", {}).get("content", "")
            print(f"    [OK] Model responded: {content[:100]}")
        except Exception as e:
            print(f"    [FAIL] Text chat failed: {e}")

    # 5. Test with a tiny image (1x1 red pixel PNG)
    print("\n[5] Testing image input with qwen3-vl:4b (1x1 pixel):")
    if not vl_found:
        print("    [SKIP] Model not installed")
    else:
        try:
            import base64
            # Minimal valid 1x1 red PNG
            tiny_png = base64.b64encode(
                b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
                b'\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00'
                b'\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00'
                b'\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82'
            ).decode()
            payload = json.dumps({
                "model": "qwen3-vl:4b",
                "messages": [{
                    "role": "user",
                    "content": "What color is this image?",
                    "images": [tiny_png]
                }],
                "stream": False,
            }).encode()
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/chat",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            resp = urllib.request.urlopen(req, timeout=120)
            result = json.loads(resp.read().decode())
            content = result.get("message", {}).get("content", "")
            print(f"    [OK] Model responded with image: {content[:200]}")
            if "can't process" in content.lower() or "can't see" in content.lower():
                print("    [WARN] Model says it cannot process images!")
                print("    -> The model may not support vision properly")
                print("    -> Try: ollama pull qwen3-vl:4b (re-pull)")
            else:
                print("    [OK] Model appears to process images correctly!")
        except Exception as e:
            print(f"    [FAIL] Image chat failed: {e}")

    # 6. Test STREAMING image chat with qwen3-vl:4b
    print("\n[6] Testing STREAMING image chat with qwen3-vl:4b:")
    if not vl_found:
        print("    [SKIP] Model not installed")
    else:
        try:
            import base64
            import io
            tiny_png = base64.b64encode(
                b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
                b'\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00'
                b'\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00'
                b'\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82'
            ).decode()
            payload = json.dumps({
                "model": "qwen3-vl:4b",
                "messages": [{
                    "role": "user",
                    "content": "Describe this image in one sentence.",
                    "images": [tiny_png]
                }],
                "stream": True,
            }).encode()
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/chat",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            resp = urllib.request.urlopen(req, timeout=120)
            full_response = ""
            chunk_count = 0
            for raw_line in resp:
                line = raw_line.decode().strip()
                if not line:
                    continue
                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    continue
                content = chunk.get("message", {}).get("content", "")
                done = chunk.get("done", False)
                if done:
                    print(f"    [OK] Streaming complete. Total chunks: {chunk_count}")
                    break
                if content:
                    full_response += content
                    chunk_count += 1
                    # Print first few chunks to show streaming is working
                    if chunk_count <= 5:
                        print(f"    chunk {chunk_count}: \"{content}\"")
            print(f"    Full response: {full_response[:200]}")
            if not full_response:
                print("    [FAIL] No content received in stream!")
            elif "can't process" in full_response.lower() or "can't see" in full_response.lower():
                print("    [WARN] Model says it cannot process images!")
                print("    -> Try: ollama pull qwen3-vl:4b")
            else:
                print("    [OK] Streaming with image works!")
        except Exception as e:
            print(f"    [FAIL] Streaming image chat failed: {e}")

    # 7. Summary
    print("\n[7] Summary:")
    print("    Check the backend terminal for these log lines when sending an image:")
    print("    Received attachment(s): 1 | has_images=True | ... | selected_model=qwen3-vl:4b")
    print("    Attached 1 image(s) to last user message for Ollama")
    print("    If you DON'T see these logs, the image data isn't reaching the backend.")
    print("=" * 60)


if __name__ == "__main__":
    check_ollama()
