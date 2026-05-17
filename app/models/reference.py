"""Core reference / dimension models."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import ENUM as PgEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.session import Base
from app.models.enums import ProductType


# ─── Country ──────────────────────────────────────────────────
class Country(Base):
    __tablename__ = "country"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    iso_code: Mapped[str] = mapped_column(String(2), nullable=False, unique=True)
    iso_code_3: Mapped[str | None] = mapped_column(String(3), unique=True)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    currency_symbol: Mapped[str | None] = mapped_column(String(5))
    timezone: Mapped[str] = mapped_column(String(60), nullable=False)
    region: Mapped[str | None] = mapped_column(String(60))
    phone_prefix: Mapped[str | None] = mapped_column(String(10))
    vat_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    branches: Mapped[list[Branch]] = relationship(back_populates="country")


# ─── Branch ───────────────────────────────────────────────────
class Branch(Base):
    __tablename__ = "branch"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    country_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("country.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(80))
    manager_name: Mapped[str | None] = mapped_column(String(120))
    manager_email: Mapped[str | None] = mapped_column(String(180))
    phone: Mapped[str | None] = mapped_column(String(30))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    country: Mapped[Country] = relationship(back_populates="branches")
    project_managers: Mapped[list[ProjectManager]] = relationship(back_populates="branch")
    customers: Mapped[list[Customer]] = relationship(back_populates="branch")
    projects: Mapped[list["Project"]] = relationship(back_populates="branch")  # noqa: F821


# ─── ProjectManager ───────────────────────────────────────────
class ProjectManager(Base):
    __tablename__ = "project_manager"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branch.id"), nullable=False)
    employee_id: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True)
    phone: Mapped[str | None] = mapped_column(String(30))
    department: Mapped[str | None] = mapped_column(String(80))
    hire_date: Mapped[date | None] = mapped_column(Date)
    performance_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    total_revenue_managed: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    active_projects_count: Mapped[int] = mapped_column(Integer, default=0)
    on_time_delivery_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    collection_efficiency: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    branch: Mapped[Branch] = relationship(back_populates="project_managers")
    projects: Mapped[list["Project"]] = relationship(back_populates="pm")  # noqa: F821


# ─── Customer ─────────────────────────────────────────────────
class Customer(Base):
    __tablename__ = "customer"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branch.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    industry: Mapped[str | None] = mapped_column(String(80))
    segment: Mapped[str | None] = mapped_column(String(60))
    primary_contact: Mapped[str | None] = mapped_column(String(120))
    contact_email: Mapped[str | None] = mapped_column(String(180))
    contact_phone: Mapped[str | None] = mapped_column(String(30))
    billing_address: Mapped[str | None] = mapped_column(Text)
    credit_limit: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=30)
    risk_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    churn_probability: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    lifetime_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    outstanding_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    kyc_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    blacklisted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    branch: Mapped[Branch] = relationship(back_populates="customers")
    projects: Mapped[list["Project"]] = relationship(back_populates="customer")  # noqa: F821
    invoices: Mapped[list["Invoice"]] = relationship(back_populates="customer")  # noqa: F821


# ─── Product/Service ──────────────────────────────────────────
class ProductService(Base):
    __tablename__ = "product_service"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    category: Mapped[str | None] = mapped_column(String(80))
    product_type: Mapped[ProductType] = mapped_column(
        PgEnum(ProductType, name="product_type_enum", create_type=False),
        nullable=False,
        default=ProductType.SERVICE,
    )
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=0)
    currency_code: Mapped[str] = mapped_column(String(3), default="USD")
    unit_of_measure: Mapped[str | None] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
