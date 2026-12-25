from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class FeedProductCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(default="layer", max_length=40)
    unit: str = Field(default="kg", max_length=20)
    reorder_threshold: float = Field(default=50.0, ge=0)
    unit_cost_default: float = Field(default=0.0, ge=0)
    supplier: str = Field(default="", max_length=120)
    notes: str = ""
    is_active: bool = True


class FeedProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    category: Optional[str] = Field(default=None, max_length=40)
    unit: Optional[str] = Field(default=None, max_length=20)
    reorder_threshold: Optional[float] = Field(default=None, ge=0)
    unit_cost_default: Optional[float] = Field(default=None, ge=0)
    supplier: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class FeedProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    unit: str
    reorder_threshold: float
    unit_cost_default: float
    supplier: str
    notes: str
    is_active: bool
    on_hand: float = 0.0
    is_low_stock: bool = False
    created_at: datetime


class FeedLedgerCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    event_date: date
    feed_product_id: int
    event_type: Literal["opening", "purchase", "consumption", "wastage", "adjustment_in", "adjustment_out"]
    quantity: float = Field(..., gt=0)
    unit_cost: float = Field(default=0.0, ge=0)
    flock_id: Optional[int] = None
    shed_id: Optional[int] = None
    supplier: str = Field(default="", max_length=120)
    record_expense: bool = False
    payment_method: str = Field(default="cash", max_length=30)
    notes: str = ""


class FeedLedgerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    event_date: date
    feed_product_id: int
    feed_product_name: Optional[str] = None
    unit: Optional[str] = None
    event_type: str
    quantity: float
    quantity_delta: float
    unit_cost: float
    total_cost: float
    flock_id: Optional[int]
    flock_name: Optional[str] = None
    shed_id: Optional[int]
    supplier: str
    notes: str
    created_at: datetime


class HealthEventCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    event_date: date
    event_type: Literal["observation", "illness", "treatment", "recovery"]
    flock_id: int
    bird_id: Optional[int] = None
    shed_id: Optional[int] = None
    symptoms: str = ""
    affected_count: int = Field(default=1, ge=0)
    treatment: str = ""
    medication: str = Field(default="", max_length=200)
    follow_up_date: Optional[date] = None
    status: Literal["active", "resolved"] = "active"
    cost: float = Field(default=0.0, ge=0)
    record_expense: bool = False
    notes: str = ""


class HealthEventUpdate(BaseModel):
    status: Optional[Literal["active", "resolved"]] = None
    treatment: Optional[str] = None
    medication: Optional[str] = Field(default=None, max_length=200)
    follow_up_date: Optional[date] = None
    notes: Optional[str] = None


class HealthEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    event_date: date
    event_type: str
    flock_id: int
    flock_name: Optional[str] = None
    bird_id: Optional[int]
    shed_id: Optional[int]
    symptoms: str
    affected_count: int
    treatment: str
    medication: str
    follow_up_date: Optional[date]
    status: str
    cost: float
    notes: str
    created_at: datetime


class VaccinationCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    flock_id: int
    vaccine_name: str = Field(..., min_length=2, max_length=150)
    scheduled_date: date
    administered_date: Optional[date] = None
    dose: str = Field(default="", max_length=80)
    route: str = Field(default="", max_length=80)
    status: Literal["scheduled", "completed", "missed", "cancelled"] = "scheduled"
    administered_by: str = Field(default="", max_length=120)
    follow_up_date: Optional[date] = None
    notes: str = ""


class VaccinationUpdate(BaseModel):
    administered_date: Optional[date] = None
    status: Optional[Literal["scheduled", "completed", "missed", "cancelled"]] = None
    administered_by: Optional[str] = Field(default=None, max_length=120)
    follow_up_date: Optional[date] = None
    notes: Optional[str] = None


class VaccinationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    flock_id: int
    flock_name: Optional[str] = None
    vaccine_name: str
    scheduled_date: date
    administered_date: Optional[date]
    dose: str
    route: str
    status: str
    administered_by: str
    follow_up_date: Optional[date]
    notes: str
    created_at: datetime


class MortalityCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    event_date: date
    flock_id: int
    bird_id: Optional[int] = None
    shed_id: int
    quantity: int = Field(..., ge=1)
    cause: str = Field(default="unknown", max_length=60)
    cause_details: str = ""


class MortalityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    event_date: date
    flock_id: int
    flock_name: Optional[str] = None
    bird_id: Optional[int]
    bird_tag: Optional[str] = None
    shed_id: int
    shed_name: Optional[str] = None
    quantity: int
    cause: str
    cause_details: str
    ledger_id: Optional[int]
    created_at: datetime


class HatcheryBatchCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    batch_code: str = Field(..., min_length=1, max_length=60)
    set_date: date
    expected_hatch_date: date
    source_flock_id: Optional[int] = None
    breed_id: Optional[int] = None
    eggs_set: int = Field(..., ge=1)
    deduct_from_egg_stock: bool = True
    notes: str = ""


class HatcheryOutcomeCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    actual_hatch_date: date
    fertile_eggs: int = Field(default=0, ge=0)
    hatched_chicks: int = Field(..., ge=0)
    unhatched_eggs: int = Field(default=0, ge=0)
    culled_chicks: int = Field(default=0, ge=0)
    destination_shed_id: Optional[int] = None
    destination_flock_id: Optional[int] = None
    new_flock_code: Optional[str] = Field(default=None, max_length=50)
    new_flock_name: Optional[str] = Field(default=None, max_length=120)
    notes: str = ""


class HatcheryBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    batch_code: str
    set_date: date
    expected_hatch_date: date
    actual_hatch_date: Optional[date]
    source_flock_id: Optional[int]
    source_flock_name: Optional[str] = None
    breed_id: Optional[int]
    eggs_set: int
    deduct_from_egg_stock: bool
    fertile_eggs: int
    hatched_chicks: int
    unhatched_eggs: int
    culled_chicks: int
    hatch_rate_pct: Optional[float] = None
    status: str
    destination_shed_id: Optional[int]
    destination_flock_id: Optional[int]
    notes: str
    created_at: datetime


class AlertItem(BaseModel):
    alert_key: str
    alert_type: Literal["low_feed", "vaccine_due", "unusual_mortality", "poor_growth", "egg_decline"]
    severity: Literal["info", "warning", "critical"]
    title: str
    message: str
    entity_type: str
    entity_id: Optional[int] = None
    metric_value: Optional[float] = None
    threshold_value: Optional[float] = None
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None


class AlertAcknowledgeRequest(BaseModel):
    note: str = Field(default="", max_length=500)
