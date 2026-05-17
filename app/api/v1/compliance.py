"""/compliance — alerts management."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.analytics import AlertUpdateRequest, ComplianceAlertOut
from app.services.auth.deps import CurrentUser, get_current_user, require_admin_or_pm
from app.services.compliance.engine import (
    alert_summary,
    list_alerts,
    run_full_scan,
    update_alert,
)

router = APIRouter(prefix="/compliance", tags=["compliance"])


@router.get("/alerts", response_model=list[ComplianceAlertOut])
def get_alerts(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    status: str | None = Query("OPEN"),
    severity: str | None = None,
    branch_id: UUID | None = None,
    entity_type: str | None = None,
    limit: int = Query(500, le=5000),
):
    return list_alerts(
        db,
        status_filter=status,
        severity=severity,
        branch_id=branch_id,
        entity_type=entity_type,
        limit=limit,
    )


@router.get("/summary")
def get_summary(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    return alert_summary(db)


@router.post("/scan")
def trigger_scan(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[CurrentUser, Depends(require_admin_or_pm)],
):
    summary = run_full_scan(db)
    return {"actor": user.username, "new_alerts_by_code": summary, "total": sum(summary.values())}


@router.patch("/alerts/{alert_id}", response_model=ComplianceAlertOut)
def update_alert_endpoint(
    alert_id: UUID,
    payload: AlertUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[CurrentUser, Depends(require_admin_or_pm)],
):
    try:
        return update_alert(
            db,
            alert_id,
            status_value=payload.status,
            actor=user.username,
            assigned_to=payload.assigned_to,
            resolution_notes=payload.resolution_notes,
        )
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
