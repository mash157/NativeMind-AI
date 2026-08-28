"""Conversation request / response schemas."""

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    """Request body for creating a conversation."""
    title: str = Field(default="New Chat", max_length=255)


class ConversationUpdate(BaseModel):
    """Request body for updating a conversation."""
    title: str = Field(..., min_length=1, max_length=255)


class ConversationResponse(BaseModel):
    """Response for a single conversation."""
    id: str
    title: str
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class ConversationListResponse(BaseModel):
    """Response for listing conversations."""
    conversations: list[ConversationResponse]


class MessageCreate(BaseModel):
    """Request body for creating a message."""
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str = Field(default="")
    model: str | None = Field(default=None)


class MessageResponse(BaseModel):
    """Response for a single message."""
    id: str
    conversation_id: str
    role: str
    content: str
    model: str | None
    created_at: str

    class Config:
        from_attributes = True


class AttachmentResponse(BaseModel):
    """Response for attachment metadata."""
    id: str
    conversation_id: str
    message_id: str | None
    filename: str
    file_type: str
    file_size: int
    storage_path: str | None
    created_at: str

    class Config:
        from_attributes = True


class ConversationDetailResponse(BaseModel):
    """Response for a conversation with its messages."""
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[MessageResponse]

    class Config:
        from_attributes = True
