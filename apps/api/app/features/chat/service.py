import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chat.graph import run_rag_graph
from app.core.exceptions import NotFoundError
from app.features.chat.schemas import ChatCitation, ChatMessageResponse, ChatResponse, ChatSessionResponse
from app.features.llm.base import LLMProvider
from app.features.llm.factory import get_llm_provider
from app.features.retrieval.service import RetrievalService
from app.models.message import MessageRole
from app.models.user import User
from app.repositories.chat_repository import ChatRepository


class ChatService:
    def __init__(self, db: AsyncSession, llm_provider: LLMProvider | None = None) -> None:
        self.db = db
        self.chats = ChatRepository(db)
        self.retrieval = RetrievalService(db)
        self.llm_provider = llm_provider or get_llm_provider()

    async def ask(
        self,
        user: User,
        message: str,
        chat_session_id: str | None = None,
        limit: int = 5,
    ) -> ChatResponse:
        parsed_session_id = uuid.UUID(chat_session_id) if chat_session_id else None
        session = await self.chats.get_or_create_session(
            user.id, parsed_session_id, title=message[:80] or "New chat"
        )
        retrieval = await self.retrieval.retrieve(user, message, limit=limit)
        answer = await run_rag_graph(message, retrieval.results, self.llm_provider)
        citations = [
            ChatCitation(
                chunk_id=result.chunk_id,
                document_id=result.document_id,
                document_title=str(result.metadata.get("source_title") or ""),
                source_type=str(result.metadata.get("source_type") or ""),
                snippet=result.content[:500],
                locator=self._citation_locator(result.metadata),
                score=result.score,
                metadata=result.metadata,
            )
            for result in retrieval.results
        ]

        await self.chats.add_message(session.id, MessageRole.user, message)
        await self.chats.add_message(
            session.id,
            MessageRole.assistant,
            answer,
            citations=[citation.model_dump() for citation in citations],
        )
        await self.db.commit()
        return ChatResponse(chat_session_id=str(session.id), answer=answer, citations=citations)

    async def list_sessions(self, user: User) -> list[ChatSessionResponse]:
        sessions = await self.chats.list_sessions(user.id)
        return [
            ChatSessionResponse(
                id=str(session.id),
                title=session.title,
                created_at=session.created_at,
                updated_at=session.updated_at,
            )
            for session in sessions
        ]

    async def list_messages(self, user: User, chat_session_id: str) -> list[ChatMessageResponse]:
        session_id = uuid.UUID(chat_session_id)
        session = await self.chats.get_session_for_user(session_id, user.id)
        if not session:
            raise NotFoundError("Chat session not found")
        messages = await self.chats.list_messages(session_id)
        return [
            ChatMessageResponse(
                id=str(message.id),
                role=message.role.value,
                content=message.content,
                citations=message.citations,
                created_at=message.created_at,
            )
            for message in messages
        ]

    async def delete_session(self, user: User, chat_session_id: str) -> None:
        deleted = await self.chats.delete_session(uuid.UUID(chat_session_id), user.id)
        if not deleted:
            raise NotFoundError("Chat session not found")
        await self.db.commit()

    def _citation_locator(self, metadata: dict[str, object]) -> str | None:
        if page := metadata.get("page"):
            return f"p. {page}"
        if path := metadata.get("file_paths"):
            if isinstance(path, list) and path:
                return str(path[0])
        if start := metadata.get("token_start"):
            return f"token {start}"
        return None
