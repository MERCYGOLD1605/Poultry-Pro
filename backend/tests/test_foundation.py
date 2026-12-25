from __future__ import annotations

from tests.conftest import setup_and_login


def test_health_and_uninitialized_state(test_env):
    client, _, _, _ = test_env
    rh = client.get("/health")
    assert rh.status_code == 200
    assert rh.json()["status"] == "ok"

    rs = client.get("/api/v1/auth/status")
    assert rs.status_code == 200
    assert rs.json()["initialized"] is False

    # Protected endpoint blocked when unauthenticated
    assert client.get("/api/v1/dashboard").status_code == 401


def test_zero_initial_data_and_setup_lock(test_env):
    client, _, _, _ = test_env
    admin_h, _ = setup_and_login(client)

    # Re-running setup must be blocked
    r2 = client.post(
        "/api/v1/auth/setup",
        json={
            "farm_name": "Hacker Farm",
            "admin_username": "hacker",
            "admin_email": "hacker@example.com",
            "admin_full_name": "Bad Actor",
            "admin_password": "Password123!",
        },
    )
    assert r2.status_code == 403

    # Acceptance Criterion 1: A new farm starts with zero values and no fabricated data
    d = client.get("/api/v1/dashboard", headers=admin_h).json()
    assert d["live_birds"] == 0
    assert d["chicks"] == 0
    assert d["growers"] == 0
    assert d["adults"] == 0
    assert d["laying_hens"] == 0
    assert d["eggs_today"] == 0
    assert d["eggs_this_month"] == 0
    assert d["egg_stock_available"] == 0
    assert d["hen_day_production_pct_today"] is None
    assert d["avg_recorded_weight_g"] is None
    assert d["feed_stock_total"] == 0
    assert d["deaths_today"] == 0
    assert d["revenue_this_month"] == 0
    assert d["expenses_this_month"] == 0
    assert d["profit_this_month"] == 0
    assert d["cash_collected_this_month"] == 0


def test_rbac_blocks_user_from_admin_operations(test_env):
    client, _, _, _ = test_env
    admin_h, worker_h = setup_and_login(client)

    # Standard users are restricted from administrator-only operations.
    assert client.get("/api/v1/admin/users", headers=worker_h).status_code == 403
    assert client.put("/api/v1/admin/settings", headers=worker_h, json={"farm_name": "Hijack"}).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=worker_h).status_code == 403
    assert client.post("/api/v1/admin/backups", headers=worker_h).status_code == 403
    assert client.get("/api/v1/expenses", headers=worker_h).status_code == 403
    assert client.get("/api/v1/finance/summary", headers=worker_h).status_code == 403
    assert client.get("/api/v1/reports/summary", headers=worker_h).status_code == 403

    # Admin can access all of them
    assert client.get("/api/v1/admin/users", headers=admin_h).status_code == 200
    assert client.get("/api/v1/admin/audit-logs", headers=admin_h).status_code == 200
    user_logs_response = client.get(
        "/api/v1/admin/audit-logs?limit=500&entity_type=user",
        headers=admin_h,
    )
    assert user_logs_response.status_code == 200
    user_logs = user_logs_response.json()
    assert any(log["action"] == "auth.login" for log in user_logs)
    assert any(log["action"] == "user.create" for log in user_logs)
    assert all("ip_address" in log for log in user_logs)
    rb = client.post("/api/v1/admin/backups", headers=admin_h)
    assert rb.status_code == 201
    filename = rb.json()["filename"]
    assert client.get(f"/api/v1/admin/backups/{filename}", headers=admin_h).status_code == 200
    assert client.get("/api/v1/admin/backups/../../secret.db", headers=admin_h).status_code in (400, 404)
    assert client.get("/api/v1/admin/settings", headers=worker_h).status_code == 200


def test_user_role_replaces_worker_role(test_env):
    client, _, _, _ = test_env
    admin_headers, _ = setup_and_login(client)

    created = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "username": "standard1",
            "email": "standard1@example.com",
            "full_name": "Standard User",
            "password": "UserPassword123!",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "user"

    obsolete_role = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "username": "obsolete1",
            "email": "obsolete1@example.com",
            "full_name": "Obsolete Role",
            "role": "worker",
            "password": "UserPassword123!",
        },
    )
    assert obsolete_role.status_code == 422


def test_invalid_login_and_logout(test_env):
    client, _, _, _ = test_env
    admin_h, _ = setup_and_login(client)

    bad = client.post("/api/v1/auth/login", json={"username": "owner", "password": "wrong"})
    assert bad.status_code == 401

    lo = client.post("/api/v1/auth/logout", headers=admin_h)
    assert lo.status_code == 200
