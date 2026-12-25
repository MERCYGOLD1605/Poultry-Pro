from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Breed(Base, TimestampMixin):
    __tablename__ = "breeds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(40), nullable=False, default="layer")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Shed(Base, TimestampMixin):
    __tablename__ = "sheds"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_sheds_capacity_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    shed_type: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Flock(Base, TimestampMixin):
    __tablename__ = "flocks"
    __table_args__ = (
        CheckConstraint("age_class_override IN ('chick', 'grower', 'adult') OR age_class_override IS NULL", name="ck_flocks_age_class"),
        CheckConstraint("sex IN ('female', 'male', 'mixed', 'unknown')", name="ck_flocks_sex"),
        CheckConstraint("status IN ('active', 'closed', 'sold', 'archived')", name="ck_flocks_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    breed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("breeds.id", ondelete="SET NULL"), nullable=True
    )
    primary_shed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="SET NULL"), nullable=True
    )
    hatch_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    age_class_override: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    sex: Mapped[str] = mapped_column(String(20), nullable=False, default="mixed")
    purpose: Mapped[str] = mapped_column(String(40), nullable=False, default="layer")
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="opening")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    is_individual_group: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Bird(Base, TimestampMixin):
    __tablename__ = "birds"
    __table_args__ = (
        CheckConstraint("age_class_override IN ('chick', 'grower', 'adult') OR age_class_override IS NULL", name="ck_birds_age_class"),
        CheckConstraint("sex IN ('female', 'male', 'unknown')", name="ck_birds_sex"),
        CheckConstraint("status IN ('alive', 'sold', 'dead', 'culled')", name="ck_birds_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tag_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    flock_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    breed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("breeds.id", ondelete="SET NULL"), nullable=True
    )
    shed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="SET NULL"), nullable=True, index=True
    )
    hatch_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    age_class_override: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    sex: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="alive")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class PopulationLedger(Base, TimestampMixin):
    __tablename__ = "population_ledger"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('opening', 'purchase', 'hatch', 'transfer_in', 'transfer_out', 'death', 'sale', 'adjustment_in', 'adjustment_out')",
            name="ck_pop_event_type",
        ),
        CheckConstraint("quantity > 0", name="ck_pop_qty_pos"),
        CheckConstraint("quantity_delta != 0", name="ck_pop_delta_nonzero"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    flock_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    bird_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("birds.id", ondelete="SET NULL"), nullable=True, index=True
    )
    shed_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    reference_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    transfer_pair_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class LayingStatusEvent(Base, TimestampMixin):
    __tablename__ = "laying_status_events"
    __table_args__ = (
        CheckConstraint("eligible_hens >= 0", name="ck_laying_eligible_nn"),
        CheckConstraint("laying_hens >= 0", name="ck_laying_count_nn"),
        CheckConstraint("laying_hens <= eligible_hens", name="ck_laying_subset"),
        CheckConstraint(
            "status IN ('not_laying', 'starting', 'laying', 'molting', 'retired')",
            name="ck_laying_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    flock_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    bird_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("birds.id", ondelete="SET NULL"), nullable=True
    )
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    eligible_hens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    laying_hens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="laying")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
