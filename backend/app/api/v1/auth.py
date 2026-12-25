from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models.core import FarmSettings, User
from app.schemas.auth import (
    AuthStatusResponse,
    LoginRequest,
    SetupRequest,
    TokenResponse,
    UserOut,
)
from app.services.audit import log_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/status", response_model=AuthStatusResponse)
def auth_status(db: Session = Depends(get_db)):
    user_exists = db.query(User.id).first() is not None
    settings = db.query(FarmSettings).order_by(FarmSettings.id.asc()).first()
    return AuthStatusResponse(
        initialized=user_exists,
        farm_name=settings.farm_name if settings else None,
    )


@router.post("/setup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def first_run_setup(payload: SetupRequest, request: Request, db: Session = Depends(get_db)):
    """Initializes the farm and creates the first administrator account. Locked once any user exists."""
    if db.query(User.id).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="System is already initialized. Please sign in or ask an administrator to create an account.",
        )

    settings = db.query(FarmSettings).order_by(FarmSettings.id.asc()).first()
    if not settings:
        settings = FarmSettings(
            farm_name=payload.farm_name.strip(),
            location=payload.location.strip(),
            currency=payload.currency.strip().upper(),
        )
        db.add(settings)
    else:
        settings.farm_name = payload.farm_name.strip()
        settings.location = payload.location.strip()
        settings.currency = payload.currency.strip().upper()

    admin = User(
        username=payload.admin_username.strip().lower(),
        email=payload.admin_email.strip().lower(),
        full_name=payload.admin_full_name.strip(),
        role="admin",
        password_hash=hash_password(payload.admin_password),
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(admin)
    db.flush()

    log_audit(
        db,
        action="system.setup",
        entity_type="farm",
        entity_id=settings.id,
        user=admin,
        details={"farm_name": settings.farm_name, "admin_username": admin.username},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(admin)

    token = create_access_token(subject=str(admin.id), role=admin.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(admin))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ident = payload.username.strip().lower()
    user = (
        db.query(User)
        .filter(or_(User.username == ident, User.email == ident))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        log_audit(
            db,
            action="auth.login_failed",
            entity_type="user",
            entity_id=ident,
            details={"reason": "invalid_credentials"},
            ip_address=get_client_ip(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account has been deactivated.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=str(user.id), role=user.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    log_audit(
        db,
        action="auth.logout",
        entity_type="user",
        entity_id=user.id,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Signed out successfully."}


@router.get("/me", response_model=UserOut)
def read_me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)
