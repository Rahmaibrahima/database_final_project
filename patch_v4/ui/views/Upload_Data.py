"""Upload & Data Entry — main landing page after login."""
import pandas as pd
import streamlit as st

from ui.components.widgets import (
    empty_state, has_role, page_header, require_auth, section_header,
)
from ui.utils.api_client import client


def render():
    require_auth()
    page_header("Upload & Data Entry", "Start here — upload Excel files or enter data manually.")

    if not has_role("ADMIN", "PM"):
        st.warning("Viewers cannot upload or enter data. Ask an Admin or PM.")
        _recent_uploads()
        return

    tab_file, tab_tracker, tab_manual, tab_history = st.tabs([
        "📄 Excel/CSV Upload",
        "📊 Revenue Tracker",
        "✍️ Manual Entry",
        "📜 Upload History",
    ])
    with tab_file:    _standard_upload()
    with tab_tracker: _revenue_tracker_upload()
    with tab_manual:  _manual_entry()
    with tab_history: _recent_uploads()


def _standard_upload():
    section_header("Standard Excel/CSV Upload")
    st.caption(
        "For files with standard columns (Invoice No., Customer Code, etc.). "
        "For monthly Revenue Tracker files, use the next tab."
    )
    with st.form("std_upload"):
        c1, c2 = st.columns(2)
        with c1:
            target_table = st.selectbox(
                "Target Table",
                ["invoice", "purchase_order", "collection", "customer", "activity"],
            )
        with c2:
            source_system = st.text_input("Source System (optional)")

        try:
            branches = client.get("/reference/branches")
        except Exception:
            branches = []
        branch_opts = ["(none)"] + [f"{b['name']} ({b['code']})" for b in branches]
        branch_lbl = st.selectbox("Branch (optional)", branch_opts)
        branch_id = None
        if branch_lbl != "(none)":
            branch_id = branches[branch_opts.index(branch_lbl) - 1]["id"]

        uploaded = st.file_uploader("Excel or CSV", type=["xlsx", "xls", "xlsm", "csv"])
        submit = st.form_submit_button("Upload & Process", type="primary")

        if submit:
            if not uploaded:
                st.error("Please choose a file first.")
                return
            _run_upload(
                endpoint="/uploads/",
                uploaded=uploaded,
                form_data={
                    "target_table": target_table,
                    **({"source_system": source_system} if source_system else {}),
                    **({"branch_id": branch_id} if branch_id else {}),
                },
            )


def _revenue_tracker_upload():
    section_header("Revenue Tracker Upload")
    st.caption(
        "For monthly Revenue/Expenses Tracker files. Each row becomes a synthetic PO + Activity + Invoice + Collection."
    )
    with st.form("tracker_upload"):
        try:
            branches = client.get("/reference/branches")
        except Exception:
            branches = []
        if not branches:
            st.error("No branches found. Run the seed script first.")
            return

        branch_lbl = st.selectbox("Branch *", [f"{b['name']} ({b['code']})" for b in branches])
        branch_id = branches[[f"{b['name']} ({b['code']})" for b in branches].index(branch_lbl)]["id"]

        try:
            customers = client.get("/reference/customers")
        except Exception:
            customers = []
        if not customers:
            st.error("No customers found.")
            return

        cust_lbl = st.selectbox("Customer *", [f"{c['name']} ({c['code']})" for c in customers])
        customer_id = customers[[f"{c['name']} ({c['code']})" for c in customers].index(cust_lbl)]["id"]

        year = st.number_input("Tracker Year *", value=2026, min_value=2020, max_value=2030)
        uploaded = st.file_uploader("Revenue Tracker Excel", type=["xlsx", "xls", "xlsm"], key="tracker_file")
        submit = st.form_submit_button("Upload Tracker", type="primary")

        if submit:
            if not uploaded:
                st.error("Please choose a file first.")
                return
            _run_upload(
                endpoint="/uploads/revenue-tracker",
                uploaded=uploaded,
                form_data={
                    "branch_id":   branch_id,
                    "customer_id": customer_id,
                    "year":        str(int(year)),
                },
            )


def _manual_entry():
    section_header("Manual Invoice Entry")
    st.caption("Enter a single invoice quickly without uploading a file.")
    try:
        customers = client.get("/reference/customers")
    except Exception:
        customers = []
    if not customers:
        st.warning("No customers in database. Upload customers first or seed demo data.")
        return

    with st.form("manual_invoice"):
        c1, c2 = st.columns(2)
        with c1:
            cust_lbl = st.selectbox("Customer *", [f"{c['name']} ({c['code']})" for c in customers])
            customer_code = customers[[f"{c['name']} ({c['code']})" for c in customers].index(cust_lbl)]["code"]
            invoice_number = st.text_input("Invoice Number *", placeholder="INV-2026-001")
            invoice_date = st.date_input("Invoice Date *")
            due_date = st.date_input("Due Date *")
        with c2:
            po_reference = st.text_input("PO Reference (optional)")
            total_amount = st.number_input("Total Amount *", min_value=0.0, step=100.0)
            tax_amount = st.number_input("Tax Amount", min_value=0.0, step=10.0)
            currency = st.selectbox("Currency", ["USD", "EUR", "EGP", "KES", "TZS"])

        submit = st.form_submit_button("Save Invoice", type="primary")
        if submit:
            if not invoice_number or total_amount <= 0:
                st.error("Invoice number and total amount are required.")
                return
            try:
                resp = client.post("/uploads/manual-invoice", json={
                    "invoice_number": invoice_number,
                    "invoice_date":   invoice_date.isoformat(),
                    "due_date":       due_date.isoformat(),
                    "customer_code":  customer_code,
                    "po_reference":   po_reference or None,
                    "total_amount":   float(total_amount),
                    "tax_amount":     float(tax_amount),
                    "currency_code":  currency,
                })
                st.success(f"✓ Invoice {resp['invoice_number']} created (id={resp['id'][:8]}…)")
            except Exception as e:
                st.error(f"Failed: {e}")


def _run_upload(endpoint, uploaded, form_data):
    with st.spinner(f"Processing {uploaded.name}…"):
        try:
            files = {"file": (uploaded.name, uploaded.getvalue(), uploaded.type)}
            result = client.post_file(endpoint, files=files, data=form_data)
            badge = {"COMPLETED": "🟢", "PARTIAL": "🟡", "FAILED": "🔴", "PROCESSING": "🔵"}.get(result.get("status", ""), "⚪")
            st.success(f"{badge} **{result.get('status', 'OK')}** in {result.get('duration_ms', 0)} ms")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Rows", result.get("total_rows", 0))
            c2.metric("Valid", result.get("valid_rows", 0))
            c3.metric("Invalid", result.get("invalid_rows", 0))
            c4.metric("Skipped", result.get("skipped_rows", 0))
            if result.get("sample_errors"):
                st.markdown("**Errors (first 20):**")
                st.dataframe(pd.DataFrame(result["sample_errors"]), use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"Upload failed: {e}")


def _recent_uploads():
    section_header("Recent Uploads")
    try:
        batches = client.get("/uploads/batches", params={"limit": 50})
    except Exception as e:
        st.warning(f"Failed to load history: {e}")
        return
    if not batches:
        empty_state("No uploads yet. Upload your first file above.")
        return
    df = pd.DataFrame(batches)
    cols = ["uploaded_at", "file_name", "target_table", "source_system",
            "uploaded_by", "total_rows", "valid_rows", "invalid_rows",
            "status", "processing_duration_ms"]
    st.dataframe(df[[c for c in cols if c in df.columns]], use_container_width=True, hide_index=True, height=400)
