from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class FeedProduct(Base, TimestampMixin):
    __tablename__ = "feed_products"
    __table_args__ = (
        CheckConstraint("reorder_threshold >= 0", name="ck_feed_reorder_nn"),
        CheckConstraint("unit_cost_default >= 0", name="ck_feed_cost_nn"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="layer")
    unit: Mapped[str] = mapped_column(String(20), nullable=False, default="kg")
    reorder_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    unit_cost_default: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    supplier: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class FeedLedger(Base, TimestampMixin):
    __tablename__ = "feed_ledger"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('opening', 'purchase', 'consumption', 'wastage', 'adjustment_in', 'adjustment_out')",
            name="ck_feed_event_type",
        ),
        CheckConstraint("quantity > 0", name="ck_feed_qty_pos"),
        CheckConstraint("quantity_delta != 0", name="ck_feed_delta_nonzero"),
        CheckConstraint("unit_cost >= 0", name="ck_feed_unit_cost_nn"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    feed_product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("feed_products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    quantity_delta: Mapped[float] = mapped_column(Float, nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    flock_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="SET NULL"), nullable=True
    )
    shed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="SET NULL"), nullable=True
    )
    supplier: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class HealthEvent(Base, TimestampMixin):
    __tablename__ = "health_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('observation', 'illness', 'treatment', 'recovery')",
            name="ck_health_event_type",
        ),
        CheckConstraint("status IN ('active', 'resolved')", name="ck_health_status"),
        CheckConstraint("affected_count >= 0", name="ck_health_affected_nn"),
        CheckConstraint("cost >= 0", name="ck_health_cost_nn"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    flock_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    bird_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("birds.id", ondelete="SET NULL"), nullable=True
    )
    shed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="SET NULL"), nullable=True
    )
    symptoms: Mapped[str] = mapped_column(Text, nullable=False, default="")
    affected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    treatment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    medication: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    follow_up_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class VaccinationSchedule(Base, TimestampMixin):
    __tablename__ = "vaccination_schedules"
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled', 'completed', 'missed', 'cancelled')",
            name="ck_vax_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    flock_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    vaccine_name: Mapped[str] = mapped_column(String(150), nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    administered_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    dose: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    route: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="scheduled")
    administered_by: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    follow_up_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class MortalityEvent(Base, TimestampMixin):
    __tablename__ = "mortality_events"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_mortality_qty_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    flock_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    bird_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("birds.id", ondelete="SET NULL"), nullable=True
    )
    shed_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    cause: Mapped[str] = mapped_column(String(60), nullable=False, default="unknown")
    cause_details: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ledger_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("population_ledger.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class HatcheryBatch(Base, TimestampMixin):
    __tablename__ = "hatchery_batches"
    __table_args__ = (
        CheckConstraint("eggs_set > 0", name="ck_hatch_eggs_pos"),
        CheckConstraint("fertile_eggs >= 0", name="ck_hatch_fertile_nn"),
        CheckConstraint("hatched_chicks >= 0", name="ck_hatch_hatched_nn"),
        CheckConstraint("unhatched_eggs >= 0", name="ck_hatch_unhatched_nn"),
        CheckConstraint("culled_chicks >= 0", name="ck_hatch_culled_nn"),
        CheckConstraint("status IN ('incubating', 'hatched', 'cancelled')", name="ck_hatch_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    batch_code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    set_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    expected_hatch_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_hatch_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    source_flock_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="SET NULL"), nullable=True
    )
    breed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("breeds.id", ondelete="SET NULL"), nullable=True
    )
    eggs_set: Mapped[int] = mapped_column(Integer, nullable=False)
    deduct_from_egg_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fertile_eggs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    hatched_chicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unhatched_eggs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    culled_chicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="incubating")
    destination_shed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="SET NULL"), nullable=True
    )
    destination_flock_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
