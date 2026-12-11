"""Modular FastAPI routers for the STRIKE//OS web application."""
from .fusion import router as fusion_router
from .health import router as health_router
from .matches import router as matches_router
from .optimization import router as optimization_router
from .oracle import router as oracle_router
from .portal import router as portal_router

ALL_ROUTERS = (
    health_router,
    matches_router,
    optimization_router,
    portal_router,
    oracle_router,
    fusion_router,
)

__all__ = [
    "ALL_ROUTERS",
    "fusion_router",
    "health_router",
    "matches_router",
    "optimization_router",
    "oracle_router",
    "portal_router",
]
