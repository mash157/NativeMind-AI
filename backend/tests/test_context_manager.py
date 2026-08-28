"""Context manager test suite.

Run from the backend directory:
    cd backend
    python tests/test_context_manager.py

Tests:
1.  Short conversation - no trimming needed
2.  Medium conversation - minimal trimming
3.  Very long conversation - aggressive trimming
4.  Current message always preserved
5.  System prompt always preserved
6.  Recent messages prioritized
7.  Large document text does not exceed model context
8.  Current PDF/image input preserved
9.  Vision model context limits applied correctly
10. Token estimation is reasonable
11. Model context limits are correct
12. Document trimming with question (relevance-based)
13. Document trimming without question (beginning+end)
14. Empty conversation handled
15. Single message conversation handled
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Suppress logger output during tests to avoid Windows encoding issues
import logging
logging.disable(logging.CRITICAL)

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


from app.services.context_manager import (
    estimate_tokens,
    estimate_message_tokens,
    build_safe_messages,
    trim_document_text,
    get_model_context_limit,
    SYSTEM_PROMPT,
)


def test_01_short_conversation():
    """Short conversation - no trimming needed."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi! How can I help?"},
        {"role": "user", "content": "What is Python?"},
    ]
    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)
    assert len(result) == 4, f"Expected 4 messages, got {len(result)}"
    assert result[0]["role"] == "system"
    assert result[-1]["content"] == "What is Python?"
    print(f"  Messages: {len(result)} (all preserved)")
    return True


def test_02_medium_conversation():
    """Medium conversation - should fit within budget."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for i in range(20):
        messages.append({"role": "user", "content": f"User message {i} " + "word " * 20})
        messages.append({"role": "assistant", "content": f"Assistant response {i} " + "word " * 20})
    # Add current user message (simulates user just sent a message)
    messages.append({"role": "user", "content": "Current question " + "word " * 20})

    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)
    assert result[0]["role"] == "system"
    assert result[-1]["role"] == "user"
    assert len(result) > 5, f"Expected more than 5 messages, got {len(result)}"
    print(f"  Messages: {len(messages)} -> {len(result)}")
    return True


def test_03_very_long_conversation():
    """Very long conversation - aggressive trimming."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for i in range(200):
        messages.append({"role": "user", "content": f"Message {i}: " + "hello " * 100})
        messages.append({"role": "assistant", "content": f"Response {i}: " + "world " * 100})
    # Add current user message
    messages.append({"role": "user", "content": "Message 199-current: " + "hello " * 100})

    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)

    assert result[0]["role"] == "system"
    assert result[-1]["role"] == "user"
    assert "Message 199-current" in result[-1]["content"]
    assert len(result) < len(messages), f"Expected trimming, got {len(result)} messages"
    assert len(result) >= 3, f"Expected at least 3 messages, got {len(result)}"
    print(f"  Messages: {len(messages)} -> {len(result)} (trimmed {len(messages) - len(result)})")
    return True


def test_04_current_message_preserved():
    """Current message is ALWAYS preserved."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for i in range(200):
        messages.append({"role": "user", "content": f"Message {i}: " + "hello " * 100})
        messages.append({"role": "assistant", "content": f"Response {i}: " + "world " * 100})
    # Current user message
    messages.append({"role": "user", "content": "Current: What is AI?"})

    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)

    last_msg = result[-1]
    assert last_msg["role"] == "user"
    assert "Current: What is AI?" in last_msg["content"], "Current message must be preserved"
    print(f"  Current message preserved: '{last_msg['content'][:50]}...'")
    return True


def test_05_system_prompt_preserved():
    """System prompt is ALWAYS preserved."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for i in range(200):
        messages.append({"role": "user", "content": f"Message {i}: " + "hello " * 100})
        messages.append({"role": "assistant", "content": f"Response {i}: " + "world " * 100})
    messages.append({"role": "user", "content": "Hello"})

    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)

    assert result[0]["role"] == "system"
    assert "NativeMind" in result[0]["content"]
    print(f"  System prompt preserved: '{result[0]['content'][:60]}...'")
    return True


def test_06_recent_messages_prioritized():
    """Most recent messages are kept, older ones dropped."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for i in range(200):
        messages.append({"role": "user", "content": f"Message {i}: " + "hello " * 100})
        messages.append({"role": "assistant", "content": f"Response {i}: " + "world " * 100})
    # Current user message
    messages.append({"role": "user", "content": "Message 199-current: What about AI?"})

    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)

    last_content = result[-1].get("content", "")
    has_last = "Message 199-current" in last_content
    print(f"  Result has {len(result)} messages (from {len(messages)})")
    print(f"  Last message contains 'Message 199-current': {has_last}")

    recent_found = 0
    for i in range(180, 200):
        for msg in result:
            if f"Message {i}" in msg.get("content", "") or f"Response {i}" in msg.get("content", ""):
                recent_found += 1
                break
    print(f"  Recent messages (180-199) found: {recent_found}/20")
    assert has_last, "Last message must be preserved"
    assert recent_found >= 10, f"Expected at least 10 recent messages, found {recent_found}"
    return True


def test_07_large_document_text():
    """Large document text is trimmed to fit context."""
    large_text = "This is a sentence about topic. " * 5000  # ~165,000 chars

    trimmed = trim_document_text(
        large_text,
        model="qwen3-vl:4b",
        question="",
        ollama_num_ctx=16384,
    )

    limits = get_model_context_limit("qwen3-vl:4b")
    max_chars = limits["context_tokens"] * 3  # CHARS_PER_TOKEN = 3
    assert len(trimmed) <= max_chars, f"Document too large: {len(trimmed)} > {max_chars}"
    assert len(trimmed) > 0, "Should not be empty"
    print(f"  Document: {len(large_text)} -> {len(trimmed)} chars (limit: {max_chars})")
    return True


def test_08_current_input_preserved():
    """Images and current user content are always in the result."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Look at this image"},
        {"role": "assistant", "content": "I see it"},
        {"role": "user", "content": "Analyze this image", "images": ["base64data123"]},
    ]
    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)

    last_msg = result[-1]
    assert last_msg.get("images"), "Images on current message must be preserved"
    assert "Analyze this image" in last_msg["content"]
    print(f"  Images preserved: {len(last_msg.get('images', []))} image(s)")
    return True


def test_09_vision_model_limits():
    """Vision model gets its own (smaller) context limits."""
    qwen3_limits = get_model_context_limit("qwen3:8b")
    vl_limits = get_model_context_limit("qwen3-vl:4b")

    assert qwen3_limits["context_tokens"] > vl_limits["context_tokens"], \
        f"qwen3:8b ({qwen3_limits['context_tokens']}) should have more context than qwen3-vl:4b ({vl_limits['context_tokens']})"
    print(f"  qwen3:8b context: {qwen3_limits['context_tokens']} tokens")
    print(f"  qwen3-vl:4b context: {vl_limits['context_tokens']} tokens")
    return True


def test_10_token_estimation():
    """Token estimation is reasonable."""
    assert estimate_tokens("") == 0
    assert estimate_tokens("hello") == 2
    assert estimate_tokens("hello world") == 4

    msg_text = {"role": "user", "content": "hello", "images": ["a"] * 10}
    msg_no_img = {"role": "user", "content": "hello"}
    assert estimate_message_tokens(msg_text) > estimate_message_tokens(msg_no_img)
    print(f"  Empty: 0, 'hello': {estimate_tokens('hello')}, with 10 images: {estimate_message_tokens(msg_text)}")
    return True


def test_11_model_limits():
    """Model context limits are configured correctly."""
    qwen3 = get_model_context_limit("qwen3:8b")
    vl = get_model_context_limit("qwen3-vl:4b")
    unknown = get_model_context_limit("unknown-model:1b", ollama_num_ctx=2048)

    assert qwen3["context_tokens"] == 8192
    assert vl["context_tokens"] == 4096
    assert unknown["context_tokens"] == 2048
    print(f"  qwen3:8b={qwen3['context_tokens']}, qwen3-vl:4b={vl['context_tokens']}, unknown={unknown['context_tokens']}")
    return True


def test_12_doc_trimming_with_question():
    """Document trimming with a question uses relevance-based selection."""
    pages = []
    for i in range(50):
        pages.append(f"--- Page {i + 1} ---\n{'Topic about machine learning ' * 20}\n{'Specific details about budgeting ' * 10}")
    full_text = "\n\n".join(pages)

    question = "What does the document say about budgeting?"
    trimmed = trim_document_text(
        full_text,
        model="qwen3:8b",
        question=question,
        ollama_num_ctx=16384,
    )

    assert "budgeting" in trimmed.lower(), "Should contain budgeting content"
    assert len(trimmed) < len(full_text), "Should be trimmed"
    print(f"  Full: {len(full_text)} -> Trimmed: {len(trimmed)} chars")
    print(f"  Contains 'budgeting': {'budgeting' in trimmed.lower()}")
    return True


def test_13_doc_trimming_without_question():
    """Document trimming without a question uses beginning+end strategy."""
    large_text = "Page content " * 10000  # ~130,000 chars

    trimmed = trim_document_text(
        large_text,
        model="qwen3:8b",
        question="",
        ollama_num_ctx=16384,
    )

    assert len(trimmed) < len(large_text), "Should be trimmed"
    assert len(trimmed) > 0, "Should not be empty"
    assert trimmed.startswith("Page content"), "Should contain beginning"
    assert "omitted" in trimmed or "truncated" in trimmed, "Should indicate truncation"
    print(f"  Full: {len(large_text)} -> Trimmed: {len(trimmed)} chars")
    return True


def test_14_empty_conversation():
    """Empty conversation handled gracefully."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ]
    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)
    assert len(result) >= 1
    assert result[0]["role"] == "system"
    print(f"  Empty conversation: {len(result)} message(s)")
    return True


def test_15_single_message():
    """Single message conversation handled."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Hello, world!"},
    ]
    result = build_safe_messages(messages, model="qwen3:8b", ollama_num_ctx=16384)
    assert len(result) == 2
    assert result[-1]["content"] == "Hello, world!"
    print(f"  Single message: {len(result)} message(s)")
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("NativeMind Context Manager Test Suite")
    print("=" * 60)

    test("Short conversation", test_01_short_conversation)
    test("Medium conversation", test_02_medium_conversation)
    test("Very long conversation", test_03_very_long_conversation)
    test("Current message preserved", test_04_current_message_preserved)
    test("System prompt preserved", test_05_system_prompt_preserved)
    test("Recent messages prioritized", test_06_recent_messages_prioritized)
    test("Large document trimmed", test_07_large_document_text)
    test("Current input preserved", test_08_current_input_preserved)
    test("Vision model limits", test_09_vision_model_limits)
    test("Token estimation", test_10_token_estimation)
    test("Model limits", test_11_model_limits)
    test("Doc trimming with question", test_12_doc_trimming_with_question)
    test("Doc trimming without question", test_13_doc_trimming_without_question)
    test("Empty conversation", test_14_empty_conversation)
    test("Single message", test_15_single_message)

    total = results["passed"] + results["failed"]
    print(f"\n{'=' * 60}")
    print(f"RESULTS: {results['passed']}/{total} passed, {results['failed']} failed")
    print(f"{'=' * 60}")

    if results["failed"] > 0:
        print("\nFailed tests:")
        for d in results["details"]:
            if d["status"] == "failed":
                print(f"  [FAIL] {d['name']}: {d.get('error', 'unknown')}")

    sys.exit(1 if results["failed"] > 0 else 0)
