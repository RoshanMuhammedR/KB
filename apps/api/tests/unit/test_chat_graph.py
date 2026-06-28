from app.features.chat.graph import build_rag_messages
from app.features.retrieval.schemas import RetrievedChunk


def test_build_rag_messages_includes_context_and_question() -> None:
    messages = build_rag_messages(
        "What happened?",
        [
            RetrievedChunk(
                chunk_id="chunk-1",
                document_id="doc-1",
                content="A useful fact.",
                score=0.9,
                metadata={},
            )
        ],
    )

    assert messages[0]["role"] == "system"
    assert "A useful fact." in messages[1]["content"]
    assert "What happened?" in messages[1]["content"]

