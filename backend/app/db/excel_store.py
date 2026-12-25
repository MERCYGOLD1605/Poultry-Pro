from __future__ import annotations

from contextlib import closing
from datetime import date, datetime, time
from decimal import Decimal
import os
from pathlib import Path
import sqlite3
import tempfile
from threading import RLock
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.role_migration import normalize_legacy_role


_lock = RLock()


def _serialize(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.hex()
    return value


def _deserialize(value: Any, column_type: Any) -> Any:
    if value is None:
        return None

    type_name = column_type.__class__.__name__.lower()
    if "datetime" in type_name:
        return datetime.fromisoformat(str(value)) if value else None
    if type_name == "date":
        return date.fromisoformat(str(value)) if value else None
    if type_name == "time":
        return time.fromisoformat(str(value)) if value else None
    if "boolean" in type_name:
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("1", "true", "yes")
    if "integer" in type_name:
        return int(value)
    if "float" in type_name or "numeric" in type_name:
        return float(value)
    return value


def _apply_column_default(column: Any, value: Any) -> Any:
    if value is not None or column.nullable:
        return value
    if column.default is not None:
        default = column.default.arg
        if callable(default):
            return default()
        return default
    return value


def export_database(engine: Engine, excel_path: Path) -> None:
    """Write all SQLAlchemy tables to a workbook."""
    excel_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = excel_path.with_suffix(".tmp.xlsx")

    with _lock:
        workbook = Workbook()
        workbook.remove(workbook.active)

        with Session(engine) as session:
            for table in Base.metadata.sorted_tables:
                worksheet = workbook.create_sheet(title=table.name[:31])
                columns = list(table.columns)
                worksheet.append([column.name for column in columns])

                rows = session.execute(table.select()).mappings().all()
                for row in rows:
                    worksheet.append([_serialize(row[column.name]) for column in columns])

        workbook.save(temp_path)
        temp_path.replace(excel_path)


def import_database(engine: Engine, excel_path: Path) -> None:
    """Load a workbook into an SQLAlchemy database."""
    if not excel_path.exists():
        raise FileNotFoundError(str(excel_path))

    with _lock:
        workbook = load_workbook(excel_path, read_only=True, data_only=True)
        try:
            session = Session(engine)
            try:
                for table in Base.metadata.sorted_tables:
                    if table.name[:31] not in workbook.sheetnames:
                        continue

                    worksheet = workbook[table.name[:31]]
                    headers = [cell.value for cell in next(worksheet.iter_rows(min_row=1, max_row=1))]
                    if not headers:
                        continue

                    valid_headers = [header for header in headers if header in table.c]
                    for values in worksheet.iter_rows(min_row=2, values_only=True):
                        if not any(value is not None for value in values):
                            continue
                        payload = {}
                        for header, value in zip(headers, values):
                            if header not in valid_headers:
                                continue
                            column = table.c[header]
                            payload[header] = _apply_column_default(
                                column,
                                _deserialize(value, column.type),
                            )
                        if table.name == "users" and "role" in payload:
                            payload["role"] = normalize_legacy_role(payload["role"])
                        if payload:
                            session.execute(table.insert().values(**payload))
            finally:
                workbook.close()
            session.commit()
        finally:
            if 'session' in locals():
                session.close()
            if workbook is not None:
                workbook.close()


def migrate_sqlite_database(sqlite_path: Path, excel_path: Path) -> None:
    """One-time migration from the legacy SQLite database to Excel."""
    if not sqlite_path.exists():
        return

    source = create_engine(
        f"sqlite:///{sqlite_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    try:
        inspector = inspect(source)
        if not inspector.get_table_names():
            return

        target = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(bind=target)
        copy_database(source, target)
        export_database(target, excel_path)
    finally:
        source.dispose()


def copy_database(source: Engine, target: Engine) -> None:
    """Copy all table rows between SQLAlchemy engines."""
    with Session(source) as source_session, Session(target) as target_session:
        for table in Base.metadata.sorted_tables:
            rows = source_session.execute(table.select()).mappings().all()
            if rows:
                payloads = [dict(row) for row in rows]
                if table.name == "users":
                    for payload in payloads:
                        payload["role"] = normalize_legacy_role(payload["role"])
                target_session.execute(
                    table.insert(),
                    payloads,
                )
        target_session.commit()


def restore_sqlite_from_excel(
    excel_path: Path,
    sqlite_path: Path,
    backup_dir: Path,
) -> Path | None:
    """Safely replace SQLite from the complete Excel workbook and return its backup path."""
    import app.models  # noqa: F401

    if not excel_path.exists():
        raise FileNotFoundError(f"Excel workbook not found: {excel_path}")

    excel_path = excel_path.resolve()
    sqlite_path = sqlite_path.resolve()
    backup_dir = backup_dir.resolve()
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    backup_dir.mkdir(parents=True, exist_ok=True)

    with _lock:
        workbook = load_workbook(excel_path, read_only=True, data_only=True)
        try:
            missing = [
                table.name[:31]
                for table in Base.metadata.sorted_tables
                if table.name[:31] not in workbook.sheetnames
            ]
            if missing:
                raise ValueError(f"Workbook is missing database tables: {', '.join(missing)}")
            row_counts = {}
            for table in Base.metadata.sorted_tables:
                worksheet = workbook[table.name[:31]]
                row_counts[table.name] = sum(
                    1
                    for row in worksheet.iter_rows(min_row=2, values_only=True)
                    if any(value is not None for value in row)
                )
        finally:
            workbook.close()

        temp_handle, temp_name = tempfile.mkstemp(
            prefix=f"{sqlite_path.stem}_restore_",
            suffix=".db",
            dir=sqlite_path.parent,
        )
        os.close(temp_handle)
        staging_path = Path(temp_name)
        staging_engine = create_engine(
            f"sqlite:///{staging_path.as_posix()}",
            connect_args={"check_same_thread": False, "timeout": 30},
            future=True,
        )
        backup_path = None
        replaced_target = False

        try:
            Base.metadata.create_all(bind=staging_engine)
            import_database(staging_engine, excel_path)

            with Session(staging_engine) as session:
                for table in Base.metadata.sorted_tables:
                    actual_count = session.scalar(select(func.count()).select_from(table))
                    if actual_count != row_counts[table.name]:
                        raise RuntimeError(
                            f"Migration row count mismatch for {table.name}: "
                            f"{actual_count} != {row_counts[table.name]}"
                        )

            staging_engine.dispose()
            with closing(sqlite3.connect(str(staging_path))) as staged_db:
                integrity = staged_db.execute("PRAGMA integrity_check").fetchone()
                foreign_key_errors = staged_db.execute("PRAGMA foreign_key_check").fetchall()
                if not integrity or integrity[0] != "ok":
                    raise RuntimeError("Staged SQLite database failed its integrity check.")
                if foreign_key_errors:
                    raise RuntimeError("Staged SQLite database contains foreign key violations.")
                staged_db.execute("PRAGMA journal_mode=DELETE")

            if sqlite_path.exists():
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                backup_path = backup_dir / f"poultrypro_backup_{timestamp}_pre_excel_migration.db"
                with closing(sqlite3.connect(str(sqlite_path))) as source_db:
                    with closing(sqlite3.connect(str(backup_path))) as backup_db:
                        source_db.backup(backup_db)
                    source_db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

            for suffix in ("-wal", "-shm"):
                sidecar = Path(f"{sqlite_path}{suffix}")
                if sidecar.exists():
                    sidecar.unlink()

            os.replace(staging_path, sqlite_path)
            replaced_target = True

            with closing(sqlite3.connect(str(sqlite_path))) as restored_db:
                integrity = restored_db.execute("PRAGMA integrity_check").fetchone()
                if not integrity or integrity[0] != "ok":
                    raise RuntimeError("Restored SQLite database failed its integrity check.")
        except Exception:
            staging_engine.dispose()
            if replaced_target and backup_path and backup_path.exists():
                with closing(sqlite3.connect(str(backup_path))) as backup_db:
                    with closing(sqlite3.connect(str(sqlite_path))) as restored_db:
                        backup_db.backup(restored_db)
            raise
        finally:
            staging_engine.dispose()
            for temp_file in (
                staging_path,
                Path(f"{staging_path}-wal"),
                Path(f"{staging_path}-shm"),
            ):
                if temp_file.exists():
                    temp_file.unlink()

        return backup_path
