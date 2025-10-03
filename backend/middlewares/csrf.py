from __future__ import annotations
import secrets
from typing import Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from backend.config.settings import settings

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

class CSRFMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable):
        # Ensure a CSRF cookie exists
        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
        if not csrf_cookie:
            csrf_cookie = secrets.token_urlsafe(32)

        if request.method not in SAFE_METHODS and request.url.path.startswith("/api/"):
            header_token = request.headers.get(CSRF_HEADER_NAME)
            if not header_token or header_token != csrf_cookie:
                return Response("CSRF token missing or invalid", status_code=403)

        response: Response = await call_next(request)
        response.set_cookie(
            CSRF_COOKIE_NAME,
            value=csrf_cookie,
            secure=bool(settings.COOKIE_SECURE),
            httponly=False,  # must be readable by frontend JS to echo back in header
            samesite="lax",
            max_age=60*60*24*7,
        )
        return response
