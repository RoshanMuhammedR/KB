from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.chat.schemas import ChatMessageResponse, ChatRequest, ChatResponse, ChatSessionResponse
from app.features.chat.service import ChatService
from app.models.user import User
from app.schemas.common import DataResponse, PaginatedData


router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/sessions", response_model=DataResponse[PaginatedData[ChatSessionResponse]])
async def list_sessions(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[PaginatedData[ChatSessionResponse]]:
    sessions, total = await ChatService(db).list_sessions(user, limit=limit, offset=offset)
    return DataResponse(
        data=PaginatedData(
            items=sessions,
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(sessions) < total,
        )
    )


@router.get("/sessions/{session_id}/messages", response_model=DataResponse[PaginatedData[ChatMessageResponse]])
async def list_messages(
    session_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[PaginatedData[ChatMessageResponse]]:
    messages, total = await ChatService(db).list_messages(
        user, session_id, limit=limit, offset=offset
    )
    return DataResponse(
        data=PaginatedData(
            items=messages,
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(messages) < total,
        )
    )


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
