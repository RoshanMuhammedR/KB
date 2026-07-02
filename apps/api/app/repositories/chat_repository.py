import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat_session import ChatSession
from app.models.message import Message, MessageRole


class ChatRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_or_create_session(
        self, user_id: uuid.UUID, chat_session_id: uuid.UUID | None, title: str
    ) -> ChatSession:
        if chat_session_id:
            session = await self.db.get(ChatSession, chat_session_id)
            if session and session.user_id == user_id:
                return session

        session = ChatSession(user_id=user_id, title=title)
        self.db.add(session)
        await self.db.flush()
        return session

    async def list_sessions(
        self, user_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> tuple[list[ChatSession], int]:
        total_result = await self.db.execute(
            select(func.count(ChatSession.id)).where(ChatSession.user_id == user_id)
        )
        result = await self.db.execute(
            select(ChatSession)
            .where(ChatSession.user_id == user_id)
            .order_by(ChatSession.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), int(total_result.scalar_one())

    async def get_session_for_user(
        self, chat_session_id: uuid.UUID, user_id: uuid.UUID
    ) -> ChatSession | None:
        result = await self.db.execute(
            select(ChatSession).where(ChatSession.id == chat_session_id, ChatSession.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def add_message(
        self,
        chat_session_id: uuid.UUID,
        role: MessageRole,
        content: str,
        citations: list[dict[str, Any]] | None = None,
    ) -> Message:
        message = Message(
            chat_session_id=chat_session_id,
            role=role,
            content=content,
            citations=citations or [],
        )
        self.db.add(message)
        session = await self.db.get(ChatSession, chat_session_id)
        if session:
            session.updated_at = datetime.now(UTC)
        await self.db.flush()
        return message

    async def list_messages(
        self, chat_session_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> tuple[list[Message], int]:
        total_result = await self.db.execute(
            select(func.count(Message.id)).where(Message.chat_session_id == chat_session_id)
        )
        result = await self.db.execute(
            select(Message)
            .where(Message.chat_session_id == chat_session_id)
            .order_by(Message.created_at.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), int(total_result.scalar_one())

    async def delete_session(self, chat_session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        result = await self.db.execute(
            delete(ChatSession).where(ChatSession.id == chat_session_id, ChatSession.user_id == user_id)
        )
        return bool(result.rowcount)
