"""embedding dimensions aligned for dev-reset schema

Revision ID: 0003_embedding_dimension_4096
Revises: 0002_jobs_and_document_metadata
Create Date: 2026-06-30
"""

from collections.abc import Sequence


revision: str = "0003_embedding_dimension_4096"
down_revision: str | None = "0002_jobs_and_document_metadata"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Dev reset path: 0001 now creates the active 1536-d indexed vector schema.
    pass


def downgrade() -> None:
    pass
