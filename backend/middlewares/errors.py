from __future__ import annotations
from typing import Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from fastapi import HTTPException
import traceback

class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable):
        try:
            response: Response = await call_next(request)
            return response
        except HTTPException as he:
            return JSONResponse(
                status_code=he.status_code,
                content={"success": False, "error": {"message": he.detail, "code": he.status_code}},
            )
        except Exception as ex:
            # Log traceback in real app
            print("[ERROR]", traceback.format_exc())
            return JSONResponse(
                status_code=500,
                content={"success": False, "error": {"message": "Internal Server Error", "code": 500}},
            )
