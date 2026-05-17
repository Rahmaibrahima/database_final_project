"""/ai — AI Insights endpoints."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.analytics import AIInsightOut
from app.services.ai.insights import (
    explain_alert,
    generate_branch_insight,
    generate_customer_insight,
    list_insights,
)
from app.services.auth.deps import CurrentUser, get_current_user, require_admin_or_pm

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/insights", response_model=list[AIInsightOut])
def get_insights(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    status: str | None = "NEW",
    branch_id: UUID | None = None,
    insight_type: str | None = None,
    limit: int = 100,
):
    return list_insights(db, status=status, branch_id=branch_id, insight_type=insight_type, limit=limit)


@router.post("/insights/branch/{branch_id}", response_model=AIInsightOut)
def make_branch_insight(
    branch_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(require_admin_or_pm)],
):
    try:
        return generate_branch_insight(db, branch_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/insights/customer/{customer_id}", response_model=AIInsightOut)
def make_customer_insight(
    customer_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(require_admin_or_pm)],
):
    try:
        return generate_customer_insight(db, customer_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/explain/alert/{alert_id}")
def explain_alert_endpoint(
    alert_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    try:
        return {"alert_id": str(alert_id), "explanation": explain_alert(db, alert_id)}
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
