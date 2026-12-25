from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
SECRET_FILE = BACKEND_DIR / ".jwt_secret"


def _load_or_create_secret(env_secret: str | None, env_mode: str) -> str:
    if env_secret and len(env_secret.strip()) >= 16:
        return env_secret.strip()
    if env_mode.lower() == "production":
        raise RuntimeError(
            "SECRET_KEY environment variable must be set (min 16 chars) in production mode."
        )
    if SECRET_FILE.exists():
        stored = SECRET_FILE.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored
    generated = secrets.token_hex(32)
    try:
        SECRET_FILE.write_text(generated, encoding="utf-8")
    except OSError:
        pass
    return generated


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    poultrypro_env: str = "development"
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'poultrypro.db').as_posix()}"
    secret_key: str = ""
    access_token_expire_minutes: int = 720
    algorithm: str = "HS256"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    backup_dir: str = str(BACKEND_DIR / "backups")
    excel_storage_path: str = str(BACKEND_DIR / "poultrypro.xlsx")
    excel_storage_enabled: bool = False
    json_user_storage_path: str = str(BACKEND_DIR / "users.json")
    json_user_storage_enabled: bool = True

    @property
    def resolved_secret_key(self) -> str:
        return _load_or_create_secret(self.secret_key or os.getenv("SECRET_KEY"), self.poultrypro_env)

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def backup_path(self) -> Path:
        p = Path(self.backup_dir)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
