from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    chat_session_id: str | None = None
    limit: int = Field(default=5, ge=1, le=10)


class ChatCitation(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str | None = None
    source_type: str | None = None
    snippet: str | None = None
    locator: str | None = None
    score: float
    metadata: dict[str, Any]


class ChatResponse(BaseModel):
    chat_session_id: str
    answer: str
    citations: list[ChatCitation]


class ChatSessionResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    id: str
    role: str
    content: str
    citations: list[dict[str, Any]]
    created_at: datetime
