from __future__ import annotations

from datetime import date
from io import BytesIO

from openpyxl import load_workbook
from tests.conftest import setup_and_login


def test_finance_revenue_vs_profit_vs_cash_and_exports(test_env):
    client, _, _, _ = test_env
    admin_h, worker_h = setup_and_login(client)
    today = date.today().isoformat()

    # Seed 200 opening usable eggs
    client.post(
        "/api/v1/eggs/inventory/adjust",
        headers=admin_h,
        json={"event_date": today, "event_type": "opening", "quantity": 200},
    )
    cust = client.post(
        "/api/v1/customers",
        headers=worker_h,
        json={"name": "Fresh Mart", "phone": "555-0100"},
    ).json()

    # Sell 100 eggs @ $0.50 = $50.00, partial payment $20.00
    sale = client.post(
        "/api/v1/sales",
        headers=worker_h,
        json={
            "sale_date": today,
            "customer_id": cust["id"],
            "sale_type": "eggs",
            "quantity": 100,
            "unit_price": 0.50,
            "initial_payment_amount": 20.00,
            "payment_method": "bank_transfer",
        },
    )
    assert sale.status_code == 201, sale.text
    assert sale.json()["payment_status"] == "partial"
    assert sale.json()["balance_due"] == 30.0

    # Record $15.00 expense
    client.post(
        "/api/v1/expenses",
        headers=admin_h,
        json={
            "expense_date": today,
            "category": "utilities",
            "description": "Barn electricity",
            "amount": 15.00,
        },
    )

    # Check BRD §6 distinction:
    # Revenue = 50.00, Expenses = 15.00, Operating Profit = 35.00, Cash Collected = 20.00, Receivables = 30.00
    fin = client.get("/api/v1/finance/summary", headers=admin_h).json()
    assert fin["recognized_revenue"] == 50.0
    assert fin["recorded_expenses"] == 15.0
    assert fin["operating_profit"] == 35.0
    assert fin["cash_collected"] == 20.0
    assert fin["accounts_receivable"] == 30.0

    # Overpayment blocked
    over_pay = client.post(
        "/api/v1/payments",
        headers=worker_h,
        json={"sale_id": sale.json()["id"], "payment_date": today, "amount": 35.0},
    )
    assert over_pay.status_code == 400

    # Remaining $30 payment completes sale
    pay2 = client.post(
        "/api/v1/payments",
        headers=worker_h,
        json={"sale_id": sale.json()["id"], "payment_date": today, "amount": 30.0, "method": "cash"},
    )
    assert pay2.status_code == 201, pay2.text
    fin2 = client.get("/api/v1/finance/summary", headers=admin_h).json()
    assert fin2["cash_collected"] == 50.0
    assert fin2["accounts_receivable"] == 0.0

    # Reports & Acceptance Criterion 8: CSV, XLSX, PDF exports work and reconcile
    for rtype in ("summary", "population", "eggs", "weights", "feed", "health", "sales", "financial"):
        rr = client.get(f"/api/v1/reports/{rtype}?start_date={today}&end_date={today}", headers=admin_h)
        assert rr.status_code == 200, f"{rtype}: {rr.text}"

    rep_fin = client.get(f"/api/v1/reports/financial?start_date={today}&end_date={today}", headers=admin_h).json()
    assert rep_fin["reconciliation"]["balanced"] is True
    assert rep_fin["summary"]["recognized_revenue"] == 50.0
    assert rep_fin["summary"]["operating_profit"] == 35.0

    csv_r = client.get(f"/api/v1/reports/financial/export?format=csv&start_date={today}&end_date={today}", headers=admin_h)
    assert csv_r.status_code == 200
    assert "text/csv" in csv_r.headers["content-type"]
    assert len(csv_r.content) > 50

    xlsx_r = client.get(f"/api/v1/reports/financial/export?format=xlsx&start_date={today}&end_date={today}", headers=admin_h)
    assert xlsx_r.status_code == 200
    assert "spreadsheetml" in xlsx_r.headers["content-type"]
    assert xlsx_r.content[:2] == b"PK"  # ZIP/XLSX magic header

    pdf_r = client.get(f"/api/v1/reports/financial/export?format=pdf&start_date={today}&end_date={today}", headers=admin_h)
    assert pdf_r.status_code == 200
    assert "application/pdf" in pdf_r.headers["content-type"]
    assert pdf_r.content[:4] == b"%PDF"


def test_full_section_export_contains_related_tables_and_enforces_roles(test_env):
    client, _, _, _ = test_env
    admin_headers, worker_headers = setup_and_login(client)

    livestock_export = client.get("/api/v1/exports/livestock", headers=worker_headers)
    assert livestock_export.status_code == 200
    workbook = load_workbook(BytesIO(livestock_export.content), read_only=True)
    assert {"breeds", "sheds", "flocks", "birds", "population_ledger", "laying_status_events"} <= set(
        workbook.sheetnames
    )
    workbook.close()

    admin_export = client.get("/api/v1/exports/admin", headers=admin_headers)
    assert admin_export.status_code == 200
    workbook = load_workbook(BytesIO(admin_export.content), read_only=True)
    user_headers = [cell.value for cell in workbook["users"][1]]
    assert "Password Hash" not in user_headers
    workbook.close()

    assert client.get("/api/v1/exports/finance", headers=worker_headers).status_code == 403
    assert client.get("/api/v1/exports/reports", headers=worker_headers).status_code == 403


def test_executive_summary_groups_by_week_month_and_year(test_env):
    client, _, _, _ = test_env
    admin_headers, _ = setup_and_login(client)
    start_date = "2026-01-30"
    end_date = "2026-03-02"

    for period, expected_count in (("week", 6), ("month", 3), ("year", 1)):
        response = client.get(
            f"/api/v1/reports/summary?start_date={start_date}&end_date={end_date}&period={period}",
            headers=admin_headers,
        )
        assert response.status_code == 200, response.text
        report = response.json()
        assert report["period"] == period
        assert len(report["rows"]) == expected_count
        assert report["rows"][0]["Start Date"] == start_date
        assert report["rows"][-1]["End Date"] == end_date
        assert report["reconciliation"]["population_balanced"] is True

    csv_report = client.get(
        f"/api/v1/reports/summary/export?format=csv&start_date={start_date}&end_date={end_date}&period=month",
        headers=admin_headers,
    )
    assert csv_report.status_code == 200
    assert "Period" in csv_report.text
    assert "poultrypro_summary_month_" in csv_report.headers["content-disposition"]

    invalid_grouping = client.get(
        f"/api/v1/reports/financial?start_date={start_date}&end_date={end_date}&period=month",
        headers=admin_headers,
    )
    assert invalid_grouping.status_code == 400
