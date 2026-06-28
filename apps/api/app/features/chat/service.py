import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chat.graph import run_rag_graph
from app.features.chat.schemas import ChatCitation, ChatResponse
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

