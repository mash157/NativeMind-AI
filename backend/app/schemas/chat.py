from pydantic import BaseModel, Field


class Attachment(BaseModel):
    """An attachment (image or document) sent with a chat message."""
    filename: str = Field(..., description="Original filename")
    content_type: str = Field(..., description="MIME type")
    image_base64: str | None = Field(default=None, description="Base64-encoded image data")
    pdf_base64: str | None = Field(default=None, description="Base64-encoded PDF data")
    document_text: str | None = Field(default=None, description="Extracted text from PDF")


class ChatMessage(BaseModel):
    role: str = Field(..., description="Message role: 'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class ChatRequest(BaseModel):
    model: str = Field(default="auto", description="Model selection: 'auto', 'qwen3:8b', or 'qwen3-vl:4b'")
    messages: list[ChatMessage] = Field(..., description="Conversation history")
    conversation_id: str | None = Field(default=None, description="Optional conversation ID")
    attachments: list[Attachment] = Field(default_factory=list, description="Image/document attachments")


class ChatResponse(BaseModel):
    content: str
    model: str
    done: bool


class ModelInfo(BaseModel):
    name: str
    type: str = "text"  # "text" or "vision"
    available: bool = True
    provider: str = "ollama"


class ModelsResponse(BaseModel):
    models: list[ModelInfo]


class HealthResponse(BaseModel):
    status: str
    ollama: bool
    model: str
