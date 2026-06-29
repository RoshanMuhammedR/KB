from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.chat.schemas import ChatMessageResponse, ChatRequest, ChatResponse, ChatSessionResponse
from app.features.chat.service import ChatService
from app.models.user import User
from app.schemas.common import DataResponse


router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/sessions", response_model=DataResponse[list[ChatSessionResponse]])
async def list_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[list[ChatSessionResponse]]:
    return DataResponse(data=await ChatService(db).list_sessions(user))


@router.get("/sessions/{session_id}/messages", response_model=DataResponse[list[ChatMessageResponse]])
async def list_messages(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[list[ChatMessageResponse]]:
    return DataResponse(data=await ChatService(db).list_messages(user, session_id))


@router.delete("/sessions/{session_id}", response_model=DataResponse[dict[str, str]])
async def delete_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[dict[str, str]]:
    await ChatService(db).delete_session(user, session_id)
    return DataResponse(data={"message": "Chat session deleted"})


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
