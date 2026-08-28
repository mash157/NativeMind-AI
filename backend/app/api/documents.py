import json
import os
import re
import base64
import unicodedata

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends

from ..config import settings
from ..auth.dependencies import get_current_user
from ..models.user import User


def _sanitize_filename(filename: str) -> str:
    """Sanitize a filename to prevent path traversal and unsafe characters.

    - Normalizes Unicode
    - Removes path separators and null bytes
    - Strips leading dots (hidden files)
    - Limits length
    - Falls back to 'upload' if empty
    """
    if not filename:
        return "upload"

    # Normalize unicode
    filename = unicodedata.normalize("NFKD", filename)

    # Remove path components (prevent traversal)
    filename = os.path.basename(filename)

    # Remove null bytes
    filename = filename.replace("\x00", "")

    # Remove or replace unsafe characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)

    # Strip leading dots (hidden files)
    filename = filename.lstrip(".")

    # Limit length
    if len(filename) > 200:
        name, ext = os.path.splitext(filename)
        filename = name[:195] + ext

    return filename or "upload"

router = APIRouter(prefix="/api", tags=["documents"])

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "documents")


@router.post("/documents/upload")
async def upload_document(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    """Upload a document (image or PDF) for analysis.

    Returns the file info so the frontend can reference it in chat.
    """
    # Validate file size
    contents = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(contents) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File is too large. Maximum size is {settings.MAX_UPLOAD_SIZE_MB}MB.",
        )

    # Validate file type
    content_type = file.content_type or ""
    is_image = content_type in settings.ALLOWED_IMAGE_TYPES
    is_doc = content_type in settings.ALLOWED_DOCUMENT_TYPES

    if not is_image and not is_doc:
        raise HTTPException(
            status_code=415,
            detail="This file type is not supported. Please upload an image (PNG, JPG, WEBP) or PDF.",
        )

    # For images, encode to base64 for vision model
    image_b64 = None
    if is_image:
        image_b64 = base64.b64encode(contents).decode("utf-8")

    safe_filename = _sanitize_filename(file.filename or "upload")

    return {
        "success": True,
        "filename": safe_filename,
        "content_type": content_type,
        "size": len(contents),
        "type": "image" if is_image else "document",
        "image_base64": image_b64,
    }
