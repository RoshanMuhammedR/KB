from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.models.user import User
from app.schemas.common import DataResponse
from app.services.document_service import DocumentService


router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=DataResponse[list[dict[str, object]]])
async def list_documents(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DataResponse[list[dict[str, object]]]:
    return DataResponse(data=await DocumentService(db).list_documents(user.id))

