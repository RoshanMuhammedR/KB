from fastapi import APIRouter, Depends

from app.config.settings import settings
from app.features.auth.dependencies import get_current_user
from app.models.user import User
from app.schemas.common import DataResponse


router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("", response_model=DataResponse[dict[str, object]])
async def providers(_: User = Depends(get_current_user)) -> DataResponse[dict[str, object]]:
    return DataResponse(
        data={
            "llm_provider": settings.llm_provider,
            "llm_model": settings.llm_model,
            "embedding_provider": settings.embedding_provider,
            "embedding_model": settings.embedding_model,
            "embedding_dimensions": settings.embedding_dimensions,
            "storage_provider": settings.storage_provider,
        }
    )

