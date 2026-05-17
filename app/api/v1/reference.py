"""/reference — read-only catalog endpoints."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.reference import Branch, Country, Customer, ProjectManager
from app.schemas.lifecycle import (
    BranchOut,
    CountryOut,
    CustomerOut,
    ProjectManagerOut,
)
from app.services.auth.deps import CurrentUser, get_current_user

router = APIRouter(prefix="/reference", tags=["reference"])


@router.get("/countries", response_model=list[CountryOut])
def list_countries(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    return list(db.execute(select(Country).order_by(Country.name)).scalars())


@router.get("/branches", response_model=list[BranchOut])
def list_branches(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    return list(db.execute(select(Branch).order_by(Branch.name)).scalars())


@router.get("/customers", response_model=list[CustomerOut])
def list_customers(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    return list(db.execute(select(Customer).order_by(Customer.name).limit(500)).scalars())


@router.get("/pms", response_model=list[ProjectManagerOut])
def list_pms(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    return list(db.execute(select(ProjectManager).order_by(ProjectManager.full_name)).scalars())
