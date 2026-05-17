"""Pydantic schemas for the lifecycle + reference entities (read-side only)."""
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.schemas.common import ORMModel


class CountryOut(ORMModel):
    id: UUID
    name: str
    iso_code: str
    currency_code: str
    region: str | None
    vat_rate: Decimal


class BranchOut(ORMModel):
    id: UUID
    country_id: UUID
    name: str
    code: str
    city: str | None
    manager_name: str | None
    is_active: bool


class CustomerOut(ORMModel):
    id: UUID
    branch_id: UUID
    name: str
    code: str
    segment: str | None
    credit_limit: Decimal
    payment_terms_days: int
    risk_score: Decimal | None
    outstanding_balance: Decimal
    blacklisted: bool
    is_active: bool


class ProjectOut(ORMModel):
    id: UUID
    branch_id: UUID
    customer_id: UUID
    pm_id: UUID | None
    name: str
    code: str
    status: str
    start_date: date | None
    end_date: date | None
    total_contracted_value: Decimal
    currency_code: str
    total_invoiced: Decimal
    total_collected: Decimal


class InvoiceOut(ORMModel):
    id: UUID
    activity_id: UUID
    customer_id: UUID
    invoice_number: str
    invoice_date: date
    due_date: date
    total_amount: Decimal
    amount_paid: Decimal
    amount_outstanding: Decimal
    status: str
    currency_code: str


class POOut(ORMModel):
    id: UUID
    project_id: UUID
    po_number: str
    po_date: date
    validity_date: date | None
    total_amount: Decimal
    status: str


class ProjectManagerOut(ORMModel):
    id: UUID
    branch_id: UUID
    employee_id: str
    full_name: str
    email: str
    performance_score: Decimal | None
    is_active: bool
