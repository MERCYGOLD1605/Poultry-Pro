from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import Session, Session as OrmSession, sessionmaker
from pathlib import Path

from app.core.config import get_settings
from app.db.base import Base
from app.db.role_migration import migrate_legacy_user_roles

settings = get_settings()
runtime_excel_engine: Engine | None = None


def excel_path() -> Path:
    p = Path(settings.excel_storage_path)
    if not p.is_absolute():
        p = Path(__file__).resolve().parents[2] / p
    return p


def users_json_path() -> Path:
    p = Path(settings.json_user_storage_path)
    if not p.is_absolute():
        p = Path(__file__).resolve().parents[2] / p
    return p


def initialize_excel_storage() -> None:
    """Use Excel as the system of record and an in-memory SQL database as runtime cache."""
    global engine, SessionLocal, settings, runtime_excel_engine
    settings = get_settings()
    if not settings.excel_storage_enabled:
        return

    import app.models  # noqa: F401

    legacy_db = Path(__file__).resolve().parents[2] / "poultrypro.db"
    workbook = excel_path()

    from app.db.excel_store import export_database, import_database, migrate_sqlite_database

    engine.dispose()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    runtime_excel_engine = engine
    SessionLocal.configure(bind=engine)

    if workbook.exists():
        Base.metadata.create_all(bind=engine)
        import_database(engine, workbook)
    elif legacy_db.exists():
        migrate_sqlite_database(legacy_db, workbook)
        Base.metadata.create_all(bind=engine)
        import_database(engine, workbook)
    else:
        Base.metadata.create_all(bind=engine)
        export_database(engine, workbook)

    if settings.json_user_storage_enabled:
        from app.db.json_store import export_users_json, import_users_json
        with SessionLocal() as db:
            import_users_json(db, users_json_path())
            export_users_json(db, users_json_path())


def initialize_json_user_storage() -> None:
    """Keep the requested user profile JSON mirror aligned with the database."""
    current_settings = get_settings()
    if not current_settings.json_user_storage_enabled:
        return

    from app.db.json_store import export_users_json, import_users_json

    with SessionLocal() as db:
        import_users_json(db, users_json_path())
        export_users_json(db, users_json_path())


def migrate_user_roles() -> None:
    migrate_legacy_user_roles(engine)


connect_args = (
    {"check_same_thread": False, "timeout": 30}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)


@event.listens_for(Engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, connection_record):
    url = str(dbapi_connection.__class__.__module__)
    if "sqlite" in url:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


@event.listens_for(OrmSession, "after_commit")
def _sync_external_stores_after_commit(session: OrmSession) -> None:
    current_settings = get_settings()
    bound = session.get_bind()
    if not isinstance(bound, Engine):
        return
    if current_settings.excel_storage_enabled and bound is runtime_excel_engine:
        from app.db.excel_store import export_database
        export_database(bound, excel_path())
    if current_settings.json_user_storage_enabled and bound in (engine, runtime_excel_engine):
        from app.db.json_store import export_users_json
        with Session(bind=bound) as export_session:
            export_users_json(export_session, users_json_path())


def rebind_engine(new_url: str) -> None:
    """Allows tests or restore operations to reset the database engine cleanly."""
    global engine
    engine.dispose()
    new_connect_args = (
        {"check_same_thread": False, "timeout": 30} if new_url.startswith("sqlite") else {}
    )
    engine = create_engine(new_url, connect_args=new_connect_args, pool_pre_ping=True, future=True)
    SessionLocal.configure(bind=engine)
