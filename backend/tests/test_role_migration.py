from __future__ import annotations

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError

from app.db.role_migration import migrate_legacy_user_roles


def test_sqlite_role_migration_preserves_user_and_references(tmp_path):
    database = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{database}", future=True)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TABLE users (
                id INTEGER NOT NULL PRIMARY KEY,
                username VARCHAR(64) NOT NULL,
                email VARCHAR(255) NOT NULL,
                full_name VARCHAR(150) NOT NULL,
                role VARCHAR(20) NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                is_active BOOLEAN NOT NULL,
                last_login_at DATETIME,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                CONSTRAINT ck_users_role
                    CHECK (role IN ('admin', 'manager', 'worker'))
            )
            """
        )
        connection.exec_driver_sql(
            "CREATE UNIQUE INDEX ix_users_username ON users (username)"
        )
        connection.exec_driver_sql("CREATE TABLE audit_logs (user_id INTEGER REFERENCES users(id))")
        connection.exec_driver_sql(
            """
            INSERT INTO users VALUES (
                7, 'legacy', 'legacy@example.com', 'Legacy User', 'worker',
                'hash', 1, NULL, '2026-01-01', '2026-01-01'
            )
            """
        )
        connection.exec_driver_sql("INSERT INTO audit_logs (user_id) VALUES (7)")

    migrate_legacy_user_roles(engine)

    with engine.connect() as connection:
        user = connection.execute(
            text("SELECT id, username, role FROM users WHERE id = 7")
        ).one()
        assert tuple(user) == (7, "legacy", "user")
        assert connection.execute(
            text("SELECT user_id FROM audit_logs")
        ).scalar_one() == 7
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        with pytest.raises(IntegrityError):
            connection.execute(text("UPDATE users SET role = 'worker' WHERE id = 7"))

    engine.dispose()
