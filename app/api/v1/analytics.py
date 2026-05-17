"""/analytics — read-only analytics endpoints backed by SQL views."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.analytics.executive import (
    aging_bucket_summary,
    get_aging_analysis,
    get_aging_type_b,
    get_executive_kpis,
    refresh_executive_mv,
)
from app.services.analytics.portfolio import (
    get_branch_performance,
    get_customer_behavior,
    get_pm_performance,
    get_revenue_funnel,
    get_revenue_summary,
    revenue_funnel_consolidated,
    top_risk_customers,
)
from app.services.auth.deps import CurrentUser, get_current_user, require_admin

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _df_to_records(df):
    return df.fillna("").to_dict(orient="records")


# ─── Executive ────────────────────────────────────────────────
@router.get("/executive/kpis")
def executive_kpis(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    return get_executive_kpis(db)


@router.post("/executive/refresh")
def refresh_kpis(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(require_admin)],
):
    refresh_executive_mv(db)
    return {"status": "refreshed"}


# ─── Aging ────────────────────────────────────────────────────
@router.get("/aging")
def aging(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    branch_id: UUID | None = None,
    customer_id: UUID | None = None,
    limit: int = Query(500, le=10_000),
):
    df = get_aging_analysis(db, branch_id=branch_id, customer_id=customer_id, limit=limit)
    return _df_to_records(df)


@router.get("/aging/summary")
def aging_summary(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    branch_id: UUID | None = None,
):
    return _df_to_records(aging_bucket_summary(db, branch_id))


@router.get("/aging/type-b")
def aging_b(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    branch_id: UUID | None = None,
):
    return _df_to_records(get_aging_type_b(db, branch_id))


# ─── Funnel ───────────────────────────────────────────────────
@router.get("/funnel")
def funnel(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    branch_id: UUID | None = None,
):
    return _df_to_records(get_revenue_funnel(db, branch_id))


@router.get("/funnel/consolidated")
def funnel_consolidated(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    return revenue_funnel_consolidated(db)


# ─── Branch / Customer / PM ───────────────────────────────────
@router.get("/branch-performance")
def branch_perf(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    branch_id: UUID | None = None,
):
    return _df_to_records(get_branch_performance(db, branch_id))


@router.get("/customer-behavior")
def customer_behavior(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    customer_id: UUID | None = None,
):
    return _df_to_records(get_customer_behavior(db, customer_id))


@router.get("/customer-behavior/top-risk")
def top_risk(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    limit: int = 10,
):
    return _df_to_records(top_risk_customers(db, limit))


@router.get("/pm-performance")
def pm_perf(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    pm_id: UUID | None = None,
):
    return _df_to_records(get_pm_performance(db, pm_id))


@router.get("/revenue-summary")
def revenue_summary(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    branch_id: UUID | None = None,
):
    return _df_to_records(get_revenue_summary(db, branch_id))
