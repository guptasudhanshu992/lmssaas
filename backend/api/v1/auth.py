from fastapi import APIRouter, Depends, Request, Response, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.db import get_db
from backend.services.auth import AuthService
from backend.services.jwt_tokens import JWTService
from backend.models.auth import UserCreate, UserLogin, TokenResponse, ForgotPasswordRequest, ResetPasswordRequest, VerifyEmailRequest, Role, Subscription
from backend.models.sql_models import User, RefreshToken
from backend.tasks.email import send_email_async
from starlette.background import BackgroundTask
from backend.config.settings import settings
from backend.services.oauth import get_oauth
import re
import unicodedata

router = APIRouter()

REFRESH_COOKIE = "refresh_token"

def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        max_age=60*60*24*7,
        path="/api/v1/auth"
    )

def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")

def _sanitize_email(value: str) -> str:
    """Normalize and strictly validate email; reject suspicious SQL-like patterns."""
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail="Invalid email")
    email = unicodedata.normalize('NFKC', value).strip()
    # No control chars
    if any(ord(c) < 32 for c in email):
        raise HTTPException(status_code=400, detail="Invalid email")
    # Basic format (EmailStr also validates, but we double-check after normalization)
    if not re.fullmatch(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", email):
        raise HTTPException(status_code=400, detail="Invalid email format")
    # Reject common SQLi metacharacters/patterns in email context
    lowered = email.lower()
    for pat in ("--", "/*", "*/", ";", " xp_"):
        if pat in lowered:
            raise HTTPException(status_code=400, detail="Invalid email")
    # Reasonable max length
    if len(email) > 320:
        raise HTTPException(status_code=400, detail="Email too long")
    return email

def _sanitize_password(value: str) -> str:
    """Normalize and strip control characters; do not remove special characters used in passwords."""
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail="Invalid password")
    pw = unicodedata.normalize('NFKC', value)
    # remove NULL and control chars (keep printable)
    pw = ''.join(ch for ch in pw if 32 <= ord(ch) <= 126)
    if len(pw) < 8:
        raise HTTPException(status_code=400, detail="Password too short")
    if len(pw) > 1024:
        raise HTTPException(status_code=400, detail="Password too long")
    return pw

@router.post("/signup", response_model=dict)
async def signup(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    # Clean inputs to mitigate injection and malformed data
    clean_email = _sanitize_email(payload.email)
    clean_password = _sanitize_password(payload.password)
    svc = AuthService(db)
    user = await svc.register_user(clean_email, clean_password)
    et = await svc.create_email_token(user, "verify")
    # Send email async (background in real app)
    verify_link = f"/api/v1/auth/verify-email?token={et.token}"
    task = BackgroundTask(send_email_async, user.email, "Verify your email", f"Click to verify: {verify_link}")
    return JSONResponse({"message": "Signup successful. Please verify your email."}, background=task)

@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, response: Response, db: AsyncSession = Depends(get_db)):
    # Clean inputs to mitigate injection and malformed data
    clean_email = _sanitize_email(payload.email)
    clean_password = _sanitize_password(payload.password)
    svc = AuthService(db)
    user = await svc.authenticate(clean_email, clean_password)
    access, refresh, jti = await svc.create_tokens_for_user(user)
    set_refresh_cookie(response, refresh)
    return TokenResponse(access_token=access)

@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    cookie = request.cookies.get(REFRESH_COOKIE)
    if not cookie:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")
    try:
        payload = JWTService.decode_token(cookie)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    uid = int(payload.get("uid"))
    jti = payload.get("jti")

    # Validate jti not revoked/expired
    res = await db.execute(select(RefreshToken).where(RefreshToken.jti == jti, RefreshToken.user_id == uid, RefreshToken.revoked == False))
    rt = res.scalar_one_or_none()
    if not rt:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token revoked")
    # Load user
    svc = AuthService(db)
    user = await svc.get_user_by_id(uid)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    # Rotate refresh
    new_refresh, new_jti = await svc.rotate_refresh(jti, user)
    set_refresh_cookie(response, new_refresh)
    # New access
    access = JWTService.create_access_token(user.id, user.email, user.role.value, user.subscription.value)
    return TokenResponse(access_token=access)

@router.post("/logout", response_model=dict)
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    cookie = request.cookies.get(REFRESH_COOKIE)
    if cookie:
        try:
            payload = JWTService.decode_token(cookie)
            jti = payload.get("jti")
            svc = AuthService(db)
            await svc.revoke_refresh(jti)
        except Exception:
            pass
    clear_refresh_cookie(response)
    return {"message": "Logged out"}

@router.post("/forgot-password", response_model=dict)
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    user = await svc.get_user_by_email(payload.email)
    if user:
        et = await svc.create_email_token(user, "reset")
        link = f"/reset-password?token={et.token}"
        task = BackgroundTask(send_email_async, user.email, "Reset your password", f"Reset link: {link}")
        return JSONResponse({"message": "If the email exists, a reset link has been sent."}, background=task)
    return {"message": "If the email exists, a reset link has been sent."}

@router.post("/reset-password", response_model=dict)
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    user = await svc.consume_email_token(payload.token, "reset")
    user.password_hash = svc.hash_password(payload.new_password)
    await db.commit()
    return {"message": "Password updated"}

@router.get("/verify-email", response_model=dict)
async def verify_email(token: str, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    user = await svc.consume_email_token(token, "verify")
    user.is_verified = True
    await db.commit()
    return {"message": "Email verified"}

# Role and subscription protected examples
def require_role(*roles: Role):
    def dep(request: Request):
        user = getattr(request.state, 'user', None)
        if not user or user.get('type') != 'access' or user.get('role') not in [r.value for r in roles]:
            raise HTTPException(status_code=403, detail='Forbidden')
    return dep

def require_subscription(*tiers: Subscription):
    def dep(request: Request):
        user = getattr(request.state, 'user', None)
        if not user or user.get('type') != 'access' or user.get('subscription') not in [t.value for t in tiers]:
            raise HTTPException(status_code=403, detail='Subscription required')
    return dep

@router.get('/me')
async def me(request: Request):
    u = getattr(request.state, 'user', None)
    if not u:
        raise HTTPException(status_code=401, detail='Unauthorized')
    return {"user": u}

@router.get('/admin-only', dependencies=[Depends(require_role(Role.ADMIN))])
async def admin_only():
    return {"ok": True}

@router.get('/premium-only', dependencies=[Depends(require_subscription(Subscription.PREMIUM, Subscription.ENTERPRISE))])
async def premium_only():
    return {"ok": True}

# --- Social OAuth stubs (implement with OAuth provider SDK or authlib) ---
@router.get('/oauth/{provider}/login')
async def oauth_login(request: Request, provider: str):
    oauth = get_oauth()
    if provider not in oauth:
        raise HTTPException(status_code=404, detail='Provider not configured')
    redirect_uri = request.url_for('oauth_callback', provider=provider)
    return await oauth[provider].authorize_redirect(request, str(redirect_uri))

@router.get('/oauth/{provider}/callback')
async def oauth_callback(provider: str, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    oauth = get_oauth()
    if provider not in oauth:
        raise HTTPException(status_code=404, detail='Provider not configured')
    token = await oauth[provider].authorize_access_token(request)
    # Fetch user info based on provider
    if provider == 'google':
        userinfo = token.get('userinfo')
        if not userinfo:
            userinfo = await oauth.google.parse_id_token(request, token)
        email = userinfo.get('email')
    elif provider == 'github':
        resp = await oauth.github.get('user/emails', token=token)
        emails = resp.json()
        primary = next((e['email'] for e in emails if e.get('primary')), None)
        email = primary or (emails[0]['email'] if emails else None)
    elif provider == 'facebook':
        resp = await oauth.facebook.get('me?fields=id,name,email', token=token)
        email = resp.json().get('email')
    elif provider == 'linkedin':
        resp_email = await oauth.linkedin.get('v2/emailAddress?q=members&projection=(elements*(handle~))', token=token)
        elements = resp_email.json().get('elements', [])
        email = elements[0].get('handle~', {}).get('emailAddress') if elements else None
    else:
        email = None
    if not email:
        raise HTTPException(status_code=400, detail='Email not provided by provider')

    svc = AuthService(db)
    user = await svc.get_user_by_email(email)
    if not user:
        # Create verified user
        # Generate random password
        import secrets
        user = await svc.register_user(email, secrets.token_urlsafe(16))
        user.is_verified = True
        await db.commit()
    access, refresh, jti = await svc.create_tokens_for_user(user)
    set_refresh_cookie(response, refresh)
    return TokenResponse(access_token=access)
