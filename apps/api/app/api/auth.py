from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.exceptions import AuthError
from app.db.deps import get_db
from app.features.auth.dependencies import get_current_user
from app.features.auth.schemas import LoginRequest, SignupRequest, TokenPair
from app.features.auth.service import AuthService
from app.models.user import User
from app.schemas.common import DataResponse


router = APIRouter(prefix="/auth", tags=["auth"])


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path="/api/auth",
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=settings.refresh_cookie_name, path="/api/auth")


@router.post("/signup", response_model=DataResponse[TokenPair])
async def signup(
    payload: SignupRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> DataResponse[TokenPair]:
    tokens, refresh_token = await AuthService(db).signup(payload.email, payload.password, payload.name)
    set_refresh_cookie(response, refresh_token)
    return DataResponse(data=tokens)


@router.post("/login", response_model=DataResponse[TokenPair])
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> DataResponse[TokenPair]:
    tokens, refresh_token = await AuthService(db).login(payload.email, payload.password)
    set_refresh_cookie(response, refresh_token)
    return DataResponse(data=tokens)


@router.post("/refresh", response_model=DataResponse[TokenPair])
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> DataResponse[TokenPair]:
    refresh_token = request.cookies.get(settings.refresh_cookie_name)
    if not refresh_token:
        raise AuthError("Missing refresh token")
    tokens, new_refresh_token = await AuthService(db).refresh(refresh_token)
    set_refresh_cookie(response, new_refresh_token)
    return DataResponse(data=tokens)


@router.get("/me", response_model=DataResponse[TokenPair])
async def me(user: User = Depends(get_current_user)) -> DataResponse[TokenPair]:
    tokens = AuthService.issue_access_token(str(user.id), user.email, user.name)
    return DataResponse(data=tokens)


@router.post("/logout", response_model=DataResponse[dict[str, str]])
async def logout(response: Response) -> DataResponse[dict[str, str]]:
    clear_refresh_cookie(response)
    return DataResponse(data={"message": "Logged out"})
