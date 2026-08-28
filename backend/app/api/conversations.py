"""Conversation CRUD API endpoints with user ownership verification."""

import json
import logging
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..auth.dependencies import get_current_user
from ..models.user import User
from ..models.conversation import Conversation, Message, Attachment
from ..schemas.conversation import (
    ConversationCreate,
    ConversationUpdate,
    ConversationResponse,
    ConversationListResponse,
    ConversationDetailResponse,
    MessageResponse,
    AttachmentResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

# Storage directory for dev file storage
STORAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "backend", "storage")

BACKUP_FORMAT_VERSION = 1
SUPPORTED_BACKUP_VERSIONS = [1]


def _ensure_storage_dir():
    os.makedirs(STORAGE_DIR, exist_ok=True)


def _verify_ownership(conversation: Conversation, user: User) -> None:
    """Raise 403 if the conversation doesn't belong to the user."""
    if conversation.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this conversation.",
        )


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
        title = title[:max_length - 1] + "\u2026"
    return title


def _conversation_to_export_dict(conv: Conversation) -> dict:
    """Convert a Conversation ORM object to an export-safe dictionary."""
    messages = []
    for m in sorted(conv.messages, key=lambda x: x.created_at or datetime.min.replace(tzinfo=timezone.utc)):
        attachments = []
        for att in m.attachments:
            attachments.append({
                "id": att.id,
                "filename": att.filename,
                "file_type": att.file_type,
                "file_size": att.file_size,
                "created_at": att.created_at.isoformat() if att.created_at else None,
            })
        messages.append({
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "model": m.model,
            "created_at": m.created_at.isoformat() if m.created_at else None,
            "attachments": attachments,
        })
    return {
        "id": conv.id,
        "title": conv.title,
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
        "messages": messages,
    }


# ═══════════════════════════════════════════════════════════════════════
# NON-PARAMETERIZED ROUTES (must come before /{conversation_id})
# ═══════════════════════════════════════════════════════════════════════


@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return all conversations belonging to the current user, sorted by updated_at desc."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
    )
    conversations = result.scalars().all()

    return ConversationListResponse(
        conversations=[
            ConversationResponse(
                id=c.id,
                title=c.title,
                created_at=c.created_at.isoformat() if c.created_at else "",
                updated_at=c.updated_at.isoformat() if c.updated_at else "",
            )
            for c in conversations
        ]
    )


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    body: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new conversation for the current user."""
    conversation = Conversation(user_id=current_user.id, title=body.title)
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return ConversationResponse(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at.isoformat() if conversation.created_at else "",
        updated_at=conversation.updated_at.isoformat() if conversation.updated_at else "",
    )


@router.get("/search")
async def search_conversations(
    q: str = "",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Search conversations by title and message content for the current user."""
    if not q.strip():
        result = await db.execute(
            select(Conversation)
            .where(Conversation.user_id == current_user.id)
            .order_by(Conversation.updated_at.desc())
        )
        conversations = result.scalars().all()
        return ConversationListResponse(
            conversations=[
                ConversationResponse(
                    id=c.id, title=c.title,
                    created_at=c.created_at.isoformat() if c.created_at else "",
                    updated_at=c.updated_at.isoformat() if c.updated_at else "",
                )
                for c in conversations
            ]
        )

    search_term = f"%{q.strip()}%"

    title_q = (
        select(Conversation.id)
        .where(
            Conversation.user_id == current_user.id,
            Conversation.title.ilike(search_term),
        )
    )

    msg_q = (
        select(Message.conversation_id)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(
            Conversation.user_id == current_user.id,
            Message.content.ilike(search_term),
        )
    )

    from sqlalchemy import union_all
    subq = union_all(title_q, msg_q).subquery()
    conv_ids = select(subq.c.id).distinct()

    result = await db.execute(
        select(Conversation)
        .where(Conversation.id.in_(conv_ids))
        .order_by(Conversation.updated_at.desc())
    )
    conversations = result.scalars().all()

    return ConversationListResponse(
        conversations=[
            ConversationResponse(
                id=c.id, title=c.title,
                created_at=c.created_at.isoformat() if c.created_at else "",
                updated_at=c.updated_at.isoformat() if c.updated_at else "",
            )
            for c in conversations
        ]
    )


@router.get("/export")
async def export_all_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export all conversations belonging to the current user as JSON."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .options(selectinload(Conversation.messages).selectinload(Message.attachments))
        .order_by(Conversation.updated_at.desc())
    )
    conversations = result.scalars().all()

    export_data = {
        "format": "nativemind-backup",
        "version": BACKUP_FORMAT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "conversations": [_conversation_to_export_dict(c) for c in conversations],
    }

    json_str = json.dumps(export_data, indent=2, ensure_ascii=False)
    return StreamingResponse(
        iter([json_str]),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="nativemind-backup-all.json"'},
    )


@router.post("/import")
async def import_conversations(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Import conversations from a NativeMind JSON backup file."""
    try:
        content = await file.read()
        if len(content) > 50 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Backup file is too large. Maximum size is 50MB.")
        data = json.loads(content.decode("utf-8"))
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON file.")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Invalid file encoding. Expected UTF-8.")

    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Invalid NativeMind backup file.")

    if data.get("format") != "nativemind-backup":
        raise HTTPException(status_code=400, detail="Invalid NativeMind backup file. Missing 'format' field.")

    version = data.get("version")
    if not isinstance(version, int) or version not in SUPPORTED_BACKUP_VERSIONS:
        raise HTTPException(status_code=400, detail="Unsupported backup version.")

    conversations_data = data.get("conversations")
    if not isinstance(conversations_data, list):
        raise HTTPException(status_code=400, detail="Invalid backup format: missing conversations.")

    imported_count = 0
    skipped_count = 0
    error_count = 0

    for conv_data in conversations_data:
        try:
            if not isinstance(conv_data, dict):
                error_count += 1
                continue

            conv_title = conv_data.get("title", "Imported Conversation")
            if not isinstance(conv_title, str) or not conv_title.strip():
                conv_title = "Imported Conversation"

            existing = await db.execute(
                select(Conversation).where(
                    Conversation.user_id == current_user.id,
                    Conversation.title == conv_title.strip(),
                )
            )
            if existing.scalar_one_or_none() is not None:
                skipped_count += 1
                continue

            new_conv = Conversation(user_id=current_user.id, title=conv_title.strip()[:255])
            db.add(new_conv)
            await db.flush()

            messages_data = conv_data.get("messages", [])
            if isinstance(messages_data, list):
                for msg_data in messages_data:
                    if not isinstance(msg_data, dict):
                        continue
                    role = msg_data.get("role", "user")
                    if role not in ("user", "assistant", "system"):
                        role = "user"
                    content = msg_data.get("content", "")
                    if not isinstance(content, str):
                        content = str(content)
                    model_name = msg_data.get("model")
                    if model_name and not isinstance(model_name, str):
                        model_name = None
                    msg = Message(conversation_id=new_conv.id, role=role, content=content, model=model_name)
                    db.add(msg)

            imported_count += 1

        except Exception as e:
            logger.warning("[Import] Failed to import conversation: %s", str(e))
            error_count += 1
            continue

    await db.commit()

    if imported_count == 0 and error_count > 0:
        raise HTTPException(status_code=400, detail="Some conversations could not be imported.")

    message_parts = []
    if imported_count > 0:
        message_parts.append(f"{imported_count} conversation{'s' if imported_count != 1 else ''} imported")
    if skipped_count > 0:
        message_parts.append(f"{skipped_count} duplicate{'s' if skipped_count != 1 else ''} skipped")
    if error_count > 0:
        message_parts.append(f"{error_count} failed")

    return {
        "message": ". ".join(message_parts) + ".",
        "imported": imported_count,
        "skipped": skipped_count,
        "errors": error_count,
    }


# ═══════════════════════════════════════════════════════════════════════
# PARAMETERIZED ROUTES (/{{conversation_id}} and sub-paths)
# ═══════════════════════════════════════════════════════════════════════


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return a conversation with all its messages."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages).selectinload(Message.attachments))
    )
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    _verify_ownership(conversation, current_user)

    return ConversationDetailResponse(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at.isoformat() if conversation.created_at else "",
        updated_at=conversation.updated_at.isoformat() if conversation.updated_at else "",
        messages=[
            MessageResponse(
                id=m.id, conversation_id=m.conversation_id, role=m.role,
                content=m.content, model=m.model,
                created_at=m.created_at.isoformat() if m.created_at else "",
            )
            for m in conversation.messages
        ],
    )


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: str,
    body: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a conversation's title."""
    result = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    _verify_ownership(conversation, current_user)

    conversation.title = body.title.strip()
    await db.commit()
    await db.refresh(conversation)

    return ConversationResponse(
        id=conversation.id, title=conversation.title,
        created_at=conversation.created_at.isoformat() if conversation.created_at else "",
        updated_at=conversation.updated_at.isoformat() if conversation.updated_at else "",
    )


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a conversation and all its messages/attachments."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.attachments))
    )
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    _verify_ownership(conversation, current_user)

    for att in conversation.attachments:
        if att.storage_path and os.path.exists(att.storage_path):
            try:
                os.remove(att.storage_path)
            except OSError:
                pass

    await db.delete(conversation)
    await db.commit()


@router.get("/{conversation_id}/messages", response_model=list[MessageResponse])
async def get_conversation_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return messages for a conversation in chronological order."""
    conv_result = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    conversation = conv_result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    _verify_ownership(conversation, current_user)

    msg_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    messages = msg_result.scalars().all()

    return [
        MessageResponse(
            id=m.id, conversation_id=m.conversation_id, role=m.role,
            content=m.content, model=m.model,
            created_at=m.created_at.isoformat() if m.created_at else "",
        )
        for m in messages
    ]


@router.get("/{conversation_id}/export")
async def export_conversation_json(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export a single conversation as a JSON backup file."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages).selectinload(Message.attachments))
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    _verify_ownership(conversation, current_user)

    export_data = {
        "format": "nativemind-backup",
        "version": BACKUP_FORMAT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "conversations": [_conversation_to_export_dict(conversation)],
    }
    json_str = json.dumps(export_data, indent=2, ensure_ascii=False)
    safe_title = conversation.title.replace("/", "-").replace("\\", "-")[:50]
    filename = f"nativemind-{safe_title}.json"
    return StreamingResponse(
        iter([json_str]),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{conversation_id}/export/markdown")
async def export_conversation_markdown(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export a single conversation as Markdown."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages).selectinload(Message.attachments))
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    _verify_ownership(conversation, current_user)

    lines = [
        f"# {conversation.title}",
        "",
        f"Exported from NativeMind on {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"Conversation created: {conversation.created_at.strftime('%Y-%m-%d %H:%M') if conversation.created_at else 'Unknown'}",
        "", "---", "",
    ]
    for msg in sorted(conversation.messages, key=lambda x: x.created_at or datetime.min.replace(tzinfo=timezone.utc)):
        role_label = "**You**" if msg.role == "user" else "**NativeMind**"
        if msg.model:
            role_label += f" ({msg.model})"
        lines.extend([f"### {role_label}", "", msg.content, ""])
        for att in msg.attachments:
            lines.append(f"_Attachment: {att.filename} ({att.file_type})_")
        if msg.attachments:
            lines.append("")
    md_content = "\n".join(lines)
    safe_title = conversation.title.replace("/", "-").replace("\\", "-")[:50]
    filename = f"nativemind-{safe_title}.md"
    return StreamingResponse(
        iter([md_content]),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{conversation_id}/export/text")
async def export_conversation_text(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export a single conversation as plain text."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages).selectinload(Message.attachments))
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    _verify_ownership(conversation, current_user)

    lines = [
        conversation.title,
        "=" * len(conversation.title),
        "",
        "Exported from NativeMind",
        f"Conversation created: {conversation.created_at.strftime('%Y-%m-%d %H:%M') if conversation.created_at else 'Unknown'}",
        "", "---", "",
    ]
    for msg in sorted(conversation.messages, key=lambda x: x.created_at or datetime.min.replace(tzinfo=timezone.utc)):
        role_label = "You" if msg.role == "user" else "NativeMind"
        if msg.model:
            role_label += f" ({msg.model})"
        lines.extend([f"[{role_label}]", msg.content, ""])
        for att in msg.attachments:
            lines.append(f"  Attachment: {att.filename}")
        if msg.attachments:
            lines.append("")
    txt_content = "\n".join(lines)
    safe_title = conversation.title.replace("/", "-").replace("\\", "-")[:50]
    filename = f"nativemind-{safe_title}.txt"
    return StreamingResponse(
        iter([txt_content]),
        media_type="text/plain",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{conversation_id}/export/pdf")
async def export_conversation_pdf(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export a single conversation as a professionally formatted PDF."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages).selectinload(Message.attachments))
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    _verify_ownership(conversation, current_user)

    try:
        from ..services.export_service import export_conversation_to_pdf, _sanitize_filename

        sorted_msgs = sorted(
            conversation.messages,
            key=lambda x: x.created_at or datetime.min.replace(tzinfo=timezone.utc),
        )

        messages_data = [
            {
                "role": m.role,
                "content": m.content,
                "model": m.model,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in sorted_msgs
        ]

        attachments_data = []
        for m in sorted_msgs:
            for att in m.attachments:
                attachments_data.append({
                    "filename": att.filename,
                    "file_type": att.file_type,
                    "file_size": att.file_size,
                })

        pdf_bytes = export_conversation_to_pdf(
            title=conversation.title,
            messages=messages_data,
            created_at=conversation.created_at.isoformat() if conversation.created_at else None,
            attachments=attachments_data,
        )

        safe_name = _sanitize_filename(conversation.title)
        filename = f"NativeMind_{safe_name}.pdf"

        return StreamingResponse(
            iter([pdf_bytes]),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        logger.error("[Export] PDF generation failed: %s", str(e))
        raise HTTPException(status_code=500, detail="Could not create the PDF. Please try again.")


@router.get("/{conversation_id}/export/docx")
async def export_conversation_docx(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export a single conversation as a Word document (.docx)."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages).selectinload(Message.attachments))
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    _verify_ownership(conversation, current_user)

    try:
        from ..services.export_service import export_conversation_to_docx, _sanitize_filename

        sorted_msgs = sorted(
            conversation.messages,
            key=lambda x: x.created_at or datetime.min.replace(tzinfo=timezone.utc),
        )

        messages_data = [
            {
                "role": m.role,
                "content": m.content,
                "model": m.model,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in sorted_msgs
        ]

        attachments_data = []
        for m in sorted_msgs:
            for att in m.attachments:
                attachments_data.append({
                    "filename": att.filename,
                    "file_type": att.file_type,
                    "file_size": att.file_size,
                })

        docx_bytes = export_conversation_to_docx(
            title=conversation.title,
            messages=messages_data,
            created_at=conversation.created_at.isoformat() if conversation.created_at else None,
            attachments=attachments_data,
        )

        safe_name = _sanitize_filename(conversation.title)
        filename = f"NativeMind_{safe_name}.docx"

        return StreamingResponse(
            iter([docx_bytes]),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        logger.error("[Export] DOCX generation failed: %s", str(e))
        raise HTTPException(status_code=500, detail="Could not create the Word document. Please try again.")
