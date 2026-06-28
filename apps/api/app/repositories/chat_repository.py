import uuid
from typing import Any

from sqlalchemy import select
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
        await self.db.flush()
        return message

    async def list_messages(self, chat_session_id: uuid.UUID) -> list[Message]:
        result = await self.db.execute(
            select(Message)
            .where(Message.chat_session_id == chat_session_id)
            .order_by(Message.created_at.asc())
        )
        return list(result.scalars().all())

