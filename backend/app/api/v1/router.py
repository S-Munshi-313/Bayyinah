from fastapi import APIRouter

from app.api.v1 import advisory_sync, collections, connectors, intelligence, investigations, sources
from app.api.v1.health import router as health_router

api_router = APIRouter()

api_router.include_router(health_router, tags=["Health"])
api_router.include_router(connectors.router)
api_router.include_router(sources.router)
api_router.include_router(collections.router)
api_router.include_router(intelligence.router)
api_router.include_router(advisory_sync.router)
api_router.include_router(investigations.router)
api_router.include_router(investigations.setup_router)
