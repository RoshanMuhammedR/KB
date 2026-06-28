from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.chat.schemas import ChatRequest, ChatResponse
from app.features.chat.service import ChatService
from app.models.user import User
from app.schemas.common import DataResponse


router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=DataResponse[ChatResponse])
async def chat(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[ChatResponse]:
    response = await ChatService(db).ask(
        user,
        payload.message,
        chat_session_id=payload.chat_session_id,
        limit=payload.limit,
    )
    return DataResponse(data=response)

