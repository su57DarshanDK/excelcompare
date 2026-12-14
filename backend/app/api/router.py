"""Top-level API router mounted under /api."""

from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.stateless import router as stateless_router
from app.api.routes.workspaces import router as workspaces_router

api_router = APIRouter(prefix="/api")
api_router.include_router(health_router)
api_router.include_router(stateless_router)
api_router.include_router(workspaces_router)
