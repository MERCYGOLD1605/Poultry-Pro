from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import setup_and_login


def test_population_500_minus_10_minus_20_equals_470_and_shed_transfer(test_env):
    client, _, _, _ = test_env
    admin_h, worker_h = setup_and_login(client)
    today = date.today().isoformat()

    s1 = client.post(
        "/api/v1/sheds",
        headers=admin_h,
        json={"name": "Shed Alpha", "code": "SA", "capacity": 600},
    ).json()
    s2 = client.post(
        "/api/v1/sheds",
        headers=admin_h,
        json={"name": "Shed Beta", "code": "SB", "capacity": 300},
    ).json()

    # Acceptance Criterion 2: Register 500 live birds, 10 deaths, sell 20 -> 470 live birds
    flock = client.post(
        "/api/v1/flocks",
        headers=worker_h,
        json={
            "event_id": "flock-init-500",
            "code": "FLK-01",
            "name": "Layer Flock 1",
            "primary_shed_id": s1["id"],
            "hatch_date": (date.today() - timedelta(days=200)).isoformat(),
            "sex": "female",
            "source": "opening",
            "initial_quantity": 500,
            "entry_date": today,
        },
    )
    assert flock.status_code == 201, flock.text
    fid = flock.json()["id"]

    # Record 10 deaths (via mortality module -> atomic population ledger)
    m = client.post(
        "/api/v1/mortality",
        headers=worker_h,
        json={
            "event_id": "mort-10",
            "event_date": today,
            "flock_id": fid,
            "shed_id": s1["id"],
            "quantity": 10,
            "cause": "heat_stress",
        },
    )
    assert m.status_code == 201, m.text

    # Duplicate event_id must be rejected (idempotency)
    m_dup = client.post(
        "/api/v1/mortality",
        headers=worker_h,
        json={
            "event_id": "mort-10",
            "event_date": today,
            "flock_id": fid,
            "shed_id": s1["id"],
            "quantity": 10,
            "cause": "heat_stress",
        },
    )
    assert m_dup.status_code == 409

    # Sell 20 birds
    sale = client.post(
        "/api/v1/sales",
        headers=worker_h,
        json={
            "event_id": "sale-birds-20",
            "sale_date": today,
            "sale_type": "birds",
            "flock_id": fid,
            "shed_id": s1["id"],
            "quantity": 20,
            "unit_price": 12.50,
            "initial_payment_amount": 250.00,
        },
    )
    assert sale.status_code == 201, sale.text

    d = client.get("/api/v1/dashboard", headers=admin_h).json()
    assert d["live_birds"] == 470
    assert d["deaths_today"] == 10
    # Never equate adult hens with laying hens before LayingStatusEvent is recorded!
    assert d["adults"] == 470
    assert d["laying_hens"] == 0

    # Acceptance Criterion 3: Shed transfer changes shed balances but NOT farm-wide total
    tr = client.post(
        "/api/v1/population-ledger/transfer",
        headers=worker_h,
        json={
            "event_id": "xfer-100",
            "event_date": today,
            "flock_id": fid,
            "from_shed_id": s1["id"],
            "to_shed_id": s2["id"],
            "quantity": 100,
        },
    )
    assert tr.status_code == 201, tr.text

    sheds = {s["id"]: s for s in client.get("/api/v1/sheds", headers=admin_h).json()}
    assert sheds[s1["id"]]["current_occupancy"] == 370
    assert sheds[s2["id"]]["current_occupancy"] == 100
    d2 = client.get("/api/v1/dashboard", headers=admin_h).json()
    assert d2["live_birds"] == 470

    # Acceptance Criterion 6: Cannot transfer/sell more birds than present in shed
    over_sell = client.post(
        "/api/v1/sales",
        headers=worker_h,
        json={
            "sale_date": today,
            "sale_type": "birds",
            "flock_id": fid,
            "shed_id": s2["id"],
            "quantity": 150,
            "unit_price": 10.0,
        },
    )
    assert over_sell.status_code == 400


def test_eggs_reconciliation_hen_day_na_and_weights_separation(test_env):
    client, _, _, _ = test_env
    admin_h, worker_h = setup_and_login(client)
    today = date.today().isoformat()

    s1 = client.post("/api/v1/sheds", headers=admin_h, json={"name": "Lay House", "code": "LH", "capacity": 200}).json()
    flock = client.post(
        "/api/v1/flocks",
        headers=admin_h,
        json={
            "code": "LAY-1",
            "name": "Golden Layers",
            "primary_shed_id": s1["id"],
            "hatch_date": (date.today() - timedelta(days=220)).isoformat(),
            "sex": "female",
            "initial_quantity": 100,
            "entry_date": today,
        },
    ).json()

    # Mismatched quality total rejected (Acceptance Criterion 4)
    bad_col = client.post(
        "/api/v1/eggs/collections",
        headers=worker_h,
        json={
            "collection_date": today,
            "flock_id": flock["id"],
            "shed_id": s1["id"],
            "morning_qty": 30,
            "afternoon_qty": 20,
            "evening_qty": 10,
            "good_qty": 50,
            "rejected_qty": 5,  # 55 != 60
        },
    )
    assert bad_col.status_code == 422

    # Valid collection BEFORE setting laying hens -> hen-day % MUST be None (N/A)
    good_col = client.post(
        "/api/v1/eggs/collections",
        headers=worker_h,
        json={
            "event_id": "egg-day-1",
            "collection_date": today,
            "flock_id": flock["id"],
            "shed_id": s1["id"],
            "morning_qty": 30,
            "afternoon_qty": 20,
            "evening_qty": 10,
            "good_qty": 50,
            "small_qty": 4,
            "cracked_qty": 2,
            "dirty_qty": 0,
            "rejected_qty": 4,  # 56 usable + 4 rejected = 60 total
        },
    )
    assert good_col.status_code == 201, good_col.text
    assert good_col.json()["total_qty"] == 60
    assert good_col.json()["usable_qty"] == 56
    assert good_col.json()["hen_day_pct"] is None

    # Set explicit laying status: 80 eligible, 75 laying (NOT 100!)
    ls = client.post(
        "/api/v1/laying-status",
        headers=admin_h,
        json={
            "flock_id": flock["id"],
            "effective_date": today,
            "eligible_hens": 80,
            "laying_hens": 75,
            "status": "laying",
        },
    )
    assert ls.status_code == 201, ls.text

    cols = client.get("/api/v1/eggs/collections", headers=worker_h).json()
    assert cols[0]["laying_hens_on_date"] == 75
    assert cols[0]["hen_day_pct"] == 80.0  # 60 / 75 * 100

    # Available stock is 56 (rejected 4 NOT sellable!)
    inv = client.get("/api/v1/eggs/inventory/summary", headers=worker_h).json()
    assert inv["available_eggs"] == 56
    assert inv["total_collected_rejected"] == 4

    # Selling 57 eggs must fail
    over_egg_sale = client.post(
        "/api/v1/sales",
        headers=worker_h,
        json={
            "sale_date": today,
            "sale_type": "eggs",
            "quantity": 57,
            "unit_price": 0.30,
        },
    )
    assert over_egg_sale.status_code == 400

    # Weights: Acceptance Criterion 5 (absent -> None; flock sample kept separate from individual)
    ws0 = client.get("/api/v1/weights/summary", headers=worker_h).json()
    assert ws0["avg_individual_weight_g"] is None
    assert ws0["avg_flock_sample_weight_g"] is None

    client.post(
        "/api/v1/weights",
        headers=worker_h,
        json={
            "recorded_date": today,
            "record_type": "flock_sample",
            "flock_id": flock["id"],
            "weight_value": 1.85,
            "unit": "kg",
            "sample_size": 10,
        },
    )
    ws1 = client.get("/api/v1/weights/summary", headers=worker_h).json()
    assert ws1["avg_individual_weight_g"] is None
    assert ws1["avg_flock_sample_weight_g"] == 1850.0
    assert "not individual" in ws1["weight_basis_note"].lower()
