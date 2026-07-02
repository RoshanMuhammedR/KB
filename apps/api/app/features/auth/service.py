import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError, ValidationError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.features.auth.schemas import TokenPair, UserResponse
from app.repositories.user_repository import UserRepository


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.users = UserRepository(db)
        self.db = db

    async def signup(self, email: str, password: str, name: str | None = None) -> tuple[TokenPair, str]:
        existing = await self.users.get_by_email(email)
        if existing:
            raise ValidationError("An account already exists for this email")

        user = await self.users.create(email=email, hashed_password=hash_password(password), name=name)
        await self.db.commit()
        return self._token_pair(str(user.id), user.email, user.name)

    async def login(self, email: str, password: str) -> tuple[TokenPair, str]:
        user = await self.users.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise AuthError("Invalid email or password")
        return self._token_pair(str(user.id), user.email, user.name)

    async def refresh(self, refresh_token: str) -> tuple[TokenPair, str]:
        payload = decode_token(refresh_token, expected_type="refresh")
        try:
            user_id = uuid.UUID(str(payload["sub"]))
        except ValueError as exc:
            raise AuthError("Invalid refresh token") from exc
        user = await self.users.get_by_id(user_id)
        if not user:
            raise AuthError("Invalid refresh token")
        return self._token_pair(str(user.id), user.email, user.name)

    @staticmethod
    def issue_access_token(user_id: str, email: str, name: str | None) -> TokenPair:
        return TokenPair(
            access_token=create_access_token(user_id),
            user=UserResponse(id=user_id, email=email, name=name),
        )

    def _token_pair(self, user_id: str, email: str, name: str | None) -> tuple[TokenPair, str]:
        return self.issue_access_token(user_id, email, name), create_refresh_token(user_id)
