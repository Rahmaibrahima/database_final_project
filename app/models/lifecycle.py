"""Revenue lifecycle models: Project → PO → Activity → Invoice → Collection."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import ENUM as PgEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.session import Base
from app.models.enums import (
    ActivityStatus,
    CollectionStatus,
    InvoiceStatus,
    PaymentMethod,
    POStatus,
    ProjectStatus,
)


# ─── Project ──────────────────────────────────────────────────
class Project(Base):
    __tablename__ = "project"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branch.id"), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customer.id"), nullable=False)
    pm_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("project_manager.id"))
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    project_type: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[ProjectStatus] = mapped_column(
        PgEnum(ProjectStatus, name="project_status_enum", create_type=False),
        nullable=False,
        default=ProjectStatus.DRAFT,
    )
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    total_contracted_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    currency_code: Mapped[str] = mapped_column(String(3), default="USD")
    total_invoiced: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    total_collected: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    approved_by: Mapped[str | None] = mapped_column(String(120))
    approval_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    branch: Mapped["Branch"] = relationship(back_populates="projects")  # noqa: F821
    customer: Mapped["Customer"] = relationship(back_populates="projects")  # noqa: F821
    pm: Mapped["ProjectManager | None"] = relationship(back_populates="projects")  # noqa: F821
    purchase_orders: Mapped[list[PurchaseOrder]] = relationship(back_populates="project")


# ─── Purchase Order ───────────────────────────────────────────
class PurchaseOrder(Base):
    __tablename__ = "purchase_order"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("project.id"), nullable=False)
    po_number: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    po_date: Mapped[date] = mapped_column(Date, nullable=False)
    validity_date: Mapped[date | None] = mapped_column(Date)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    currency_code: Mapped[str] = mapped_column(String(3), default="USD")
    status: Mapped[POStatus] = mapped_column(
        PgEnum(POStatus, name="po_status_enum", create_type=False),
        nullable=False,
        default=POStatus.PENDING,
    )
    issued_by: Mapped[str | None] = mapped_column(String(120))
    approved_by: Mapped[str | None] = mapped_column(String(120))
    approval_date: Mapped[date | None] = mapped_column(Date)
    amount_consumed: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    amount_invoiced: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    amount_collected: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    project: Mapped[Project] = relationship(back_populates="purchase_orders")
    activities: Mapped[list[Activity]] = relationship(back_populates="po")


# ─── Activity ─────────────────────────────────────────────────
class Activity(Base):
    __tablename__ = "activity"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    po_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("purchase_order.id"), nullable=False)
    product_service_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("product_service.id"))
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    planned_start: Mapped[date | None] = mapped_column(Date)
    planned_end: Mapped[date | None] = mapped_column(Date)
    actual_start: Mapped[date | None] = mapped_column(Date)
    actual_end: Mapped[date | None] = mapped_column(Date)
    status: Mapped[ActivityStatus] = mapped_column(
        PgEnum(ActivityStatus, name="activity_status_enum", create_type=False),
        nullable=False,
        default=ActivityStatus.PLANNED,
    )
    completion_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    planned_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    actual_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    currency_code: Mapped[str] = mapped_column(String(3), default="USD")
    delivery_doc_ref: Mapped[str | None] = mapped_column(String(200))
    accepted_by: Mapped[str | None] = mapped_column(String(120))
    acceptance_date: Mapped[date | None] = mapped_column(Date)
    # activity_month_end is GENERATED in the DB — read-only here
    activity_month_end: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    po: Mapped[PurchaseOrder] = relationship(back_populates="activities")
    invoices: Mapped[list[Invoice]] = relationship(back_populates="activity")


# ─── Invoice ──────────────────────────────────────────────────
class Invoice(Base):
    __tablename__ = "invoice"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("activity.id"), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customer.id"), nullable=False)
    invoice_number: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    # amount_outstanding is GENERATED — read-only here
    amount_outstanding: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency_code: Mapped[str] = mapped_column(String(3), default="USD")
    status: Mapped[InvoiceStatus] = mapped_column(
        PgEnum(InvoiceStatus, name="invoice_status_enum", create_type=False),
        nullable=False,
        default=InvoiceStatus.DRAFT,
    )
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=30)
    po_reference: Mapped[str | None] = mapped_column(String(60))
    notes: Mapped[str | None] = mapped_column(Text)
    issued_by: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    activity: Mapped[Activity] = relationship(back_populates="invoices")
    customer: Mapped["Customer"] = relationship(back_populates="invoices")  # noqa: F821
    collections: Mapped[list[Collection]] = relationship(back_populates="invoice")


# ─── Collection ───────────────────────────────────────────────
class Collection(Base):
    __tablename__ = "collection"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoice.id"), nullable=False)
    collection_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_collected: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), default="USD")
    payment_method: Mapped[PaymentMethod] = mapped_column(
        PgEnum(PaymentMethod, name="payment_method_enum", create_type=False),
        nullable=False,
    )
    reference_number: Mapped[str | None] = mapped_column(String(100))
    bank_account: Mapped[str | None] = mapped_column(String(80))
    days_to_pay: Mapped[int | None] = mapped_column(Integer)  # set by trigger
    status: Mapped[CollectionStatus] = mapped_column(
        PgEnum(CollectionStatus, name="collection_status_enum", create_type=False),
        nullable=False,
        default=CollectionStatus.PENDING,
    )
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    invoice: Mapped[Invoice] = relationship(back_populates="collections")
