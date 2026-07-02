from app.features.llm.base import LLMProvider
from app.features.retrieval.schemas import RetrievedChunk


def build_rag_messages(question: str, chunks: list[RetrievedChunk]) -> list[dict[str, str]]:
    context = "\n\n".join(
        f"[{index + 1}] {chunk.content}" for index, chunk in enumerate(chunks)
    )
    return [
        {
            "role": "system",
            "content": (
                "Answer using the provided context. If the context is insufficient, say so. "
                "Keep the answer concise. When a claim uses context, cite it inline with "
                "the matching bracket number like [1]. Do not cite sources you did not use."
            ),
        },
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
    ]


async def run_rag_graph(
    question: str,
    chunks: list[RetrievedChunk],
    llm_provider: LLMProvider,
) -> str:
    """Small graph-shaped boundary; LangGraph can replace this without touching routes."""
    return await llm_provider.complete(build_rag_messages(question, chunks))
