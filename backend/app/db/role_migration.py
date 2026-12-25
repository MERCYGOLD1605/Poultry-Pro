from __future__ import annotations

from sqlalchemy import Engine, inspect, text


def normalize_legacy_role(role: str) -> str:
    return "user" if role == "worker" else role


def migrate_legacy_user_roles(engine: Engine) -> None:
    if not inspect(engine).has_table("users"):
        return

    if engine.dialect.name == "sqlite":
        _migrate_sqlite_user_roles(engine)
    elif engine.dialect.name == "postgresql":
        _migrate_postgresql_user_roles(engine)
    else:
        raise RuntimeError(f"Role migration is not supported for {engine.dialect.name}.")


def _migrate_sqlite_user_roles(engine: Engine) -> None:
    with engine.connect() as connection:
        table_sql = connection.execute(
            text("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'users'")
        ).scalar_one()
        indexes = connection.execute(
            text(
                "SELECT sql FROM sqlite_master "
                "WHERE type = 'index' AND tbl_name = 'users' AND sql IS NOT NULL"
            )
        ).scalars().all()
        connection.commit()

        if "'worker'" not in table_sql:
            with connection.begin():
                connection.execute(
                    text("UPDATE users SET role = 'user' WHERE role = 'worker'")
                )
            return

        connection.exec_driver_sql("PRAGMA foreign_keys = OFF")
        connection.commit()
        try:
            with connection.begin():
                connection.exec_driver_sql(
                    """
                    CREATE TABLE users__role_migration (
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
                            CHECK (role IN ('admin', 'manager', 'user'))
                    )
                    """
                )
                connection.exec_driver_sql(
                    """
                    INSERT INTO users__role_migration (
                        id, username, email, full_name, role, password_hash,
                        is_active, last_login_at, created_at, updated_at
                    )
                    SELECT
                        id, username, email, full_name,
                        CASE WHEN role = 'worker' THEN 'user' ELSE role END,
                        password_hash, is_active, last_login_at, created_at, updated_at
                    FROM users
                    """
                )
                connection.exec_driver_sql("DROP TABLE users")
                connection.exec_driver_sql(
                    "ALTER TABLE users__role_migration RENAME TO users"
                )
                for index_sql in indexes:
                    connection.exec_driver_sql(index_sql)
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys = ON")
            connection.commit()

        violations = connection.exec_driver_sql("PRAGMA foreign_key_check").all()
        if violations:
            raise RuntimeError(f"User role migration left foreign-key violations: {violations}")


def _migrate_postgresql_user_roles(engine: Engine) -> None:
    constraints = inspect(engine).get_check_constraints("users")
    role_constraint = next(
        (constraint for constraint in constraints if constraint.get("name") == "ck_users_role"),
        None,
    )
    role_check = (role_constraint or {}).get("sqltext", "")
    if "'worker'" not in role_check and "'user'" in role_check:
        return

    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_role"))
        connection.execute(text("UPDATE users SET role = 'user' WHERE role = 'worker'"))
        connection.execute(
            text(
                "ALTER TABLE users ADD CONSTRAINT ck_users_role "
                "CHECK (role IN ('admin', 'manager', 'user'))"
            )
        )
