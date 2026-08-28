"""System status, diagnostics, and storage management endpoints.

Provides detailed health/status information about:
- AI provider availability (Ollama or cloud)
- Model installation status
- Database statistics (conversation/message counts)
- Storage size
- Application configuration
"""

import logging
import os

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..auth.dependencies import get_current_user
from ..models.user import User
from ..models.conversation import Conversation, Message
from ..config import settings
from ..services.ai_provider import get_ai_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/system", tags=["system"])


class ModelStatus(BaseModel):
    name: str
    installed: bool
    description: str
    type: str  # "text" or "vision"


class SystemStatus(BaseModel):
    status: str  # "ok" or "degraded"
    ai_provider: str
    provider_running: bool
    models: list[ModelStatus]
    database_ok: bool
    environment: str
    version: str
    uptime_info: str


class StorageStats(BaseModel):
    conversation_count: int
    message_count: int
    database_size_bytes: int
    database_size_human: str
    storage_dir: str


@router.get("/status", response_model=SystemStatus)
async def get_system_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get comprehensive system status for diagnostics."""
    provider = get_ai_provider()

    # Check AI provider
    provider_running = False
    try:
        provider_running = await provider.is_available()
    except Exception:
        pass

    # Check models
    installed_models = []
    if provider_running:
        try:
            models = await provider.list_models()
            installed_names = {m["name"] for m in models}
        except Exception:
            installed_names = set()
    else:
        installed_names = set()

    # Define expected models based on provider
    if settings.AI_PROVIDER == "cloud":
        expected_models = [
            (settings.CLOUD_AI_MODEL, "text", "Cloud text AI model"),
            (settings.CLOUD_AI_VISION_MODEL, "vision", "Cloud vision AI model"),
        ]
    else:
        expected_models = [
            ("qwen3:8b", "text", "General-purpose text AI for chat, coding, and reasoning"),
            ("qwen3-vl:4b", "vision", "Vision AI for images, OCR, screenshots, and document analysis"),
        ]

    for model_name, model_type, model_desc in expected_models:
        is_installed = model_name in installed_names or any(
            installed_name.startswith(model_name.split(":")[0])
            for installed_name in installed_names
        )
        installed_models.append(ModelStatus(
            name=model_name,
            installed=is_installed,
            description=model_desc,
            type=model_type,
        ))

    # Check database
    db_ok = True
    try:
        await db.execute(select(func.count()).select_from(Conversation))
    except Exception:
        db_ok = False

    # Determine overall status
    overall_status = "ok"
    if not provider_running or not db_ok:
        overall_status = "degraded"

    return SystemStatus(
        status=overall_status,
        ai_provider=settings.AI_PROVIDER,
        provider_running=provider_running,
        models=installed_models,
        database_ok=db_ok,
        environment=settings.ENVIRONMENT,
        version="1.0.0",
        uptime_info="Local-first AI workspace",
    )


@router.get("/stats", response_model=StorageStats)
async def get_storage_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get storage statistics for the current user.

    Returns conversation count, message count, and database file size.
    """
    # Count conversations for current user
    conv_result = await db.execute(
        select(func.count()).select_from(Conversation).where(
            Conversation.user_id == current_user.id
        )
    )
    conversation_count = conv_result.scalar() or 0

    # Count messages for current user (via conversation join)
    msg_result = await db.execute(
        select(func.count()).select_from(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(Conversation.user_id == current_user.id)
    )
    message_count = msg_result.scalar() or 0

    # Database size (only available for SQLite; PostgreSQL size requires SQL query)
    db_size = 0
    if "sqlite" in settings.DATABASE_URL.lower():
        db_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "backend", "nativemind.db")
        if os.path.exists(db_path):
            try:
                db_size = os.path.getsize(db_path)
            except OSError:
                pass

    def human_size(size_bytes: int) -> str:
        for unit in ["B", "KB", "MB", "GB"]:
            if size_bytes < 1024:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.1f} TB"

    storage_dir = settings.STORAGE_DIR

    return StorageStats(
        conversation_count=conversation_count,
        message_count=message_count,
        database_size_bytes=db_size,
        database_size_human=human_size(db_size),
        storage_dir=os.path.abspath(storage_dir),
    )


class ClearConfirmRequest(BaseModel):
    confirm: bool = False


@router.post("/clear-conversations")
async def clear_all_conversations(
    body: ClearConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Permanently delete all conversations and messages for the current user.

    Requires explicit confirmation via {"confirm": true}.
    This is a destructive operation and cannot be undone.
    """
    if not body.confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Must pass {\"confirm\": true} to clear all conversations.",
        )

    # Count before deletion
    conv_result = await db.execute(
        select(func.count()).select_from(Conversation).where(
            Conversation.user_id == current_user.id
        )
    )
    conv_count = conv_result.scalar() or 0

    msg_result = await db.execute(
        select(func.count()).select_from(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(Conversation.user_id == current_user.id)
    )
    msg_count = msg_result.scalar() or 0

    # Delete all conversations (cascade deletes messages and attachments)
    convs = await db.execute(
        select(Conversation).where(Conversation.user_id == current_user.id)
    )
    for conv in convs.scalars().all():
        await db.delete(conv)

    await db.commit()

    logger.info(
        "[System] User %s cleared %d conversations and %d messages",
        current_user.email, conv_count, msg_count,
    )

    return {
        "message": f"Cleared {conv_count} conversations and {msg_count} messages.",
        "conversations_deleted": conv_count,
        "messages_deleted": msg_count,
    }


@router.get("/data-folder")
async def get_data_folder(
    current_user: User = Depends(get_current_user),
):
    """Return the path to the NativeMind data folder."""
    data_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "backend")
    )
    return {"path": data_dir}
