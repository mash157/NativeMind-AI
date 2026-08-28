"""Context manager for AI model requests.

Intelligently trims conversation history and document content to fit within
model context windows. Prevents context overflow errors from Ollama.

Strategy:
- Estimate tokens using ~1 token per 3-4 characters (conservative)
- Apply model-specific context limits
- Reserve budget for: system prompt + current message + output
- Use sliding window to keep recent messages
- Preserve current user message and system prompt always
- Trim PDF/document text using existing relevance selection
- Never delete data from the database — only affects what's sent to the model
"""

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# ── Token estimation ─────────────────────────────────────────────────
# Conservative: ~1 token per 3 characters for English text.
# This overestimates slightly, which is safer than underestimating.
CHARS_PER_TOKEN = 3


def estimate_tokens(text: str) -> int:
    """Estimate the number of tokens in a text string.

    Uses a conservative ~1 token per 3 characters estimate.
    This intentionally overestimates to prevent context overflow.
    """
    if not text:
        return 0
    return len(text) // CHARS_PER_TOKEN + 1


def estimate_message_tokens(message: dict) -> int:
    """Estimate tokens for a single Ollama message dict.

    Accounts for content text and any images (each image ~800 tokens).
    """
    content = message.get("content", "")
    tokens = estimate_tokens(content)

    # Each image adds ~800 tokens in vision models
    images = message.get("images", [])
    tokens += len(images) * 800

    return tokens


# ── Model context limits ─────────────────────────────────────────────
# These are the actual usable context windows for each model.
# Ollama's num_ctx may be configured higher, but the model's real
# effective context is smaller. We use conservative defaults.

DEFAULT_MODEL_LIMITS = {
    "qwen3:8b": {
        "context_tokens": 8192,       # Effective context for qwen3:8b
        "output_reserve": 1024,       # Reserve for model output
        "description": "General text AI — reasoning, coding, writing",
    },
    "qwen3-vl:4b": {
        "context_tokens": 4096,       # Effective context for qwen3-vl:4b
        "output_reserve": 512,        # Smaller reserve for vision model
        "description": "Vision AI — images, OCR, visual documents",
    },
}

# Allow override via env vars (set in .env)
# e.g. QWEN3_CONTEXT_LIMIT=12000, QWEN3_VL_CONTEXT_LIMIT=8000


def get_model_context_limit(model_name: str, ollama_num_ctx: int = 16384) -> dict:
    """Get the context configuration for a specific model.

    Returns a dict with:
        - context_tokens: max tokens available for input
        - output_reserve: tokens reserved for model output
        - description: human-readable description

    Env var overrides take precedence over defaults.
    """
    import os

    # Normalize model name for lookup (strip :latest suffix etc.)
    base_name = model_name.split(":")[0] if ":" not in model_name else model_name

    if model_name in DEFAULT_MODEL_LIMITS:
        limits = DEFAULT_MODEL_LIMITS[model_name].copy()
    elif base_name in DEFAULT_MODEL_LIMITS:
        limits = DEFAULT_MODEL_LIMITS[base_name].copy()
    else:
        # Unknown model: use Ollama's configured num_ctx as a fallback
        logger.warning("[Context] Unknown model '%s', using ollama_num_ctx=%d as limit",
                       model_name, ollama_num_ctx)
        limits = {
            "context_tokens": ollama_num_ctx,
            "output_reserve": 1024,
            "description": f"Unknown model {model_name}",
        }

    # Check for env var overrides
    env_key = model_name.replace(":", "_").replace("-", "_").upper() + "_CONTEXT_LIMIT"
    env_val = os.getenv(env_key)
    if env_val:
        try:
            limits["context_tokens"] = int(env_val)
            logger.info("[Context] Env override: %s = %d", env_key, limits["context_tokens"])
        except ValueError:
            logger.warning("[Context] Invalid env var %s=%s, using default", env_key, env_val)

    return limits


# ── System prompt ────────────────────────────────────────────────────

SYSTEM_PROMPT = (
    "You are NativeMind, a helpful AI assistant. "
    "Analyze all provided content carefully and give thorough, accurate answers."
)


# ── Context building ─────────────────────────────────────────────────

def build_safe_messages(
    messages: list[dict],
    model: str,
    ollama_num_ctx: int = 16384,
    pdf_text_budget_chars: int | None = None,
) -> list[dict]:
    """Build a safe list of messages that fits within the model's context window.

    This is the main entry point for context management. It takes the full
    message list (including system prompt) and trims it to fit.

    Args:
        messages: Full list of message dicts [{role, content, ...}]
        model: Model name (e.g. "qwen3:8b")
        ollama_num_ctx: Ollama's configured num_ctx (used as upper bound)
        pdf_text_budget_chars: If set, override the PDF text character budget

    Returns:
        Trimmed list of messages safe to send to Ollama.
    """
    limits = get_model_context_limit(model, ollama_num_ctx)
    total_budget = limits["context_tokens"]
    output_reserve = limits["output_reserve"]

    # Available tokens for input = total - output reserve
    input_budget = total_budget - output_reserve

    logger.info(
        "[Context] Building safe messages: model=%s budget=%d tokens "
        "(total=%d, output_reserve=%d)",
        model, input_budget, total_budget, output_reserve,
    )

    # Step 1: Separate system prompt from conversation messages
    system_msg = None
    conversation_msgs = []

    for msg in messages:
        if msg.get("role") == "system":
            system_msg = msg
        else:
            conversation_msgs.append(msg)

    # If no system message, create a minimal one
    if system_msg is None:
        system_msg = {"role": "system", "content": SYSTEM_PROMPT}

    system_tokens = estimate_message_tokens(system_msg)
    logger.info("[Context] System prompt: ~%d tokens", system_tokens)

    # Step 2: Reserve budget
    remaining_budget = input_budget - system_tokens

    if remaining_budget <= 0:
        logger.warning(
            "[Context] System prompt alone (%d tokens) exceeds budget (%d). "
            "Sending truncated system prompt.",
            system_tokens, input_budget,
        )
        # Truncate system prompt to fit
        max_system_chars = input_budget * CHARS_PER_TOKEN
        system_msg = {
            "role": "system",
            "content": system_msg["content"][:max_system_chars] + " [truncated]",
        }
        remaining_budget = 0

    # Step 3: Always preserve the last user message (current message)
    current_msg = None
    if conversation_msgs and conversation_msgs[-1].get("role") == "user":
        current_msg = conversation_msgs[-1]
        current_tokens = estimate_message_tokens(current_msg)
        remaining_budget -= current_tokens
        logger.info("[Context] Current message preserved: ~%d tokens", current_tokens)
    else:
        current_tokens = 0

    # Step 4: Use sliding window for remaining messages
    # Start from most recent (before current) and work backwards
    prior_msgs = conversation_msgs[:-1] if current_msg else []
    selected_prior = []
    used_tokens = 0

    # Iterate from most recent to oldest
    for msg in reversed(prior_msgs):
        msg_tokens = estimate_message_tokens(msg)
        if used_tokens + msg_tokens <= remaining_budget:
            selected_prior.insert(0, msg)
            used_tokens += msg_tokens
        else:
            # Can't fit this message — stop adding older ones
            break

    # Step 5: Build final message list
    result = [system_msg] + selected_prior
    if current_msg:
        result.append(current_msg)

    total_input_tokens = system_tokens + used_tokens + current_tokens
    dropped = len(prior_msgs) - len(selected_prior)

    logger.info(
        "[Context] Result: %d messages, ~%d tokens (%.1f%% of %d budget). "
        "Dropped %d older messages.",
        len(result), total_input_tokens,
        (total_input_tokens / input_budget * 100) if input_budget > 0 else 0,
        input_budget, dropped,
    )

    if dropped > 0:
        logger.info(
            "[Context] %d older message(s) trimmed from context. "
            "Full history preserved in database.",
            dropped,
        )

    return result


def trim_document_text(
    text: str,
    model: str,
    question: str = "",
    ollama_num_ctx: int = 16384,
    history_tokens: int = 0,
) -> str:
    """Trim document/PDF text to fit within the remaining context budget.

    After accounting for system prompt, conversation history, and current message,
    this function determines how much document text can be included.

    Args:
        text: Raw document text (may be very large)
        model: Model name for context limit lookup
        question: User's question (for relevance-based selection)
        ollama_num_ctx: Ollama's configured num_ctx
        history_tokens: Tokens already used by conversation history

    Returns:
        Trimmed document text safe for the model's context.
    """
    if not text:
        return ""

    limits = get_model_context_limit(model, ollama_num_ctx)
    total_budget = limits["context_tokens"]
    output_reserve = limits["output_reserve"]

    # Available for document text = total - output - system - history - current message
    # System prompt ~50 tokens, current message ~100 tokens, plus history
    overhead_tokens = 50 + 100 + history_tokens  # system + current msg estimate
    doc_budget_tokens = total_budget - output_reserve - overhead_tokens

    # Convert to characters
    doc_budget_chars = doc_budget_tokens * CHARS_PER_TOKEN

    # Safety floor: always allow at least some document context
    doc_budget_chars = max(doc_budget_chars, 500)

    logger.info(
        "[Context] Document budget: ~%d tokens (%d chars) for model=%s "
        "(history=%d tokens)",
        doc_budget_tokens, doc_budget_chars, model, history_tokens,
    )

    if len(text) <= doc_budget_chars:
        return text

    # Need to trim — use relevance-based selection if we have a question
    if question:
        from .document_service import select_relevant_text
        return select_relevant_text(text, question, max_chars=doc_budget_chars)

    # No question — use beginning + end strategy
    half = doc_budget_chars // 2
    return (
        text[:half]
        + "\n\n[... middle section omitted to fit context limits ...]\n\n"
        + text[-half:]
        + "\n\n[Document truncated to fit context limits]"
    )
