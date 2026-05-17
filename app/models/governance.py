"""Governance and AI insight models."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import ENUM as PgEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.session import Base
from app.models.enums import (
    AlertSeverity,
    AlertStatus,
    EntityType,
    InsightStatus,
    InsightType,
    Priority,
)


class AlertDefinition(Base):
    __tablename__ = "alert_definition"

    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    alert_type: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[AlertSeverity] = mapped_column(
        PgEnum(AlertSeverity, name="alert_severity_enum", create_type=False),
        nullable=False,
    )
    title_template: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class ComplianceAlert(Base):
    __tablename__ = "compliance_alert"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    entity_type: Mapped[EntityType] = mapped_column(
        PgEnum(EntityType, name="entity_type_enum", create_type=False),
        nullable=False,
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    alert_code: Mapped[str] = mapped_column(String(40), ForeignKey("alert_definition.code"), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[AlertSeverity] = mapped_column(
        PgEnum(AlertSeverity, name="alert_severity_enum", create_type=False),
        nullable=False,
        default=AlertSeverity.WARNING,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    threshold_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    actual_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    status: Mapped[AlertStatus] = mapped_column(
        PgEnum(AlertStatus, name="alert_status_enum", create_type=False),
        nullable=False,
        default=AlertStatus.OPEN,
    )
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_by: Mapped[str | None] = mapped_column(String(120))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[str | None] = mapped_column(String(120))
    resolution_notes: Mapped[str | None] = mapped_column(Text)
    assigned_to: Mapped[str | None] = mapped_column(String(120))
    branch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("branch.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AIInsight(Base):
    __tablename__ = "ai_insight"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    entity_type: Mapped[EntityType] = mapped_column(
        PgEnum(EntityType, name="entity_type_enum", create_type=False),
        nullable=False,
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    insight_type: Mapped[InsightType] = mapped_column(
        PgEnum(InsightType, name="insight_type_enum", create_type=False),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    impact_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    estimated_impact: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    recommended_action: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[Priority] = mapped_column(
        PgEnum(Priority, name="priority_enum", create_type=False),
        nullable=False,
        default=Priority.MEDIUM,
    )
    status: Mapped[InsightStatus] = mapped_column(
        PgEnum(InsightStatus, name="insight_status_enum", create_type=False),
        nullable=False,
        default=InsightStatus.NEW,
    )
    reviewed_by: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    action_taken: Mapped[str | None] = mapped_column(Text)
    model_version: Mapped[str | None] = mapped_column(String(40))
    feature_set: Mapped[dict | None] = mapped_column(JSONB)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    related_alert_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("compliance_alert.id"))
    branch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("branch.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
