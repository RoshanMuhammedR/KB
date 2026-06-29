from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.features.auth.schemas import LoginRequest, SignupRequest, TokenPair
from app.features.auth.service import AuthService
from app.schemas.common import DataResponse


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=DataResponse[TokenPair])
async def signup(payload: SignupRequest, db: AsyncSession = Depends(get_db)) -> DataResponse[TokenPair]:
    return DataResponse(data=await AuthService(db).signup(payload.email, payload.password, payload.name))


@router.post("/login", response_model=DataResponse[TokenPair])
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> DataResponse[TokenPair]:
    return DataResponse(data=await AuthService(db).login(payload.email, payload.password))
