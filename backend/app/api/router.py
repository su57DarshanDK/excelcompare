"""Top-level API router mounted under /api."""

from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.history import router as history_router
from app.api.routes.workspaces import router as workspaces_router

api_router = APIRouter(prefix="/api")
api_router.include_router(health_router)
api_router.include_router(history_router)
api_router.include_router(workspaces_router)
