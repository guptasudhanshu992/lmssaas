from __future__ import annotations
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, EmailStr, Field
from typing import Optional

class Role(str, Enum):
    ADMIN = "admin"
    USER = "user"
    MODERATOR = "moderator"

class Subscription(str, Enum):
    FREE = "free"
    PREMIUM = "premium"
    ENTERPRISE = "enterprise"

# Pydantic schemas
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserPublic(BaseModel):
    id: int
    email: EmailStr
    role: Role
    subscription: Subscription
    is_verified: bool

class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class RefreshTokenRequest(BaseModel):
    refresh_token: Optional[str] = None

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=256)

class VerifyEmailRequest(BaseModel):
    token: str

# JWT payloads
class AccessTokenPayload(BaseModel):
    sub: str
    uid: int
    role: Role
    subscription: Subscription
    exp: int
    type: str = "access"

class RefreshTokenPayload(BaseModel):
    sub: str
    uid: int
    jti: str
    exp: int
    type: str = "refresh"
