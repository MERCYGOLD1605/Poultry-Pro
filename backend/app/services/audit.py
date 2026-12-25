from __future__ import annotations

import json
import uuid
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.core import AuditLog, FarmSettings, User


def resolve_event_id(event_id: str | None) -> str:
    if event_id and event_id.strip():
        return event_id.strip()
    return str(uuid.uuid4())


def ensure_unique_event(db: Session, model_cls, event_id: str, label: str = "Event") -> None:
    existing = db.query(model_cls.id).filter(model_cls.event_id == event_id).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate {label}: event_id '{event_id}' has already been processed.",
        )


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Any = None,
    user: Optional[User] = None,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details_json=json.dumps(details, default=str) if details is not None else None,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def get_farm_settings(db: Session) -> FarmSettings:
    s = db.query(FarmSettings).order_by(FarmSettings.id.asc()).first()
    if not s:
        s = FarmSettings(farm_name="PoultryPro Farm")
        db.add(s)
        db.flush()
    return s
