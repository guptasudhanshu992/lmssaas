from __future__ import annotations
from typing import Callable, Optional
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from backend.services.jwt_tokens import JWTService

class AuthContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable):
        request.state.user = None
        auth = request.headers.get("Authorization")
        if auth and auth.startswith("Bearer "):
            token = auth.split(" ", 1)[1]
            try:
                payload = JWTService.decode_token(token)
                request.state.user = payload  # Simple attach; services will validate further
            except Exception:
                request.state.user = None
        response: Response = await call_next(request)
        return response
