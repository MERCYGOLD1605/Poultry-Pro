from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    phone: str = Field(default="", max_length=50)
    email: str = Field(default="", max_length=255)
    address: str = ""
    notes: str = ""


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str
    email: str
    address: str
    notes: str
    created_at: datetime


class SaleCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    sale_date: date
    customer_id: Optional[int] = None
    customer_name: Optional[str] = Field(default=None, max_length=150)
    sale_type: Literal["eggs", "birds", "other"]
    flock_id: Optional[int] = None
    bird_id: Optional[int] = None
    shed_id: Optional[int] = None
    quantity: int = Field(..., ge=1)
    unit_price: float = Field(..., ge=0)
    discount: float = Field(default=0.0, ge=0)
    initial_payment_amount: float = Field(default=0.0, ge=0)
    payment_method: Literal["cash", "bank_transfer", "card", "mobile_money", "cheque", "other"] = "cash"
    payment_reference: str = Field(default="", max_length=100)
    notes: str = ""

    @model_validator(mode="after")
    def validate_sale(self):
        total = self.quantity * self.unit_price
        if self.discount > total:
            raise ValueError("Discount cannot exceed total amount")
        net = total - self.discount
        if self.initial_payment_amount > net + 1e-6:
            raise ValueError("Initial payment cannot exceed net sale amount")
        if self.sale_type == "birds" and (not self.flock_id or not self.shed_id):
            raise ValueError("flock_id and shed_id are required for bird sales")
        return self


class PaymentCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    sale_id: int
    payment_date: date
    amount: float = Field(..., gt=0)
    method: Literal["cash", "bank_transfer", "card", "mobile_money", "cheque", "other"] = "cash"
    reference: str = Field(default="", max_length=100)
    notes: str = ""


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    sale_id: int
    sale_number: Optional[str] = None
    payment_date: date
    amount: float
    method: str
    reference: str
    notes: str
    created_at: datetime


class SaleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    sale_number: str
    sale_date: date
    customer_id: Optional[int]
    customer_name_snapshot: str
    sale_type: str
    flock_id: Optional[int]
    flock_name: Optional[str] = None
    bird_id: Optional[int]
    shed_id: Optional[int]
    shed_name: Optional[str] = None
    quantity: int
    unit_price: float
    total_amount: float
    discount: float
    net_amount: float
    amount_paid: float = 0.0
    balance_due: float = 0.0
    payment_status: str
    notes: str
    created_at: datetime


class ExpenseCreate(BaseModel):
    event_id: Optional[str] = Field(default=None, max_length=100)
    expense_date: date
    category: str = Field(..., min_length=2, max_length=40)
    description: str = Field(..., min_length=2, max_length=255)
    amount: float = Field(..., gt=0)
    payment_method: str = Field(default="cash", max_length=30)
    vendor: str = Field(default="", max_length=150)
    notes: str = ""


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    expense_date: date
    category: str
    description: str
    amount: float
    payment_method: str
    vendor: str
    source_type: Optional[str]
    source_id: Optional[str]
    notes: str
    created_at: datetime


class FinanceSummary(BaseModel):
    start_date: Optional[date]
    end_date: Optional[date]
    currency: str
    recognized_revenue: float
    recorded_expenses: float
    operating_profit: float
    cash_collected: float
    accounts_receivable: float
    expense_by_category: list[dict]
    revenue_by_type: list[dict]
