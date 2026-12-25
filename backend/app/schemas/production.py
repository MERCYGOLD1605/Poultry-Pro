from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EggCollectionCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    collection_date: date
    flock_id: int
    shed_id: int
    morning_qty: int = Field(default=0, ge=0)
    afternoon_qty: int = Field(default=0, ge=0)
    evening_qty: int = Field(default=0, ge=0)
    good_qty: int = Field(default=0, ge=0)
    small_qty: int = Field(default=0, ge=0)
    cracked_qty: int = Field(default=0, ge=0)
    dirty_qty: int = Field(default=0, ge=0)
    rejected_qty: int = Field(default=0, ge=0)
    notes: str = ""

    @model_validator(mode="after")
    def validate_totals(self):
        shift_total = self.morning_qty + self.afternoon_qty + self.evening_qty
        quality_total = (
            self.good_qty
            + self.small_qty
            + self.cracked_qty
            + self.dirty_qty
            + self.rejected_qty
        )
        if shift_total <= 0:
            raise ValueError("Total eggs collected must be greater than zero")
        if shift_total != quality_total:
            raise ValueError(
                f"Quality breakdown total ({quality_total}) must equal shift collection total ({shift_total})"
            )
        return self


class EggCollectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    collection_date: date
    flock_id: int
    flock_name: Optional[str] = None
    shed_id: int
    shed_name: Optional[str] = None
    morning_qty: int
    afternoon_qty: int
    evening_qty: int
    total_qty: int
    good_qty: int
    small_qty: int
    cracked_qty: int
    dirty_qty: int
    rejected_qty: int
    usable_qty: int
    laying_hens_on_date: int = 0
    hen_day_pct: Optional[float] = None
    notes: str
    created_at: datetime


class EggInventoryAdjustmentCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    event_date: date
    event_type: Literal["opening", "adjustment_in", "adjustment_out", "spoilage", "breakage", "other_removal"]
    quantity: int = Field(..., ge=1)
    flock_id: Optional[int] = None
    notes: str = ""


class EggInventoryLedgerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    event_date: date
    event_type: str
    quantity: int
    quantity_delta: int
    flock_id: Optional[int]
    flock_name: Optional[str] = None
    reference_type: Optional[str]
    reference_id: Optional[str]
    notes: str
    created_at: datetime


class EggInventorySummary(BaseModel):
    available_eggs: int
    total_collected_usable: int
    total_collected_rejected: int
    total_opening: int
    total_positive_adjustments: int
    total_sold: int
    total_hatchery_set: int
    total_other_removals: int


class WeightRecordCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    recorded_date: date
    record_type: Literal["individual", "flock_sample"]
    flock_id: Optional[int] = None
    bird_id: Optional[int] = None
    shed_id: Optional[int] = None
    weight_value: float = Field(..., gt=0)
    unit: Literal["g", "kg"] = "g"
    sample_size: int = Field(default=1, ge=1)
    notes: str = ""

    @model_validator(mode="after")
    def validate_record_type(self):
        if self.record_type == "individual":
            if not self.bird_id:
                raise ValueError("bird_id is required for individual weight measurements")
            if self.sample_size != 1:
                raise ValueError("sample_size must be 1 for individual bird measurements")
        else:
            if not self.flock_id:
                raise ValueError("flock_id is required for flock sample average records")
        return self


class WeightRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    recorded_date: date
    record_type: str
    flock_id: Optional[int]
    flock_name: Optional[str] = None
    bird_id: Optional[int]
    bird_tag: Optional[str] = None
    shed_id: Optional[int]
    weight_value: float
    unit: str
    weight_grams: float
    sample_size: int
    notes: str
    created_at: datetime
