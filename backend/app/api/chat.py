"""Chat API endpoint with full attachment processing.

Processes:
- Images: base64 → vision model
- PDFs: text extraction → text model with intelligent truncation
- Scanned PDFs: page rendering → vision model

Supports both Ollama (desktop) and cloud AI providers via AI_PROVIDER setting.
"""

import asyncio
import json
import logging
import os
import time

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response

from ..config import settings
from ..database import get_db
from ..schemas.chat import ChatRequest
from ..services.chat_service import ChatService
from ..services.context_manager import (
    build_safe_messages, trim_document_text,
    estimate_tokens, get_model_context_limit,
)
from ..services.document_service import (
    process_pdf, prepare_pdf_text_context,
    MAX_CONTEXT_CHARS, MAX_CONTEXT_CHARS_VL,
)
from ..auth.dependencies import get_current_user
from ..models.user import User
from ..models.conversation import Conversation, Message, Attachment

logger = logging.getLogger(__name__)

# Storage directory for dev file storage
STORAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "backend", "storage")
os.makedirs(STORAGE_DIR, exist_ok=True)

router = APIRouter(prefix="/api", tags=["chat"])
chat_service = ChatService()


def _generate_title(first_message: str, max_length: int = 50) -> str:
    """Generate a short deterministic title from the first user message."""
    text = first_message.strip()
    for prefix in ["can you ", "please ", "help me ", "i want to ", "i need to ",
                    "explain ", "what is ", "how do ", "how to ", "tell me ",
                    "describe ", "write ", "create ", "build ", "fix "]:
        if text.lower().startswith(prefix):
            text = text[len(prefix):]
            break
    words = text.split()
    title_words = words[:8]
    if not title_words:
        return "New Chat"
    title = " ".join(title_words)
    title = title[0].upper() + title[1:]
    if len(title) > max_length:
        title = title[:max_length - 1] + "…"
    return title


def _verify_ownership(conversation, user):
    """Raise 403 if the conversation doesn't belong to the user."""
    if conversation.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this conversation.",
        )


def resolve_model(
    requested_model: str,
    attachments: list,
    pdf_result: dict | None = None,
) -> str:
    """Determine which AI model to use.

    Auto routing rules (same for both Ollama and cloud):
      - Has image attachment → vision model
      - Has text-based PDF → text model (use extracted text)
      - Has scanned PDF (rendered images) → vision model
      - No attachment → text model
    Manual selection is always respected.
    """
    if requested_model and requested_model != "auto":
        return requested_model

    has_image = any(
        att.content_type.startswith("image/") and att.image_base64
        for att in attachments
    )
    has_pdf = any(att.content_type == "application/pdf" for att in attachments)

    # Use provider-appropriate default model names
    if settings.AI_PROVIDER == "cloud":
        default_model = settings.CLOUD_AI_MODEL
        vision_model = settings.CLOUD_AI_VISION_MODEL
    else:
        default_model = settings.DEFAULT_MODEL
        vision_model = settings.VISION_MODEL

    if has_image:
        logger.info("[Router] Auto: image detected -> %s", vision_model)
        return vision_model

    if has_pdf and pdf_result:
        if pdf_result.get("is_scanned") or pdf_result.get("rendered_images"):
            logger.info("[Router] Auto: scanned/visual PDF -> %s", vision_model)
            return vision_model
        elif pdf_result.get("text"):
            logger.info("[Router] Auto: text PDF -> %s", default_model)
            return default_model
        else:
            logger.info("[Router] Auto: PDF processing failed -> %s", default_model)
            return default_model

    if has_pdf:
        logger.info("[Router] Auto: PDF (unprocessed) -> %s", default_model)
        return default_model

    logger.info("[Router] Auto: no attachments -> %s", default_model)
    return default_model


@router.post("/chat")
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Stream a chat response from the configured AI provider via Server-Sent Events.

    Handles image attachments, PDF text extraction, and scanned PDF rendering.
    Also persists conversations and messages to the database.
    """
    logger.info("[PDF DEBUG 1] Request received")
    t_start = time.time()

    if not request.messages:
        return Response(
            content=json.dumps({"error": "messages is required"}),
            status_code=400,
            media_type="application/json",
        )

    # ── Determine or create conversation ───────────────────────────
    conversation = None
    conversation_id = request.conversation_id
    is_new_conversation = False

    if conversation_id:
        # Verify existing conversation belongs to user
        result = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conversation = result.scalar_one_or_none()
        if conversation is None:
            return Response(
                content=json.dumps({"error": "Conversation not found"}),
                status_code=404,
                media_type="application/json",
            )
        _verify_ownership(conversation, current_user)
    else:
        # Create new conversation on first message
        user_msg_content = request.messages[-1].content if request.messages else ""
        title = _generate_title(user_msg_content)
        conversation = Conversation(
            user_id=current_user.id,
            title=title,
        )
        db.add(conversation)
        await db.flush()  # Get the ID without committing
        is_new_conversation = True
        logger.info("[DB] New conversation created: %s (title: %s)", conversation.id, title)

    # ── Step 1: Process PDF attachments ────────────────────────────
    pdf_result = None
    pdf_attachments = [
        att for att in request.attachments if att.content_type == "application/pdf"
    ]

    for att in pdf_attachments:
        if att.document_text:
            logger.info("[PDF DEBUG 2] received: %s (text pre-extracted)", att.filename)
            pdf_result = {
                "text": att.document_text,
                "is_scanned": False,
                "rendered_images": [],
                "error": None,
            }
        elif att.pdf_base64:
            logger.info("[PDF DEBUG 3] received: %s (processing PDF)", att.filename)
            logger.info("[PDF DEBUG 4] pdf_base64 length: %d chars (%.1f KB decoded)",
                        len(att.pdf_base64), len(att.pdf_base64) * 3 / 4 / 1024)
            t_pdf = time.time()
            pdf_result = await asyncio.to_thread(process_pdf, att.pdf_base64, att.filename)
            t_pdf_done = time.time()
            logger.info("[PDF DEBUG 5] process_pdf completed in %.2fs", t_pdf_done - t_pdf)

            if pdf_result.get("error"):
                logger.error("[PDF DEBUG 5a] PDF error: %s", pdf_result["error"])
            else:
                text_len = len(pdf_result.get("text", "") or "")
                num_rendered = len(pdf_result.get("rendered_images", []))
                is_scanned = pdf_result.get("is_scanned", False)
                logger.info("[PDF DEBUG 6] result: is_scanned=%s text_chars=%d rendered_pages=%d",
                            is_scanned, text_len, num_rendered)
                if num_rendered > 0:
                    img_sizes = [len(img) for img in pdf_result["rendered_images"]]
                    total_img_chars = sum(img_sizes)
                    logger.info("[PDF DEBUG 7] rendered image sizes: %s total=%d chars (%.1f MB)",
                                img_sizes, total_img_chars, total_img_chars * 3 / 4 / 1024 / 1024)

            if pdf_result["text"]:
                att.document_text = pdf_result["text"]
        else:
            logger.warning("[PDF DEBUG] received: %s -- NO FILE DATA", att.filename)
            pdf_result = {
                "text": None,
                "is_scanned": False,
                "rendered_images": [],
                "error": "PDF file data was not received. Please re-upload the file.",
            }

    logger.info("[PDF DEBUG 8] PDF processing total: %.2fs", time.time() - t_start)

    # ── Step 2: Resolve model ──────────────────────────────────────
    actual_model = resolve_model(request.model, request.attachments, pdf_result)
    logger.info("[PDF DEBUG 9] Model selected: %s", actual_model)

    # ── Step 3: Log attachment summary ─────────────────────────────
    has_images = any(att.image_base64 for att in request.attachments)
    has_pdf = any(att.content_type == "application/pdf" for att in request.attachments)

    if has_images:
        img_sizes = [len(att.image_base64) for att in request.attachments if att.image_base64]
        logger.info("[Attachment] images: %d | sizes=%s | model=%s", len(img_sizes), img_sizes, actual_model)
    if has_pdf and pdf_result:
        if pdf_result.get("error"):
            logger.error("[PDF] Error: %s", pdf_result["error"])
        else:
            text_len = len(pdf_result.get("text", "") or "")
            num_pages = len(pdf_result.get("rendered_images", []))
            logger.info(
                "[PDF] filename=%s | type=%s | text_chars=%d | rendered_pages=%d | model=%s",
                pdf_attachments[0].filename if pdf_attachments else "?",
                "scanned" if pdf_result.get("is_scanned") else "text",
                text_len, num_pages, actual_model,
            )

    # ── Step 4: Build message list for AI provider ────────────────
    ai_messages = [{"role": m.role, "content": m.content} for m in request.messages]

    # ── Step 5: Attach images to last user message ─────────────────
    image_b64_list = [att.image_base64 for att in request.attachments if att.image_base64]
    if pdf_result and pdf_result.get("rendered_images"):
        image_b64_list.extend(pdf_result["rendered_images"])

    if image_b64_list:
        for msg in reversed(ai_messages):
            if msg["role"] == "user":
                msg["images"] = image_b64_list
                logger.info("[PDF DEBUG 10] Attached %d image(s) to user message, total b64 chars=%d (%.1f MB)",
                            len(image_b64_list), sum(len(i) for i in image_b64_list),
                            sum(len(i) for i in image_b64_list) * 3 / 4 / 1024 / 1024)
                break

    # ── Step 6: Inject document content into user message ──────────
    has_images_now = len(image_b64_list) > 0
    has_pdf_text = pdf_result and pdf_result.get("text")
    has_pdf_error = pdf_result and pdf_result.get("error")

    last_user_msg = None
    for msg in reversed(ai_messages):
        if msg["role"] == "user":
            last_user_msg = msg
            break

    user_question = last_user_msg["content"] if last_user_msg else ""

    if last_user_msg is not None:
        original_content = last_user_msg["content"]
        injected_parts = []

        # ── PDF text injection ──
        if has_pdf_text and not has_pdf_error:
            raw_text = pdf_result["text"] or ""

            # Use context manager for document trimming
            text = await asyncio.to_thread(
                trim_document_text,
                raw_text,
                model=actual_model,
                question=user_question,
                ollama_num_ctx=settings.OLLAMA_NUM_CTX,
            )
            logger.info("[Context] Document trimmed: %d chars -> %d chars",
                        len(raw_text), len(text))

            injected_parts.append(
                f"Here is a document for you to analyze.\n"
                f"Answer the user's question using the document content below.\n"
                f"If the answer is not in the provided content, say so.\n\n"
                f"--- Begin Document ---\n\n"
                f"{text}\n\n"
                f"--- End Document ---"
            )

        # ── PDF error injection ──
        elif has_pdf_error:
            injected_parts.append(
                f"The document could not be processed: {pdf_result['error']}\n"
                f"Tell the user the file could not be read and suggest they try again."
            )

        # ── Image reference injection ──
        if has_images_now:
            injected_parts.append(
                f"The images provided above contain visual information. "
                f"Analyze the images directly to answer the question. "
                f"Extract any visible text, describe objects, charts, diagrams, "
                f"or other visual elements."
            )

        # Combine: injected context FIRST, then original user question
        if injected_parts:
            new_content = "\n\n".join(injected_parts) + "\n\n" + original_content
            last_user_msg["content"] = new_content

    # ── Minimal system prompt ──
    ai_messages.insert(0, {
        "role": "system",
        "content": "You are NativeMind, a helpful AI assistant. Analyze all provided content carefully and give thorough, accurate answers.",
    })

    # ── Apply context management ───────────────────────────────────
    # Trim messages to fit within the model's context window
    ai_messages = build_safe_messages(
        ai_messages,
        model=actual_model,
        ollama_num_ctx=settings.OLLAMA_NUM_CTX,
    )

    # ── Log final request summary ──────────────────────────────────
    total_content_chars = sum(len(m.get("content", "")) for m in ai_messages)
    total_images = sum(len(m.get("images", [])) for m in ai_messages)
    est_tokens = estimate_tokens(" ".join(m.get("content", "") for m in ai_messages))
    limits = get_model_context_limit(actual_model, settings.OLLAMA_NUM_CTX)
    logger.info("[Context] AI request ready: model=%s context=%d tokens messages=%d "
                "content_chars=%d est_tokens=~%d images=%d",
                actual_model, limits["context_tokens"], len(ai_messages),
                total_content_chars, est_tokens, total_images)

    # ── Step 7: Stream response ────────────────────────────────────
    async def event_stream():
        logger.info("[Chat] AI request started")
        t_ollama = time.time()
        first_token = True
        assistant_content = ""
        db_conversation = conversation  # closure reference
        error_occurred = False

        try:
            # Save user message to DB
            user_msg_content = request.messages[-1].content if request.messages else ""
            if user_msg_content.strip():
                user_db_msg = Message(
                    conversation_id=db_conversation.id,
                    role="user",
                    content=user_msg_content,
                )
                db.add(user_db_msg)
                await db.commit()
                await db.refresh(user_db_msg)
                logger.info("[DB] User message saved: %s", user_db_msg.id)

            # Save attachment metadata if any
            for att in request.attachments:
                attachment_record = Attachment(
                    conversation_id=db_conversation.id,
                    message_id=user_db_msg.id if user_msg_content.strip() else None,
                    filename=att.filename,
                    file_type=att.content_type,
                    file_size=len(att.pdf_base64 or att.image_base64 or ""),
                )
                db.add(attachment_record)
            if request.attachments:
                await db.commit()

            async for chunk in chat_service.stream_chat(
                ai_messages,
                model=actual_model,
            ):
                if first_token:
                    t_first = time.time() - t_ollama
                    logger.info("[PDF DEBUG 15] First response token in %.2fs", t_first)
                    first_token = False
                assistant_content += chunk
                yield f"data: {json.dumps({'content': chunk, 'done': False, 'model': actual_model})}\n\n"
            t_done = time.time() - t_ollama
            logger.info("[PDF DEBUG 16] Stream completed in %.2fs", t_done)

            # Save assistant message to DB
            if assistant_content.strip():
                assistant_db_msg = Message(
                    conversation_id=db_conversation.id,
                    role="assistant",
                    content=assistant_content,
                    model=actual_model,
                )
                db.add(assistant_db_msg)

                # Update conversation timestamp
                db_conversation.updated_at = func.now()
                await db.commit()
                logger.info("[DB] Assistant message saved: %s", assistant_db_msg.id)

            # Send the conversation_id so the frontend can track it
            conv_id_for_response = db_conversation.id if db_conversation else None
            yield f"data: {json.dumps({'content': '', 'done': True, 'model': actual_model, 'conversation_id': conv_id_for_response})}\n\n"

        except Exception as e:
            error_occurred = True
            t_err = time.time() - t_ollama
            logger.error("[PDF DEBUG ERROR] Stream error after %.2fs: %s", t_err, str(e))
            error_msg = str(e)
            if "exceed_context" in error_msg.lower() or "context size" in error_msg.lower():
                user_error = (
                    "This request contains more content than the selected model "
                    "can process at once. Try asking about a specific section or page."
                )
            elif "connection" in error_msg.lower() or "refused" in error_msg.lower():
                if settings.AI_PROVIDER == "cloud":
                    user_error = "NativeMind couldn't connect to the cloud AI provider. Please try again later."
                else:
                    user_error = "NativeMind couldn't connect to the local AI model. Make sure Ollama is running."
            elif "not found" in error_msg.lower():
                if settings.AI_PROVIDER == "cloud":
                    user_error = f"Model '{actual_model}' is not available. Please check your CLOUD_AI_MODEL setting."
                else:
                    user_error = f"Model not available. Make sure it's installed: ollama pull {actual_model}"
            else:
                user_error = f"An error occurred while processing your request: {error_msg[:200]}"

            # Try to rollback any incomplete DB state
            try:
                await db.rollback()
            except Exception:
                pass

            yield f"data: {json.dumps({'content': user_error, 'done': True, 'model': actual_model, 'error': True})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
