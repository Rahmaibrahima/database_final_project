"""Analytics and governance response schemas."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import ORMModel


# ─── Aging ────────────────────────────────────────────────────
class AgingRow(BaseModel):
    invoice_id: UUID
    invoice_number: str
    invoice_date: date
    due_date: date
    total_amount: Decimal
    amount_paid: Decimal
    amount_outstanding: Decimal
    aging_bucket: str
    days_overdue: int
    invoice_status: str
    customer_id: UUID
    customer_name: str
    customer_risk_score: Decimal | None = None
    project_id: UUID | None = None
    project_code: str | None = None
    project_name: str | None = None
    branch_id: UUID | None = None
    branch_name: str | None = None
    country_name: str | None = None
    pm_name: str | None = None
    pm_email: str | None = None


class AgingSummary(BaseModel):
    bucket: str
    invoice_count: int
    total_outstanding: Decimal
    pct_of_total: float


# ─── Executive KPIs ───────────────────────────────────────────
class ExecutiveKPIs(BaseModel):
    snapshot_date: date
    total_branches: int
    total_countries: int
    total_customers: int
    total_projects: int
    active_projects: int
    total_po_value: Decimal
    total_invoiced: Decimal
    total_collected: Decimal
    total_outstanding: Decimal
    global_collection_rate: Decimal | None
    open_critical_alerts: int


# ─── Funnel ───────────────────────────────────────────────────
class RevenueFunnelRow(BaseModel):
    branch_id: UUID
    branch_name: str
    country_name: str
    stage1_po_value: Decimal
    stage2_done_value: Decimal
    stage3_invoiced_value: Decimal
    stage4_collected_value: Decimal
    leak_po_no_activity: Decimal
    leak_done_no_invoice: Decimal
    leak_invoiced_uncollected: Decimal
    po_to_done_pct: Decimal | None
    done_to_invoice_pct: Decimal | None
    invoice_to_cash_pct: Decimal | None
    overall_po_to_cash_pct: Decimal | None


# ─── Branch performance ───────────────────────────────────────
class BranchPerformanceRow(BaseModel):
    branch_id: UUID
    branch_name: str
    branch_code: str
    country_name: str
    region: str | None = None
    total_projects: int
    active_projects: int
    total_customers: int
    total_pms: int
    total_contract_value: Decimal
    total_invoiced: Decimal
    total_collected: Decimal
    total_outstanding: Decimal
    collection_rate_pct: Decimal | None
    weighted_avg_dso: Decimal | None
    open_critical_alerts: int
    open_high_alerts: int
    open_warning_alerts: int
    blacklisted_customers: int
    high_risk_customers: int


# ─── Customer behavior ────────────────────────────────────────
class CustomerBehaviorRow(BaseModel):
    customer_id: UUID
    customer_name: str
    segment: str | None = None
    contracted_terms_days: int
    credit_limit: Decimal
    outstanding_balance: Decimal
    risk_score: Decimal | None = None
    churn_probability: Decimal | None = None
    blacklisted: bool
    total_invoices: int
    total_invoiced_value: Decimal
    total_collected_value: Decimal
    total_outstanding: Decimal
    collection_rate_pct: Decimal | None
    weighted_avg_days_to_pay: Decimal | None
    sla_adherence_pct: Decimal | None
    overdue_amount: Decimal
    credit_utilization_pct: Decimal | None
    behavior_status: str


# ─── PM performance ───────────────────────────────────────────
class PMPerformanceRow(BaseModel):
    id: UUID
    full_name: str
    employee_id: str
    branch: str
    total_projects: int
    active_projects: int
    total_portfolio_value: Decimal
    total_invoiced: Decimal
    total_collected: Decimal
    avg_days_to_pay: Decimal | None
    on_time_delivery_pct: Decimal | None
    open_compliance_alerts: int
    performance_score: Decimal | None


# ─── Compliance ───────────────────────────────────────────────
class ComplianceAlertOut(ORMModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    alert_code: str
    alert_type: str
    severity: str
    title: str
    message: str
    status: str
    triggered_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    assigned_to: str | None
    branch_id: UUID | None


class AlertUpdateRequest(BaseModel):
    status: str  # ACKNOWLEDGED / RESOLVED / SUPPRESSED
    assigned_to: str | None = None
    resolution_notes: str | None = None


# ─── AI Insights ──────────────────────────────────────────────
class AIInsightOut(ORMModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    insight_type: str
    title: str
    description: str
    confidence_score: Decimal
    impact_score: Decimal | None
    estimated_impact: Decimal | None
    recommended_action: str | None
    priority: str
    status: str
    branch_id: UUID | None
    created_at: datetime


class AIInsightRequest(BaseModel):
    entity_type: str
    entity_id: UUID
    context: dict[str, Any] | None = None


# ─── Upload ───────────────────────────────────────────────────
class UploadBatchOut(ORMModel):
    id: UUID
    file_name: str
    file_size_bytes: int | None
    source_system: str | None
    target_table: str | None
    branch_id: UUID | None
    uploaded_by: str
    uploaded_at: datetime
    total_rows: int
    valid_rows: int
    invalid_rows: int
    skipped_rows: int
    status: str
    error_log: dict | None
    processing_duration_ms: int | None


class UploadResult(BaseModel):
    batch_id: UUID
    status: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    skipped_rows: int
    duration_ms: int
    sample_errors: list[dict[str, Any]] = []
    inserted_ids: list[str] = []
