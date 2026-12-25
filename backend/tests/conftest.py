from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.deps import get_db
from app.db.base import Base
from app.main import app
from app import models  # noqa: F401
import app.db.session as db_session


@pytest.fixture()
def test_env(monkeypatch):
    tmp = tempfile.TemporaryDirectory()
    tmp_path = Path(tmp.name)
    db_file = tmp_path / "test_poultrypro.db"
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-pytest-only-1234567890")
    monkeypatch.setenv("BACKUP_DIR", str(backup_dir))
    monkeypatch.setenv("EXCEL_STORAGE_ENABLED", "false")
    monkeypatch.setenv("JSON_USER_STORAGE_ENABLED", "false")
    get_settings.cache_clear()

    eng = create_engine(db_url, connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(eng, "connect")
    def _pragmas(dbapi_connection, connection_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    Base.metadata.create_all(bind=eng)

    orig_engine = db_session.engine
    db_session.engine = eng
    import app.api.v1.admin as admin_api
    orig_admin_engine = admin_api.engine
    admin_api.engine = eng

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client, TestingSession, db_file, backup_dir

    app.dependency_overrides.clear()
    admin_api.engine = orig_admin_engine
    db_session.engine = orig_engine
    eng.dispose()
    get_settings.cache_clear()
    tmp.cleanup()


def setup_and_login(client: TestClient):
    r = client.post(
        "/api/v1/auth/setup",
        json={
            "farm_name": "Test Greenfield Farm",
            "location": "Iowa",
            "currency": "USD",
            "admin_username": "owner",
            "admin_email": "owner@example.com",
            "admin_full_name": "Farm Owner",
            "admin_password": "StrongPassword123!",
        },
    )
    assert r.status_code == 201, r.text
    admin_token = r.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Create a standard user account and login
    rw = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "username": "user1",
            "email": "user1@example.com",
            "full_name": "Daily User",
            "role": "user",
            "password": "StandardUserPassword123!",
        },
    )
    assert rw.status_code == 201, rw.text
    rl = client.post(
        "/api/v1/auth/login",
        json={"username": "user1", "password": "StandardUserPassword123!"},
    )
    assert rl.status_code == 200, rl.text
    user_headers = {"Authorization": f"Bearer {rl.json()['access_token']}"}
    return admin_headers, user_headers
