from fastapi import APIRouter

from app.api.v1 import (
    admin,
    alerts,
    auth,
    commercial,
    dashboard,
    eggs,
    exports,
    feed,
    hatchery,
    health,
    livestock,
    reports,
    sheds,
    weights,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(dashboard.router)
api_router.include_router(sheds.router)
api_router.include_router(livestock.router)
api_router.include_router(eggs.router)
api_router.include_router(weights.router)
api_router.include_router(feed.router)
api_router.include_router(health.router)
api_router.include_router(hatchery.router)
api_router.include_router(alerts.router)
api_router.include_router(commercial.router)
api_router.include_router(reports.router)
api_router.include_router(exports.router)
