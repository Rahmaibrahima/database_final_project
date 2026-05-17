"""/uploads — Excel ingestion + manual entry."""
from datetime import date
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.audit import UploadBatch
from app.schemas.analytics import UploadBatchOut, UploadResult
from app.services.auth.deps import CurrentUser, get_current_user, require_admin_or_pm
from app.services.etl.uploader import process_upload
from app.services.etl.tracker import process_revenue_tracker, create_manual_invoice

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post("/", response_model=UploadResult)
async def upload(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[CurrentUser, Depends(require_admin_or_pm)],
    file: UploadFile = File(...),
    target_table: str = Form(...),
    source_system: str | None = Form(None),
    branch_id: UUID | None = Form(None),
):
    if not file.filename:
        raise HTTPException(400, "Missing filename")

    file_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(413, f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit")

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    save_path = upload_dir / f"{uuid4()}__{file.filename}"

    try:
        return process_upload(
            db=db,
            file_bytes=file_bytes,
            file_name=file.filename,
            target_table=target_table,
            uploaded_by=user.username,
            branch_id=branch_id,
            source_system=source_system,
            save_to_disk=save_path,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/revenue-tracker", response_model=UploadResult)
async def upload_revenue_tracker(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[CurrentUser, Depends(require_admin_or_pm)],
    file: UploadFile = File(...),
    branch_id: UUID = Form(...),
    customer_id: UUID = Form(...),
    year: int = Form(...),
):
    if not file.filename:
        raise HTTPException(400, "Missing filename")

    file_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(413, f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit")

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    save_path = upload_dir / f"{uuid4()}__tracker__{file.filename}"

    try:
        return process_revenue_tracker(
            db=db,
            file_bytes=file_bytes,
            file_name=file.filename,
            branch_id=branch_id,
            customer_id=customer_id,
            year=year,
            uploaded_by=user.username,
            save_to_disk=save_path,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


class ManualInvoiceIn(BaseModel):
    invoice_number: str
    invoice_date:   date
    due_date:       date
    customer_code:  str
    po_reference:   str | None = None
    total_amount:   float
    tax_amount:     float = 0.0
    currency_code:  str = "USD"


@router.post("/manual-invoice")
def manual_invoice(
    payload: ManualInvoiceIn,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[CurrentUser, Depends(require_admin_or_pm)],
):
    try:
        return create_manual_invoice(
            db=db,
            invoice_number=payload.invoice_number,
            invoice_date=payload.invoice_date,
            due_date=payload.due_date,
            customer_code=payload.customer_code,
            po_reference=payload.po_reference,
            total_amount=payload.total_amount,
            tax_amount=payload.tax_amount,
            currency_code=payload.currency_code,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(500, f"Server error: {e}") from e


@router.get("/batches", response_model=list[UploadBatchOut])
def list_batches(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
    limit: int = 100,
):
    return list(
        db.execute(
            select(UploadBatch).order_by(UploadBatch.uploaded_at.desc()).limit(limit)
        ).scalars()
    )


@router.get("/batches/{batch_id}", response_model=UploadBatchOut)
def get_batch(
    batch_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[CurrentUser, Depends(get_current_user)],
):
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(404, "Batch not found")
    return batch
