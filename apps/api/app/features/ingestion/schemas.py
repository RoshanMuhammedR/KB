from pydantic import BaseModel, HttpUrl


class IngestYouTubeRequest(BaseModel):
    url: HttpUrl


class IngestResponse(BaseModel):
    source_id: str
    document_id: str
    chunks_created: int
    status: str

