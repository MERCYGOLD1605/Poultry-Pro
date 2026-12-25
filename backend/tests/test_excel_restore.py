from __future__ import annotations

import sqlite3

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app import models  # noqa: F401
from app.db.base import Base
from app.db.excel_store import export_database, restore_sqlite_from_excel
from app.models.core import FarmSettings


def test_restore_sqlite_from_excel_preserves_data_and_backups_target(tmp_path):
    source_engine = create_engine(f"sqlite:///{(tmp_path / 'source.db').as_posix()}")
    Base.metadata.create_all(bind=source_engine)
    with Session(source_engine) as session:
        session.add(FarmSettings(farm_name="Workbook Farm"))
        session.commit()

    workbook = tmp_path / "source.xlsx"
    export_database(source_engine, workbook)
    source_engine.dispose()

    target_path = tmp_path / "poultrypro.db"
    target_engine = create_engine(f"sqlite:///{target_path.as_posix()}")
    Base.metadata.create_all(bind=target_engine)
    with Session(target_engine) as session:
        session.add(FarmSettings(farm_name="Existing SQLite Farm"))
        session.commit()
    target_engine.dispose()

    backup_path = restore_sqlite_from_excel(workbook, target_path, tmp_path / "backups")

    assert backup_path is not None
    assert backup_path.exists()
    restored_engine = create_engine(f"sqlite:///{target_path.as_posix()}")
    try:
        with Session(restored_engine) as session:
            farm = session.scalar(select(FarmSettings))
            assert farm is not None
            assert farm.farm_name == "Workbook Farm"
        with sqlite3.connect(target_path) as connection:
            assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        restored_engine.dispose()
