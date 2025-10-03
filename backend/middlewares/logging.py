from __future__ import annotations
import time
import json
import logging
from typing import Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("app.access")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(message)s')  # emit raw JSON string
    handler.setFormatter(formatter)
    logger.addHandler(handler)

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable):
        start = time.perf_counter()
        response: Response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        log = {
            "ts": time.strftime('%Y-%m-%dT%H:%M:%S%z'),
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": round(duration_ms, 1),
            "client_ip": request.client.host if request.client else None,
            "user_agent": request.headers.get('user-agent'),
            "referer": request.headers.get('referer')
        }
        logger.info(json.dumps(log, separators=(',', ':')))
        return response
