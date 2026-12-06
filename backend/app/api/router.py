"""Top-level API router aggregating modular route groups."""

from fastapi import APIRouter

from app.api.benchmarks import router as benchmarks_router
from app.api.cache import router as cache_router
from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.api.semantic import router as semantic_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(chat_router)
api_router.include_router(semantic_router)
api_router.include_router(cache_router)
api_router.include_router(benchmarks_router)
