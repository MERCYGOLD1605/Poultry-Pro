from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import (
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


class EggCollection(Base, TimestampMixin):
    __tablename__ = "egg_collections"
    __table_args__ = (
        CheckConstraint("morning_qty >= 0", name="ck_egg_m_nn"),
        CheckConstraint("afternoon_qty >= 0", name="ck_egg_a_nn"),
        CheckConstraint("evening_qty >= 0", name="ck_egg_e_nn"),
        CheckConstraint("good_qty >= 0", name="ck_egg_good_nn"),
        CheckConstraint("small_qty >= 0", name="ck_egg_small_nn"),
        CheckConstraint("cracked_qty >= 0", name="ck_egg_cracked_nn"),
        CheckConstraint("dirty_qty >= 0", name="ck_egg_dirty_nn"),
        CheckConstraint("rejected_qty >= 0", name="ck_egg_rejected_nn"),
        CheckConstraint("total_qty = morning_qty + afternoon_qty + evening_qty", name="ck_egg_shift_sum"),
        CheckConstraint("total_qty = good_qty + small_qty + cracked_qty + dirty_qty + rejected_qty", name="ck_egg_quality_sum"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    collection_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    flock_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    shed_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    morning_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    afternoon_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    evening_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    good_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    small_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cracked_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dirty_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    usable_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class EggInventoryLedger(Base, TimestampMixin):
    __tablename__ = "egg_inventory_ledger"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('opening', 'collection_usable', 'collection_rejected', 'adjustment_in', 'adjustment_out', 'sale', 'hatchery_set', 'spoilage', 'breakage', 'other_removal')",
            name="ck_egg_inv_type",
        ),
        CheckConstraint("quantity >= 0", name="ck_egg_inv_qty_nn"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    # Signed delta to USABLE (available) egg stock; rejected collections record delta = 0
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    flock_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="SET NULL"), nullable=True
    )
    reference_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    reference_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class WeightRecord(Base, TimestampMixin):
    __tablename__ = "weight_records"
    __table_args__ = (
        CheckConstraint("record_type IN ('individual', 'flock_sample')", name="ck_weight_type"),
        CheckConstraint("unit IN ('g', 'kg')", name="ck_weight_unit"),
        CheckConstraint("weight_value > 0", name="ck_weight_val_pos"),
        CheckConstraint("weight_grams > 0", name="ck_weight_g_pos"),
        CheckConstraint("sample_size >= 1", name="ck_weight_sample_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    recorded_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    record_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    flock_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("flocks.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    bird_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("birds.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    shed_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sheds.id", ondelete="SET NULL"), nullable=True
    )
    weight_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(5), nullable=False, default="g")
    weight_grams: Mapped[float] = mapped_column(Float, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
