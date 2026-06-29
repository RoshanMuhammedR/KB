from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError, ValidationError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from app.features.auth.schemas import TokenPair, UserResponse
from app.repositories.user_repository import UserRepository


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.users = UserRepository(db)
        self.db = db

    async def signup(self, email: str, password: str, name: str | None = None) -> TokenPair:
        existing = await self.users.get_by_email(email)
        if existing:
            raise ValidationError("An account already exists for this email")

        user = await self.users.create(email=email, hashed_password=hash_password(password), name=name)
        await self.db.commit()
        return self._token_pair(str(user.id), user.email, user.name)

    async def login(self, email: str, password: str) -> TokenPair:
        user = await self.users.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise AuthError("Invalid email or password")
        return self._token_pair(str(user.id), user.email, user.name)

    def _token_pair(self, user_id: str, email: str, name: str | None) -> TokenPair:
        return TokenPair(
            access_token=create_access_token(user_id),
            refresh_token=create_refresh_token(user_id),
            user=UserResponse(id=user_id, email=email, name=name),
        )
