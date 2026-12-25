from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_client_ip, get_db, require_roles
from app.core.security import hash_password
from app.db.session import engine
from app.models.core import AuditLog, User
from app.schemas.auth import UserCreate, UserOut, UserUpdate
from app.schemas.farm import AuditLogOut, BackupInfo, FarmSettingsOut, FarmSettingsUpdate
from app.services.audit import get_farm_settings, log_audit

router = APIRouter(prefix="/admin", tags=["Administration"])

SAFE_BACKUP_NAME = re.compile(r"^poultrypro_backup_[0-9]{8}_[0-9]{6}(?:_[a-zA-Z0-9_-]+)?\.db$")


def _sqlite_db_path() -> Path:
    url = str(engine.url)
    if not url.startswith("sqlite"):
        raise HTTPException(
            status_code=400,
            detail="File-based backup/restore endpoint is for SQLite deployments. For PostgreSQL, use pg_dump/pg_restore.",
        )
    raw_path = url.replace("sqlite:///", "", 1)
    p = Path(raw_path)
    if not p.is_absolute():
        p = Path.cwd() / p
    return p.resolve()


@router.get("/settings", response_model=FarmSettingsOut)
def read_settings(
    user: User = Depends(require_roles("admin", "manager", "worker")),
    db: Session = Depends(get_db),
):
    return FarmSettingsOut.model_validate(get_farm_settings(db))


@router.put("/settings", response_model=FarmSettingsOut)
def update_settings(
    payload: FarmSettingsUpdate,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    s = get_farm_settings(db)
    data = payload.model_dump(exclude_unset=True)
    new_chick = data.get("chick_max_days", s.chick_max_days)
    new_grower = data.get("grower_max_days", s.grower_max_days)
    if new_grower <= new_chick:
        raise HTTPException(status_code=422, detail="grower_max_days must be greater than chick_max_days.")
    for k, v in data.items():
        setattr(s, k, v.upper() if k == "currency" and isinstance(v, str) else v)
    log_audit(
        db,
        action="settings.update",
        entity_type="farm_settings",
        entity_id=s.id,
        user=user,
        details=data,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(s)
    return FarmSettingsOut.model_validate(s)


@router.get("/users", response_model=list[UserOut])
def list_users(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.created_at.asc()).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    uname = payload.username.strip().lower()
    email = payload.email.strip().lower()
    if db.query(User).filter(or_(User.username == uname, User.email == email)).first():
        raise HTTPException(status_code=409, detail="Username or email already exists.")
    u = User(
        username=uname,
        email=email,
        full_name=payload.full_name.strip(),
        role=payload.role,
        password_hash=hash_password(payload.password),
        is_active=payload.is_active,
    )
    db.add(u)
    db.flush()
    log_audit(
        db,
        action="user.create",
        entity_type="user",
        entity_id=u.id,
        user=admin,
        details={"username": uname, "role": payload.role},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(u)
    return UserOut.model_validate(u)


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    request: Request,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found.")
    data = payload.model_dump(exclude_unset=True)
    if u.id == admin.id and data.get("is_active") is False:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own admin account.")
    if u.id == admin.id and data.get("role") and data["role"] != "admin":
        raise HTTPException(status_code=400, detail="You cannot remove your own admin role.")

    if "email" in data and data["email"]:
        email = data["email"].strip().lower()
        clash = db.query(User).filter(User.email == email, User.id != u.id).first()
        if clash:
            raise HTTPException(status_code=409, detail="Email is already in use.")
        u.email = email
    if "full_name" in data and data["full_name"]:
        u.full_name = data["full_name"].strip()
    if "role" in data and data["role"]:
        u.role = data["role"]
    if "is_active" in data and data["is_active"] is not None:
        u.is_active = data["is_active"]
    if "new_password" in data and data["new_password"]:
        u.password_hash = hash_password(data["new_password"])

    safe_details = {k: v for k, v in data.items() if k != "new_password"}
    if "new_password" in data:
        safe_details["password_reset"] = True
    log_audit(
        db,
        action="user.update",
        entity_type="user",
        entity_id=u.id,
        user=admin,
        details=safe_details,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(u)
    return UserOut.model_validate(u)


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    action: str | None = None,
    entity_type: str | None = None,
    admin: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    logs = q.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).limit(limit).all()
    return [AuditLogOut.model_validate(l) for l in logs]


@router.get("/backups", response_model=list[BackupInfo])
def list_backups(admin: User = Depends(require_roles("admin"))):
    bdir = get_settings().backup_path
    items: list[BackupInfo] = []
    for p in sorted(bdir.glob("*.db"), key=lambda x: x.stat().st_mtime, reverse=True):
        st = p.stat()
        items.append(
            BackupInfo(
                filename=p.name,
                size_bytes=st.st_size,
                created_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc),
            )
        )
    return items


@router.post("/backups", response_model=BackupInfo, status_code=status.HTTP_201_CREATED)
def create_backup(
    request: Request,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    src_path = _sqlite_db_path()
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="Database file not found.")
    bdir = get_settings().backup_path
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"poultrypro_backup_{ts}.db"
    dest = bdir / filename
    counter = 1
    while dest.exists():
        filename = f"poultrypro_backup_{ts}_{counter}.db"
        dest = bdir / filename
        counter += 1

    src_conn = sqlite3.connect(str(src_path))
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    st = dest.stat()
    log_audit(
        db,
        action="backup.create",
        entity_type="backup",
        entity_id=filename,
        user=admin,
        details={"size_bytes": st.st_size},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return BackupInfo(
        filename=filename,
        size_bytes=st.st_size,
        created_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc),
    )


@router.get("/backups/{filename}")
def download_backup(
    filename: str,
    admin: User = Depends(require_roles("admin")),
):
    if not SAFE_BACKUP_NAME.match(filename):
        raise HTTPException(status_code=400, detail="Invalid backup filename.")
    path = (get_settings().backup_path / filename).resolve()
    if not path.exists() or path.parent != get_settings().backup_path.resolve():
        raise HTTPException(status_code=404, detail="Backup file not found.")
    return FileResponse(path, media_type="application/octet-stream", filename=filename)


@router.post("/backups/{filename}/restore")
def restore_backup(
    filename: str,
    request: Request,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if not SAFE_BACKUP_NAME.match(filename):
        raise HTTPException(status_code=400, detail="Invalid backup filename.")
    bdir = get_settings().backup_path.resolve()
    backup_path = (bdir / filename).resolve()
    if not backup_path.exists() or backup_path.parent != bdir:
        raise HTTPException(status_code=404, detail="Backup file not found.")

    # Verify backup integrity before restoring
    chk_conn = sqlite3.connect(str(backup_path))
    try:
        res = chk_conn.execute("PRAGMA integrity_check;").fetchone()
        if not res or res[0] != "ok":
            raise HTTPException(status_code=400, detail="Backup failed SQLite integrity check.")
    finally:
        chk_conn.close()

    target = _sqlite_db_path()
    # Save safety snapshot first
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safety = bdir / f"poultrypro_backup_{ts}_pre_restore.db"
    db.close()
    engine.dispose()

    cur_conn = sqlite3.connect(str(target))
    saf_conn = sqlite3.connect(str(safety))
    try:
        cur_conn.backup(saf_conn)
    finally:
        saf_conn.close()
        cur_conn.close()

    src_conn = sqlite3.connect(str(backup_path))
    dst_conn = sqlite3.connect(str(target))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    return {
        "message": f"Restored database from '{filename}'. Pre-restore safety snapshot saved as '{safety.name}'.",
        "safety_backup": safety.name,
    }
