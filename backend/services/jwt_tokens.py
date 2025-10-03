from __future__ import annotations
from datetime import datetime, timedelta, timezone
from jose import jwt
import uuid
from backend.config.settings import settings
from backend.models.auth import AccessTokenPayload, RefreshTokenPayload

class JWTService:
    @staticmethod
    def create_access_token(uid: int, sub: str, role: str, subscription: str) -> str:
        exp = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRES_MINUTES)
        payload = AccessTokenPayload(
            sub=sub,
            uid=uid,
            role=role,  # type: ignore
            subscription=subscription,  # type: ignore
            exp=int(exp.timestamp()),
        ).model_dump()
        return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALG)

    @staticmethod
    def create_refresh_token(uid: int, sub: str) -> tuple[str, str]:
        jti = str(uuid.uuid4())
        exp = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRES_DAYS)
        payload = RefreshTokenPayload(
            sub=sub,
            uid=uid,
            jti=jti,
            exp=int(exp.timestamp()),
        ).model_dump()
        token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALG)
        return token, jti

    @staticmethod
    def decode_token(token: str) -> dict:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALG])
