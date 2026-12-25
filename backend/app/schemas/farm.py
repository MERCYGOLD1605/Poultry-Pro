from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FarmSettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    farm_name: str
    location: str
    currency: str
    timezone: str
    chick_max_days: int
    grower_max_days: int
    vaccine_alert_days: int
    mortality_alert_pct: float
    mortality_alert_count: int
    egg_decline_alert_pct: float
    poor_growth_decline_pct: float
    phone: str
    notes: str
    updated_at: datetime


class FarmSettingsUpdate(BaseModel):
    farm_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    location: Optional[str] = Field(default=None, max_length=255)
    currency: Optional[str] = Field(default=None, min_length=1, max_length=10)
    timezone: Optional[str] = Field(default=None, min_length=1, max_length=64)
    chick_max_days: Optional[int] = Field(default=None, ge=1, le=200)
    grower_max_days: Optional[int] = Field(default=None, ge=2, le=500)
    vaccine_alert_days: Optional[int] = Field(default=None, ge=0, le=90)
    mortality_alert_pct: Optional[float] = Field(default=None, ge=0, le=100)
    mortality_alert_count: Optional[int] = Field(default=None, ge=1, le=10000)
    egg_decline_alert_pct: Optional[float] = Field(default=None, ge=0, le=100)
    poor_growth_decline_pct: Optional[float] = Field(default=None, ge=0, le=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_thresholds(self):
        if self.chick_max_days is not None and self.grower_max_days is not None:
            if self.grower_max_days <= self.chick_max_days:
                raise ValueError("grower_max_days must be greater than chick_max_days")
        return self


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    user_id: Optional[int]
    username: str
    action: str
    entity_type: str
    entity_id: Optional[str]
    details_json: Optional[str]
    ip_address: Optional[str]


class BackupInfo(BaseModel):
    filename: str
    size_bytes: int
    created_at: datetime


class BreedCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    purpose: str = Field(default="layer", max_length=40)
    description: str = ""


class BreedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    purpose: str
    description: str
    created_at: datetime


class ShedCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    code: str = Field(..., min_length=1, max_length=30)
    shed_type: str = Field(default="general", max_length=40)
    capacity: int = Field(..., ge=1, le=1000000)
    notes: str = ""
    is_active: bool = True


class ShedUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    code: Optional[str] = Field(default=None, min_length=1, max_length=30)
    shed_type: Optional[str] = Field(default=None, max_length=40)
    capacity: Optional[int] = Field(default=None, ge=1, le=1000000)
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class ShedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    shed_type: str
    capacity: int
    notes: str
    is_active: bool
    current_occupancy: int = 0
    available_capacity: int = 0
    utilization_pct: float = 0.0
    created_at: datetime
