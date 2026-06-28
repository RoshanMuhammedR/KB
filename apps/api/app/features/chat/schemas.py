from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    chat_session_id: str | None = None
    limit: int = Field(default=5, ge=1, le=10)


class ChatCitation(BaseModel):
    chunk_id: str
    document_id: str
    score: float
    metadata: dict[str, object]


class ChatResponse(BaseModel):
    chat_session_id: str
    answer: str
    citations: list[ChatCitation]

