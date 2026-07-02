import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.ingestion.schemas import DocumentResponse
from app.models.user import User
from app.schemas.common import DataResponse, MessageResponse, PaginatedData
from app.services.document_service import DocumentService


router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=DataResponse[PaginatedData[DocumentResponse]])
async def list_documents(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[PaginatedData[DocumentResponse]]:
    documents, total = await DocumentService(db).list_documents(user.id, limit=limit, offset=offset)
    return DataResponse(
        data=PaginatedData(
            items=documents,
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(documents) < total,
        )
    )


@router.delete("/{document_id}", response_model=MessageResponse)
async def delete_document(
    document_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await DocumentService(db).delete_document(user.id, document_id)
    return MessageResponse(message="Document deleted")
