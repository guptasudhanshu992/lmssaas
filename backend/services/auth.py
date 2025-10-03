from __future__ import annotations
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import HTTPException, status
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from backend.models.sql_models import User, RefreshToken, EmailToken
from backend.models.auth import Role, Subscription, UserCreate, UserPublic
from backend.services.jwt_tokens import JWTService
from backend.config.settings import settings
import secrets

pwd_context = CryptContext(schemes=["bcrypt_sha256"], deprecated="auto")

class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def hash_password(self, password: str) -> str:
        return pwd_context.hash(password)

    def verify_password(self, plain: str, hashed: str) -> bool:
        return pwd_context.verify(plain, hashed)

    async def register_user(self, email: str, password: str) -> User:
        # Check existing
        existing = await self.db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
        try:
            pwd_hash = self.hash_password(password)
        except ValueError as e:
            msg = str(e)
            if "longer than 72 bytes" in msg:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password too long. Please use a shorter password.")
            raise
        user = User(
            email=email,
            password_hash=pwd_hash,
            role=Role.USER,
            subscription=Subscription.FREE,
            is_verified=False,
        )
        self.db.add(user)
        await self.db.flush()
        # Email token for verification
        token = secrets.token_urlsafe(48)
        et = EmailToken(
            user_id=user.id,
            token=token,
            purpose="verify",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=2),
        )
        self.db.add(et)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def create_tokens_for_user(self, user: User) -> tuple[str, str, str]:
        access = JWTService.create_access_token(user.id, user.email, user.role.value, user.subscription.value)
        refresh_token, jti = JWTService.create_refresh_token(user.id, user.email)
        rt = RefreshToken(
            user_id=user.id,
            jti=jti,
            revoked=False,
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRES_DAYS),
        )
        self.db.add(rt)
        await self.db.commit()
        return access, refresh_token, jti

    async def revoke_refresh(self, jti: str) -> None:
        await self.db.execute(update(RefreshToken).where(RefreshToken.jti == jti).values(revoked=True))
        await self.db.commit()

    async def rotate_refresh(self, old_jti: str, user: User) -> tuple[str, str]:
        # Revoke old
        await self.revoke_refresh(old_jti)
        # Issue new
        refresh_token, jti = JWTService.create_refresh_token(user.id, user.email)
        rt = RefreshToken(
            user_id=user.id,
            jti=jti,
            revoked=False,
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRES_DAYS),
        )
        self.db.add(rt)
        await self.db.commit()
        return refresh_token, jti

    async def authenticate(self, email: str, password: str) -> User:
        res = await self.db.execute(select(User).where(User.email == email))
        user = res.scalar_one_or_none()
        if not user or not self.verify_password(password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        return user

    async def get_user_by_id(self, uid: int) -> Optional[User]:
        res = await self.db.execute(select(User).where(User.id == uid))
        return res.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> Optional[User]:
        res = await self.db.execute(select(User).where(User.email == email))
        return res.scalar_one_or_none()

    async def create_email_token(self, user: User, purpose: str) -> EmailToken:
        token = secrets.token_urlsafe(48)
        et = EmailToken(
            user_id=user.id,
            token=token,
            purpose=purpose,
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2 if purpose == "reset" else 48),
        )
        self.db.add(et)
        await self.db.commit()
        return et

    async def consume_email_token(self, token: str, purpose: str) -> User:
        from sqlalchemy import and_
        res = await self.db.execute(select(EmailToken).where(and_(EmailToken.token == token, EmailToken.purpose == purpose)))
        et = res.scalar_one_or_none()
        if not et or et.expires_at < datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")
        user = await self.get_user_by_id(et.user_id)
        await self.db.delete(et)
        await self.db.commit()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return user
