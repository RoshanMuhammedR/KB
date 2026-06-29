from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.retrieval.schemas import RetrievalRequest, RetrievalResponse
from app.features.retrieval.service import RetrievalService
from app.models.user import User
from app.schemas.common import DataResponse


router = APIRouter(prefix="/retrieval", tags=["retrieval"])


@router.post("", response_model=DataResponse[RetrievalResponse])
async def retrieve(
    payload: RetrievalRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[RetrievalResponse]:
    return DataResponse(data=await RetrievalService(db).retrieve(user, payload.query, payload.limit))

