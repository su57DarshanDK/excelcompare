"""Vercel Python Serverless ASGI entry point forwarding /api/* to FastAPI."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI  # noqa: E402
from app.main import app as _fastapi_app  # noqa: E402


class _VercelApiPrefixMiddleware:
    """Normalize incoming serverless scope paths so /api/* always reaches api_router."""

    def __init__(self, app_inner) -> None:
        self.app = app_inner

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") in {"http", "websocket"}:
            path = scope.get("path", "")
            if path and path != "/api" and not path.startswith("/api/"):
                normalized = dict(scope)
                normalized["path"] = f"/api{path if path.startswith('/') else '/' + path}"
                scope = normalized
        await self.app(scope, receive, send)


if not getattr(_fastapi_app, "_vercel_prefix_registered", False):
    _fastapi_app.middleware_stack = None
    _fastapi_app.add_middleware(_VercelApiPrefixMiddleware)
    _fastapi_app.middleware_stack = _fastapi_app.build_middleware_stack()
    _fastapi_app._vercel_prefix_registered = True  # type: ignore[attr-defined]

app: FastAPI = _fastapi_app
