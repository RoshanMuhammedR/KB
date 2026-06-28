from fastapi import APIRouter

from app.schemas.common import DataResponse


router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=DataResponse[dict[str, str]])
async def health() -> DataResponse[dict[str, str]]:
    return DataResponse(data={"status": "ok"})

