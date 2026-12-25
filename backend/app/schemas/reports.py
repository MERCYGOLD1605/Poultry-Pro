from __future__ import annotations

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel


class DashboardKPIs(BaseModel):
    as_of_date: date
    currency: str
    live_birds: int
    chicks: int
    growers: int
    adults: int
    laying_hens: int
    eligible_hens: int
    eggs_today: int
    eggs_usable_today: int
    eggs_this_month: int
    egg_stock_available: int
    hen_day_production_pct_today: Optional[float]
    avg_recorded_weight_g: Optional[float]
    avg_individual_weight_g: Optional[float]
    avg_flock_sample_weight_g: Optional[float]
    weight_basis_note: str
    feed_stock_total: float
    low_feed_products: int
    active_sickness_events: int
    active_affected_birds: int
    deaths_today: int
    deaths_this_month: int
    revenue_this_month: float
    expenses_this_month: float
    profit_this_month: float
    cash_collected_this_month: float
    receivables_total: float
    open_alerts_count: int
    critical_alerts_count: int
    egg_trend: list[dict[str, Any]]
    finance_trend: list[dict[str, Any]]
    population_by_shed: list[dict[str, Any]]
    population_by_age_class: list[dict[str, Any]]
    feed_balances: list[dict[str, Any]]


class ReportResponse(BaseModel):
    report_type: str
    title: str
    period: Optional[str] = None
    start_date: date
    end_date: date
    generated_at: str
    currency: str
    summary: dict[str, Any]
    columns: list[str]
    rows: list[dict[str, Any]]
    reconciliation: dict[str, Any]
