from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

AgeClass = Literal["chick", "grower", "adult"]
SexType = Literal["female", "male", "mixed", "unknown"]
BirdSexType = Literal["female", "male", "unknown"]
FlockStatus = Literal["active", "closed", "sold", "archived"]
PopEventType = Literal[
    "opening",
    "purchase",
    "hatch",
    "transfer_in",
    "transfer_out",
    "death",
    "sale",
    "adjustment_in",
    "adjustment_out",
]
LayingStatus = Literal["not_laying", "starting", "laying", "molting", "retired"]


class FlockCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=120)
    breed_id: Optional[int] = None
    primary_shed_id: int
    hatch_date: Optional[date] = None
    age_class_override: Optional[AgeClass] = None
    sex: SexType = "mixed"
    purpose: str = Field(default="layer", max_length=40)
    source: Literal["opening", "purchase", "hatch"] = "opening"
    initial_quantity: int = Field(default=0, ge=0)
    entry_date: Optional[date] = None
    notes: str = ""


class FlockUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    breed_id: Optional[int] = None
    hatch_date: Optional[date] = None
    age_class_override: Optional[AgeClass] = None
    sex: Optional[SexType] = None
    purpose: Optional[str] = Field(default=None, max_length=40)
    status: Optional[FlockStatus] = None
    notes: Optional[str] = None


class FlockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    breed_id: Optional[int]
    breed_name: Optional[str] = None
    primary_shed_id: Optional[int]
    primary_shed_name: Optional[str] = None
    hatch_date: Optional[date]
    age_class_override: Optional[str]
    current_age_class: str = "adult"
    sex: str
    purpose: str
    source: str
    status: str
    live_birds: int = 0
    eligible_hens: int = 0
    laying_hens: int = 0
    laying_status: str = "not_laying"
    shed_breakdown: list[dict] = Field(default_factory=list)
    notes: str
    created_at: datetime


class BirdCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    tag_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(default="", max_length=100)
    flock_id: Optional[int] = None
    breed_id: Optional[int] = None
    shed_id: int
    hatch_date: Optional[date] = None
    age_class_override: Optional[AgeClass] = None
    sex: BirdSexType = "unknown"
    source: Literal["opening", "purchase", "hatch"] = "opening"
    entry_date: Optional[date] = None
    notes: str = ""


class BirdOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tag_id: str
    name: str
    flock_id: Optional[int]
    flock_name: Optional[str] = None
    breed_id: Optional[int]
    breed_name: Optional[str] = None
    shed_id: Optional[int]
    shed_name: Optional[str] = None
    hatch_date: Optional[date]
    current_age_class: str = "adult"
    sex: str
    status: str
    notes: str
    created_at: datetime


class PopulationEventCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    event_date: date
    event_type: Literal["opening", "purchase", "hatch", "death", "sale", "adjustment_in", "adjustment_out"]
    flock_id: int
    shed_id: int
    bird_id: Optional[int] = None
    quantity: int = Field(..., ge=1)
    notes: str = ""


class ShedTransferCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    event_date: date
    flock_id: int
    from_shed_id: int
    to_shed_id: int
    quantity: int = Field(..., ge=1)
    bird_id: Optional[int] = None
    notes: str = ""

    @model_validator(mode="after")
    def validate_sheds(self):
        if self.from_shed_id == self.to_shed_id:
            raise ValueError("Source shed and destination shed must be different")
        return self


class PopulationLedgerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    event_date: date
    event_type: str
    flock_id: int
    flock_name: Optional[str] = None
    bird_id: Optional[int]
    bird_tag: Optional[str] = None
    shed_id: int
    shed_name: Optional[str] = None
    quantity: int
    quantity_delta: int
    reference_type: Optional[str]
    reference_id: Optional[str]
    transfer_pair_id: Optional[str]
    notes: str
    created_at: datetime


class LayingStatusCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    flock_id: int
    bird_id: Optional[int] = None
    effective_date: date
    eligible_hens: int = Field(..., ge=0)
    laying_hens: int = Field(..., ge=0)
    status: LayingStatus = "laying"
    notes: str = ""

    @model_validator(mode="after")
    def validate_subset(self):
        if self.laying_hens > self.eligible_hens:
            raise ValueError("Laying hens cannot exceed eligible hens")
        return self


class LayingStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    flock_id: int
    flock_name: Optional[str] = None
    bird_id: Optional[int]
    effective_date: date
    eligible_hens: int
    laying_hens: int
    status: str
    notes: str
    created_at: datetime
