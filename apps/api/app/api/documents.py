import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.ingestion.schemas import DocumentResponse
from app.models.user import User
from app.schemas.common import DataResponse, MessageResponse
from app.services.document_service import DocumentService


router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=DataResponse[list[DocumentResponse]])
async def list_documents(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[list[DocumentResponse]]:
    return DataResponse(data=await DocumentService(db).list_documents(user.id))


@router.delete("/{document_id}", response_model=MessageResponse)
async def delete_document(
    document_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await DocumentService(db).delete_document(user.id, document_id)
    return MessageResponse(message="Document deleted")
