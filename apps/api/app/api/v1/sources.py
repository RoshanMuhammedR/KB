from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.ingestion.schemas import IngestResponse, IngestYouTubeRequest
from app.models.user import User
from app.schemas.common import DataResponse
from app.services.document_service import DocumentService


router = APIRouter(prefix="/sources", tags=["sources"])


@router.post("/youtube", response_model=DataResponse[IngestResponse])
async def ingest_youtube(
    payload: IngestYouTubeRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[IngestResponse]:
    response = await DocumentService(db).ingest_youtube(user, str(payload.url))
    return DataResponse(data=response)

