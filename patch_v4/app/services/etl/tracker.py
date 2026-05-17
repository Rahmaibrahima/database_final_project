"""Revenue Tracker uploader — robust version that handles real-world Excel files.

Improvements over v1:
    - Auto-detects the header row (skips title/blank rows at top)
    - Handles Arabic/English column names
    - Tolerates trailing whitespace in headers
    - Skips "Unnamed: N" pandas-generated columns
    - Returns detailed errors per row
    - Each row writes to PostgreSQL (PO → Activity → Invoice → Collection)
"""
from __future__ import annotations

import hashlib
import re
import time
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.audit import UploadBatch
from app.models.enums import UploadStatus

log = get_logger(__name__)


MONTH_MAP = {
    "jan": 1, "january": 1, "يناير": 1,
    "feb": 2, "february": 2, "فبراير": 2,
    "mar": 3, "march": 3, "مارس": 3,
    "apr": 4, "april": 4, "أبريل": 4, "ابريل": 4,
    "may": 5, "مايو": 5,
    "jun": 6, "june": 6, "يونيو": 6,
    "jul": 7, "july": 7, "يوليو": 7,
    "aug": 8, "august": 8, "أغسطس": 8, "اغسطس": 8,
    "sep": 9, "sept": 9, "september": 9, "سبتمبر": 9,
    "oct": 10, "october": 10, "أكتوبر": 10, "اكتوبر": 10,
    "nov": 11, "november": 11, "نوفمبر": 11,
    "dec": 12, "december": 12, "ديسمبر": 12,
}


# ─── Parsers ──────────────────────────────────────────────────
def _parse_month(val) -> int | None:
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (int, float)):
        if pd.isna(val):
            return None
        n = int(val)
        return n if 1 <= n <= 12 else None
    s = str(val).strip().lower()
    if not s or s in ("nan", "none", "null"):
        return None
    # Match by prefix against month names
    for key, num in MONTH_MAP.items():
        if s.startswith(key) or key in s:
            return num
    # Pure number
    try:
        n = int(re.sub(r"[^\d]", "", s))
        return n if 1 <= n <= 12 else None
    except (ValueError, TypeError):
        return None


def _to_decimal(v) -> Decimal:
    if v is None:
        return Decimal("0")
    try:
        if isinstance(v, float) and pd.isna(v):
            return Decimal("0")
    except (TypeError, ValueError):
        pass
    if isinstance(v, (int, float, Decimal)):
        try:
            return Decimal(str(v))
        except InvalidOperation:
            return Decimal("0")
    s = str(v).strip()
    if not s or s.lower() in ("nan", "none", "-"):
        return Decimal("0")
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1]
    s = re.sub(r"[^\d.\-]", "", s)
    if s in ("", "-", "."):
        return Decimal("0")
    try:
        d = Decimal(s)
        return -d if neg else d
    except InvalidOperation:
        return Decimal("0")


def _norm(s) -> str:
    """Normalize header text for matching."""
    if s is None:
        return ""
    return " ".join(str(s).lower().strip().replace("_", " ").replace("-", " ").split())


def _find_col(columns: list, *candidates: str) -> str | None:
    """Find first column matching any candidate (loose match)."""
    norm_map = {_norm(c): c for c in columns}
    for cand in candidates:
        ck = _norm(cand)
        if not ck:
            continue
        if ck in norm_map:
            return norm_map[ck]
        for col_norm, col_orig in norm_map.items():
            if not col_norm:
                continue
            if ck in col_norm or col_norm in ck:
                return col_orig
    return None


def _find_header_row(file_bytes: bytes, file_name: str, max_scan: int = 10) -> int:
    """Scan first `max_scan` rows to find the one with real headers.
    Returns 0-indexed row number to pass to pandas as `header=N`.
    """
    try:
        if file_name.lower().endswith(".csv"):
            df_raw = pd.read_csv(BytesIO(file_bytes), header=None, dtype=object, nrows=max_scan)
        else:
            df_raw = pd.read_excel(BytesIO(file_bytes), header=None, dtype=object, nrows=max_scan)
    except Exception:
        return 0

    # The header row is the first row that contains the word "month" (case-insensitive)
    # or has the most non-null cells with text-like values
    best_row = 0
    best_score = -1
    for idx in range(min(max_scan, len(df_raw))):
        row = df_raw.iloc[idx]
        non_null = row.dropna()
        if len(non_null) == 0:
            continue
        # Strong signal: row contains 'month'
        has_month = any("month" in _norm(v) for v in non_null)
        score = len(non_null) + (100 if has_month else 0)
        if score > best_score:
            best_score = score
            best_row = idx
    return best_row


# ─── File hash ────────────────────────────────────────────────
def _file_hash(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ─── Project helper ───────────────────────────────────────────
def _get_or_create_project(
    db: Session, branch_id: UUID, customer_id: UUID, year: int
) -> UUID:
    code = f"TRK-{year}-{str(branch_id)[:8]}-{str(customer_id)[:8]}"
    existing = db.execute(
        text("SELECT id FROM project WHERE code = :code"),
        {"code": code},
    ).fetchone()
    if existing:
        return existing[0]

    project_id = uuid4()
    db.execute(
        text("""
            INSERT INTO project (
                id, branch_id, customer_id, name, code, status,
                start_date, end_date, total_contracted_value
            ) VALUES (
                :id, :branch_id, :customer_id, :name, :code, 'ACTIVE',
                :start_date, :end_date, 0
            )
        """),
        {
            "id": project_id,
            "branch_id": branch_id,
            "customer_id": customer_id,
            "name": f"Revenue Tracker {year}",
            "code": code,
            "start_date": date(year, 1, 1),
            "end_date": date(year, 12, 31),
        },
    )
    return project_id


def _month_end(year: int, month: int) -> date:
    """Last day of the given month."""
    if month == 12:
        return date(year, 12, 31)
    next_month = date(year, month + 1, 1)
    return next_month - timedelta(days=1)


# ─── Main entrypoint ──────────────────────────────────────────
def process_revenue_tracker(
    db: Session,
    file_bytes: bytes,
    file_name: str,
    branch_id: UUID,
    customer_id: UUID,
    year: int,
    uploaded_by: str,
    save_to_disk: Path | None = None,
) -> dict[str, Any]:
    """Pipeline for monthly tracker files."""
    start = time.perf_counter()

    # Create batch record
    batch = UploadBatch(
        file_name=file_name,
        file_size_bytes=len(file_bytes),
        file_hash=_file_hash(file_bytes),
        source_system="revenue_tracker",
        target_table="invoice",
        branch_id=branch_id,
        uploaded_by=uploaded_by,
        status=UploadStatus.PROCESSING,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)
    batch_id = batch.id

    if save_to_disk:
        try:
            save_to_disk.write_bytes(file_bytes)
        except Exception as e:
            log.warning("Failed to save file to disk: %s", e)

    # ── Find header row + parse ────────────────────────
    try:
        header_row = _find_header_row(file_bytes, file_name)
        log.info("Detected header row: %d", header_row)
        if file_name.lower().endswith(".csv"):
            df = pd.read_csv(BytesIO(file_bytes), header=header_row, dtype=object)
        else:
            df = pd.read_excel(BytesIO(file_bytes), header=header_row, dtype=object)
    except Exception as e:
        return _fail_batch(db, batch, start, f"Parse failed: {e}", 0)

    # Drop fully-empty columns and "Unnamed" pandas placeholders
    df = df.loc[:, ~df.columns.astype(str).str.startswith("Unnamed:")]
    df = df.dropna(how="all")  # drop fully-empty rows

    if df.empty:
        return _fail_batch(db, batch, start, "File has no data rows", 0)

    columns = list(df.columns)
    log.info("Tracker columns after cleanup: %s", columns)

    # ── Resolve columns ─────────────────────────────────
    col_month     = _find_col(columns, "month", "الشهر")
    col_work_done = _find_col(
        columns,
        "total amount of work done",
        "amount of work done",
        "work done",
        "total work",
        "amount done",
    )
    col_po        = _find_col(columns, "no po", "po number", "po")
    col_invoiced  = _find_col(columns, "invoiced", "amount invoiced", "billing")
    col_paid      = _find_col(
        columns, "payment received", "received", "paid", "collected", "amount received"
    )
    col_pending   = _find_col(
        columns, "pending payment", "outstanding", "balance", "due"
    )
    col_not_inv   = _find_col(columns, "not yet invoiced", "not invoiced", "uninvoiced")

    log.info(
        "Resolved columns: month=%s, work=%s, invoiced=%s, paid=%s, pending=%s, not_inv=%s",
        col_month, col_work_done, col_invoiced, col_paid, col_pending, col_not_inv,
    )

    if not col_month:
        return _fail_batch(
            db, batch, start,
            f"Could not find Month column. Available: {columns}",
            len(df),
        )

    # ── Ensure project exists ───────────────────────────
    try:
        project_id = _get_or_create_project(db, branch_id, customer_id, year)
        db.commit()
    except Exception as e:
        db.rollback()
        return _fail_batch(db, batch, start, f"Project creation failed: {e}", len(df))

    # ── Process each row ────────────────────────────────
    valid = invalid = skipped = 0
    errors: list[dict[str, Any]] = []

    for idx, raw in df.iterrows():
        row = raw.to_dict()
        month_num = _parse_month(row.get(col_month))
        if not month_num:
            skipped += 1
            continue

        work_done = _to_decimal(row.get(col_work_done)) if col_work_done else Decimal("0")
        invoiced  = _to_decimal(row.get(col_invoiced))  if col_invoiced  else Decimal("0")
        paid      = _to_decimal(row.get(col_paid))      if col_paid      else Decimal("0")

        # Skip totally empty rows
        if work_done == 0 and invoiced == 0 and paid == 0:
            skipped += 1
            continue

        try:
            month_start = date(year, month_num, 1)
            month_end_d = _month_end(year, month_num)

            # 1. PO (one per month)
            po_number = f"TRK-PO-{year}-{month_num:02d}-{str(branch_id)[:8]}"
            po_amount = max(work_done, invoiced, Decimal("1"))
            db.execute(
                text("""
                    INSERT INTO purchase_order (id, project_id, po_number, po_date,
                        total_amount, status)
                    VALUES (:id, :pid, :po, :dt, :amt, 'ACTIVE')
                    ON CONFLICT (po_number) DO UPDATE
                        SET total_amount = EXCLUDED.total_amount
                """),
                {
                    "id": uuid4(),
                    "pid": project_id,
                    "po": po_number,
                    "dt": month_start,
                    "amt": po_amount,
                },
            )
            real_po_id = db.execute(
                text("SELECT id FROM purchase_order WHERE po_number = :po"),
                {"po": po_number},
            ).scalar()

            # 2. Activity
            act_id = uuid4()
            act_value = work_done if work_done > 0 else (invoiced if invoiced > 0 else Decimal("1"))
            db.execute(
                text("""
                    INSERT INTO activity (id, po_id, name, status,
                        actual_start, actual_end, completion_pct,
                        actual_value, planned_value)
                    VALUES (:id, :po, :name, 'DONE', :start, :end, 100,
                            :val, :val)
                """),
                {
                    "id": act_id,
                    "po": real_po_id,
                    "name": f"Work month {month_num:02d}/{year}",
                    "start": month_start,
                    "end": month_end_d,
                    "val": act_value,
                },
            )

            # 3. Invoice (if any was billed)
            if invoiced > 0:
                inv_num = f"TRK-INV-{year}-{month_num:02d}-{str(branch_id)[:8]}"
                tax = invoiced * Decimal("0.14")
                total_with_tax = invoiced + tax
                due = month_end_d + timedelta(days=30)

                db.execute(
                    text("""
                        INSERT INTO invoice (id, activity_id, customer_id,
                            invoice_number, invoice_date, due_date,
                            subtotal_amount, tax_amount, total_amount, status)
                        VALUES (:id, :aid, :cid, :num, :idate, :ddate,
                                :sub, :tax, :total, 'ISSUED')
                        ON CONFLICT (invoice_number) DO UPDATE
                            SET total_amount = EXCLUDED.total_amount,
                                subtotal_amount = EXCLUDED.subtotal_amount,
                                tax_amount = EXCLUDED.tax_amount
                    """),
                    {
                        "id": uuid4(),
                        "aid": act_id,
                        "cid": customer_id,
                        "num": inv_num,
                        "idate": month_end_d,
                        "ddate": due,
                        "sub": invoiced,
                        "tax": tax,
                        "total": total_with_tax,
                    },
                )
                real_inv_id = db.execute(
                    text("SELECT id FROM invoice WHERE invoice_number = :n"),
                    {"n": inv_num},
                ).scalar()

                # 4. Collection (if any was paid)
                if paid > 0:
                    db.execute(
                        text("""
                            INSERT INTO collection (id, invoice_id, collection_date,
                                amount_collected, payment_method, status,
                                reference_number)
                            VALUES (:id, :iid, :cdate, :amt, 'BANK_TRANSFER',
                                    'CLEARED', :ref)
                        """),
                        {
                            "id": uuid4(),
                            "iid": real_inv_id,
                            "cdate": month_end_d,
                            "amt": paid,
                            "ref": f"TRK-PAY-{year}-{month_num:02d}",
                        },
                    )

            db.commit()
            valid += 1
        except Exception as e:
            db.rollback()
            invalid += 1
            if len(errors) < 20:
                errors.append({
                    "row": int(idx) + 2,
                    "month": month_num,
                    "error": str(e)[:250],
                })

    # ── Finalize batch ──────────────────────────────────
    if valid == 0:
        final_status = UploadStatus.FAILED
    elif invalid == 0:
        final_status = UploadStatus.COMPLETED
    else:
        final_status = UploadStatus.PARTIAL

    duration_ms = int((time.perf_counter() - start) * 1000)

    batch.total_rows = len(df)
    batch.valid_rows = valid
    batch.invalid_rows = invalid
    batch.skipped_rows = skipped
    batch.status = final_status
    batch.error_log = {"errors": errors} if errors else None
    batch.processed_at = datetime.now(timezone.utc)
    batch.processing_duration_ms = duration_ms
    db.commit()

    return {
        "batch_id":     str(batch_id),
        "status":       final_status.value,
        "total_rows":   len(df),
        "valid_rows":   valid,
        "invalid_rows": invalid,
        "skipped_rows": skipped,
        "duration_ms":  duration_ms,
        "sample_errors": errors,
    }


def _fail_batch(db: Session, batch: UploadBatch, start: float, msg: str, total: int) -> dict:
    """Mark batch as FAILED and return result dict."""
    duration_ms = int((time.perf_counter() - start) * 1000)
    batch.status = UploadStatus.FAILED
    batch.total_rows = total
    batch.valid_rows = 0
    batch.invalid_rows = total
    batch.skipped_rows = 0
    batch.error_log = {"error": msg}
    batch.processed_at = datetime.now(timezone.utc)
    batch.processing_duration_ms = duration_ms
    db.commit()
    return {
        "batch_id":     str(batch.id),
        "status":       "FAILED",
        "total_rows":   total,
        "valid_rows":   0,
        "invalid_rows": total,
        "skipped_rows": 0,
        "duration_ms":  duration_ms,
        "sample_errors": [{"error": msg}],
    }


# ─── Manual invoice creation ──────────────────────────────────
def create_manual_invoice(
    db: Session,
    invoice_number: str,
    invoice_date: date,
    due_date: date,
    customer_code: str,
    po_reference: str | None,
    total_amount: float,
    tax_amount: float = 0.0,
    currency_code: str = "USD",
) -> dict[str, Any]:
    """Create one invoice manually. Auto-creates placeholder PO + Activity if needed."""
    customer_row = db.execute(
        text("SELECT id, branch_id FROM customer WHERE code = :code"),
        {"code": customer_code},
    ).fetchone()
    if not customer_row:
        raise ValueError(f"Customer code '{customer_code}' not found")
    customer_id, branch_id = customer_row[0], customer_row[1]

    po_number = po_reference or f"AUTO-PO-{invoice_number}"
    po_row = db.execute(
        text("SELECT id FROM purchase_order WHERE po_number = :po"),
        {"po": po_number},
    ).fetchone()

    if po_row:
        po_id = po_row[0]
    else:
        project_row = db.execute(
            text("""
                SELECT id FROM project
                WHERE customer_id = :cid
                ORDER BY created_at DESC LIMIT 1
            """),
            {"cid": customer_id},
        ).fetchone()

        if project_row:
            project_id = project_row[0]
        else:
            project_id = uuid4()
            db.execute(
                text("""
                    INSERT INTO project (id, branch_id, customer_id, name, code,
                        status, start_date, total_contracted_value)
                    VALUES (:id, :bid, :cid, 'Auto Project', :code, 'ACTIVE',
                            :sd, 0)
                """),
                {
                    "id": project_id,
                    "bid": branch_id,
                    "cid": customer_id,
                    "code": f"AUTO-PRJ-{customer_code}-{invoice_number}",
                    "sd": invoice_date,
                },
            )

        po_id = uuid4()
        db.execute(
            text("""
                INSERT INTO purchase_order (id, project_id, po_number, po_date,
                    total_amount, status)
                VALUES (:id, :pid, :po, :dt, :amt, 'ACTIVE')
            """),
            {
                "id": po_id,
                "pid": project_id,
                "po": po_number,
                "dt": invoice_date,
                "amt": Decimal(str(total_amount)) * Decimal("2"),
            },
        )

    act_id = uuid4()
    db.execute(
        text("""
            INSERT INTO activity (id, po_id, name, status,
                actual_start, actual_end, completion_pct,
                actual_value, planned_value)
            VALUES (:id, :po, :name, 'DONE', :sd, :sd, 100, :val, :val)
        """),
        {
            "id": act_id,
            "po": po_id,
            "name": f"Activity for {invoice_number}",
            "sd": invoice_date,
            "val": Decimal(str(total_amount)),
        },
    )

    inv_id = uuid4()
    subtotal = Decimal(str(total_amount)) - Decimal(str(tax_amount))
    total = Decimal(str(total_amount))

    db.execute(
        text("""
            INSERT INTO invoice (id, activity_id, customer_id, invoice_number,
                invoice_date, due_date, subtotal_amount, tax_amount,
                total_amount, currency_code, status, po_reference)
            VALUES (:id, :aid, :cid, :num, :idate, :ddate,
                    :sub, :tax, :total, :ccy, 'ISSUED', :po)
        """),
        {
            "id": inv_id,
            "aid": act_id,
            "cid": customer_id,
            "num": invoice_number,
            "idate": invoice_date,
            "ddate": due_date,
            "sub": subtotal,
            "tax": Decimal(str(tax_amount)),
            "total": total,
            "ccy": currency_code,
            "po": po_reference,
        },
    )
    db.commit()
    return {"id": str(inv_id), "invoice_number": invoice_number}
