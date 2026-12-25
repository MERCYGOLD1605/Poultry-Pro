from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import setup_and_login


def test_feed_nonnegative_and_alerts_and_hatchery(test_env):
    client, _, _, _ = test_env
    admin_h, worker_h = setup_and_login(client)
    today = date.today().isoformat()

    # Create shed + flock + feed product
    s1 = client.post("/api/v1/sheds", headers=admin_h, json={"name": "Brooder", "code": "BR", "capacity": 500}).json()
    flock = client.post(
        "/api/v1/flocks",
        headers=admin_h,
        json={"code": "F-FEED", "name": "Starter Flock", "primary_shed_id": s1["id"], "initial_quantity": 50, "entry_date": today},
    ).json()

    prod = client.post(
        "/api/v1/feed/products",
        headers=admin_h,
        json={
            "name": "Layer Mash",
            "category": "layer",
            "unit": "kg",
            "reorder_threshold": 40.0,
            "unit_cost_default": 0.5,
        },
    ).json()

    # Purchase 100 kg and link to expense (no double counting)
    fp = client.post(
        "/api/v1/feed/ledger",
        headers=worker_h,
        json={
            "event_id": "feed-buy-100",
            "event_date": today,
            "feed_product_id": prod["id"],
            "event_type": "purchase",
            "quantity": 100,
            "unit_cost": 0.5,
            "record_expense": True,
        },
    )
    assert fp.status_code == 201, fp.text

    # Consume 70 kg -> 30 kg left (<= 40 threshold -> triggers low_feed alert!)
    fc = client.post(
        "/api/v1/feed/ledger",
        headers=worker_h,
        json={
            "event_date": today,
            "feed_product_id": prod["id"],
            "event_type": "consumption",
            "quantity": 70,
            "flock_id": flock["id"],
        },
    )
    assert fc.status_code == 201, fc.text

    # Try to consume 35 kg -> blocked (prevents negative feed balance)
    fbad = client.post(
        "/api/v1/feed/ledger",
        headers=worker_h,
        json={
            "event_date": today,
            "feed_product_id": prod["id"],
            "event_type": "consumption",
            "quantity": 35,
        },
    )
    assert fbad.status_code == 400

    # Linked feed expense appears exactly once in finance summary
    fin = client.get("/api/v1/finance/summary", headers=admin_h).json()
    assert fin["recorded_expenses"] == 50.0

    # Schedule a vaccination due tomorrow -> triggers vaccine_due alert
    vax = client.post(
        "/api/v1/vaccinations",
        headers=worker_h,
        json={
            "flock_id": flock["id"],
            "vaccine_name": "Newcastle Booster",
            "scheduled_date": (date.today() + timedelta(days=1)).isoformat(),
        },
    )
    assert vax.status_code == 201, vax.text

    alerts = client.get("/api/v1/alerts", headers=admin_h).json()
    types = {a["alert_type"] for a in alerts}
    assert "low_feed" in types
    assert "vaccine_due" in types

    # Hatchery: opening eggs -> incubate 20 -> hatch 18 (2 culled) -> adds 16 live chicks
    client.post(
        "/api/v1/eggs/inventory/adjust",
        headers=admin_h,
        json={"event_date": today, "event_type": "opening", "quantity": 30},
    )
    hb = client.post(
        "/api/v1/hatchery/batches",
        headers=worker_h,
        json={
            "batch_code": "HB-001",
            "set_date": today,
            "expected_hatch_date": (date.today() + timedelta(days=21)).isoformat(),
            "eggs_set": 20,
            "deduct_from_egg_stock": True,
        },
    )
    assert hb.status_code == 201, hb.text
    assert client.get("/api/v1/eggs/inventory/summary", headers=worker_h).json()["available_eggs"] == 10

    hc = client.post(
        f"/api/v1/hatchery/batches/{hb.json()['id']}/complete",
        headers=worker_h,
        json={
            "actual_hatch_date": today,
            "fertile_eggs": 19,
            "hatched_chicks": 18,
            "unhatched_eggs": 2,
            "culled_chicks": 2,
            "destination_shed_id": s1["id"],
        },
    )
    assert hc.status_code == 200, hc.text
    # Initial 50 + 16 surviving chicks = 66 live birds!
    assert client.get("/api/v1/dashboard", headers=admin_h).json()["live_birds"] == 66
