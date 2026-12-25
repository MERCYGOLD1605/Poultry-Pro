from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.db.base import Base
from app.db import session as db_session
from app import models  # noqa: F401


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure database schema exists (Alembic migrations are also provided for production upgrades)
    db_session.initialize_excel_storage()
    db_session.migrate_user_roles()
    Base.metadata.create_all(bind=db_session.engine)
    db_session.initialize_json_user_storage()
    yield


settings = get_settings()

app = FastAPI(
    title="PoultryPro API",
    description="Poultry Farm Management System REST API — auditable ledgers, egg & bird tracking, feed, health, hatchery, sales, finance, alerts & reporting.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=409,
        content={"detail": "Database integrity conflict: duplicate event or constraint violation."},
    )


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "service": "PoultryPro API", "version": "1.0.0"}


app.include_router(api_router)
