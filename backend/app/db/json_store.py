from __future__ import annotations

import json
from pathlib import Path
from threading import RLock
from typing import Iterable

from sqlalchemy.orm import Session

from app.models.core import User
from app.db.role_migration import normalize_legacy_role


_lock = RLock()


def _datetime(value) -> str | None:
    return value.isoformat() if value is not None else None


def export_users_json(db: Session, json_path: Path) -> None:
    """Atomically write user account details to JSON."""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    users = db.query(User).order_by(User.id.asc()).all()
    payload = [
        {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "is_active": user.is_active,
            "password_hash": user.password_hash,
            "last_login_at": _datetime(user.last_login_at),
            "created_at": _datetime(user.created_at),
            "updated_at": _datetime(user.updated_at),
        }
        for user in users
    ]

    temp_path = json_path.with_suffix(".tmp.json")
    with _lock:
        temp_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        temp_path.replace(json_path)


def import_users_json(db: Session, json_path: Path) -> int:
    """Import user records only when the database has no users."""
    if not json_path.exists() or db.query(User.id).first() is not None:
        return 0

    with _lock:
        payload = json.loads(json_path.read_text(encoding="utf-8"))

    imported = 0
    for item in payload:
        if not isinstance(item, dict):
            continue
        required = ("username", "email", "full_name", "role", "password_hash")
        if not all(key in item for key in required):
            continue

        user = User(
            id=int(item["id"]) if item.get("id") is not None else None,
            username=str(item["username"]),
            email=str(item["email"]),
            full_name=str(item["full_name"]),
            role=normalize_legacy_role(str(item["role"])),
            password_hash=str(item["password_hash"]),
            is_active=bool(item.get("is_active", True)),
        )
        db.add(user)
        imported += 1

    if imported:
        db.commit()
    return imported
