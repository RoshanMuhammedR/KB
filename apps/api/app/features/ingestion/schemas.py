from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class IngestYouTubeRequest(BaseModel):
    url: HttpUrl


class SourceUrlIngestRequest(BaseModel):
    url: HttpUrl
    source_type: str | None = None


class IngestResponse(BaseModel):
    source_id: str
    document_id: str
    chunks_created: int
    status: str


class JobResponse(BaseModel):
    id: str
    source_id: str | None = None
    document_id: str | None = None
    source_type: str
    source_kind: str
    source_value: str
    status: str
    step: str
    progress: int
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class DocumentResponse(BaseModel):
    id: str
    source_id: str
    source_type: str
    source_value: str
    title: str
    status: str
    mega_path: str | None = None
    raw_text_length: int
    chunk_count: int
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
