"""resize embeddings for bge-en-icl

Revision ID: 0003_embedding_dimension_4096
Revises: 0002_jobs_and_document_metadata
Create Date: 2026-06-30
"""

from collections.abc import Sequence

from alembic import op
from pgvector.sqlalchemy import Vector


revision: str = "0003_embedding_dimension_4096"
down_revision: str | None = "0002_jobs_and_document_metadata"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _assert_all_embeddings_have_dimensions(dimensions: int) -> None:
    op.execute(
        f"""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1
                    FROM chunks
                    WHERE vector_dims(embedding) != {dimensions}
                ) THEN
                    RAISE EXCEPTION
                        'Existing chunk embeddings do not match the target dimension %. Re-ingest documents or use the original embedding model before migrating.',
                        {dimensions};
                END IF;
            END $$;
            """
    )


def upgrade() -> None:
    _assert_all_embeddings_have_dimensions(4096)
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding")
    op.alter_column(
        "chunks",
        "embedding",
        existing_type=Vector(1536),
        type_=Vector(4096),
        postgresql_using="embedding::vector(4096)",
        nullable=False,
    )


def downgrade() -> None:
    _assert_all_embeddings_have_dimensions(1536)
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding")
    op.alter_column(
        "chunks",
        "embedding",
        existing_type=Vector(4096),
        type_=Vector(1536),
        postgresql_using="embedding::vector(1536)",
        nullable=False,
    )
    op.execute("CREATE INDEX ix_chunks_embedding ON chunks USING ivfflat (embedding vector_cosine_ops)")
