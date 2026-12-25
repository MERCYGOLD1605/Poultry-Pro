from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, utcnow


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'manager', 'worker')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="worker")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class FarmSettings(Base, TimestampMixin):
    __tablename__ = "farm_settings"
    __table_args__ = (
        CheckConstraint("chick_max_days >= 1", name="ck_settings_chick_days"),
        CheckConstraint("grower_max_days > chick_max_days", name="ck_settings_grower_days"),
        CheckConstraint("vaccine_alert_days >= 0", name="ck_settings_vaccine_days"),
        CheckConstraint("mortality_alert_pct >= 0", name="ck_settings_mortality_pct"),
        CheckConstraint("egg_decline_alert_pct >= 0", name="ck_settings_egg_decline_pct"),
        CheckConstraint("poor_growth_decline_pct >= 0", name="ck_settings_growth_decline_pct"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_name: Mapped[str] = mapped_column(String(150), nullable=False, default="My Poultry Farm")
    location: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    # Mutually exclusive age class thresholds (days from hatch)
    chick_max_days: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    grower_max_days: Mapped[int] = mapped_column(Integer, nullable=False, default=126)
    # Alert thresholds (FR-15)
    vaccine_alert_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    mortality_alert_pct: Mapped[float] = mapped_column(Float, nullable=False, default=2.0)
    mortality_alert_count: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    egg_decline_alert_pct: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    poor_growth_decline_pct: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    # Optional contact / notes
    phone: Mapped[str] = mapped_column(String(50), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    username: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    details_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class AlertAcknowledgement(Base):
    __tablename__ = "alert_acknowledgements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_key: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    acknowledged_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    acknowledged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
