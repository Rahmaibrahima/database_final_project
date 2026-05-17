"""Aging Dashboard."""
import pandas as pd
import streamlit as st

from ui.components.charts import aging_bar
from ui.components.widgets import (
    format_money, page_header, require_auth, section_header, to_numeric_series,
)
from ui.utils.api_client import client


def render():
    require_auth()
    page_header("Aging Analysis", "Type A: invoice → cash delay. Type B: activity → invoice delay.")

    try:
        branches = client.get("/reference/branches")
    except Exception as e:
        st.error(f"Failed to load branches: {e}")
        return

    branch_opts = ["All"] + [b["name"] for b in branches]
    sel = st.selectbox("Branch", branch_opts)
    branch_id = None
    if sel != "All":
        idx = branch_opts.index(sel) - 1
        branch_id = branches[idx]["id"]

    params = {"branch_id": branch_id} if branch_id else None
    tab_a, tab_b = st.tabs(["Type A — Collection Aging", "Type B — Billing Delay"])

    with tab_a:
        try:
            summary = pd.DataFrame(client.get("/analytics/aging/summary", params=params))
            aging = pd.DataFrame(client.get("/analytics/aging", params={**(params or {}), "limit": 1000}))
        except Exception as e:
            st.error(f"Failed: {e}")
            return

        if not summary.empty:
            summary["total_outstanding"] = to_numeric_series(summary["total_outstanding"])
            summary["invoice_count"]     = to_numeric_series(summary["invoice_count"])
            cols = st.columns(len(summary))
            for col, (_, row) in zip(cols, summary.iterrows()):
                col.metric(row["bucket"], format_money(row["total_outstanding"]),
                           help=f"{int(row['invoice_count'])} invoices")
        st.plotly_chart(aging_bar(summary), use_container_width=True)

        st.divider()
        section_header("Invoice-level Detail")
        if not aging.empty:
            cols = ["invoice_number", "customer_name", "branch_name",
                    "invoice_date", "due_date", "days_overdue",
                    "total_amount", "amount_paid", "amount_outstanding",
                    "aging_bucket", "invoice_status", "pm_name"]
            st.dataframe(aging[[c for c in cols if c in aging.columns]],
                         use_container_width=True, hide_index=True, height=500)
        else:
            st.info("No open invoices in aging.")

    with tab_b:
        try:
            type_b = pd.DataFrame(client.get("/analytics/aging/type-b", params=params))
        except Exception as e:
            st.error(f"Failed to load Type B: {e}")
            return

        if type_b.empty:
            st.info("No completed activities with invoices to analyze.")
            return

        type_b["billing_delay_days"] = to_numeric_series(type_b["billing_delay_days"])
        type_b["invoice_amount"]     = to_numeric_series(type_b["invoice_amount"])

        c1, c2, c3 = st.columns(3)
        c1.metric("Avg Billing Delay", f"{type_b['billing_delay_days'].mean():.1f} days")
        severe = (type_b["billing_delay_days"] > 60).sum()
        c2.metric("Severe Delay Invoices (>60d)", f"{int(severe)}")
        severe_amount = type_b.loc[type_b["billing_delay_days"] > 60, "invoice_amount"].sum()
        c3.metric("Severe Delay $ Amount", format_money(severe_amount))

        st.divider()
        section_header("Detail")
        cols = ["invoice_number", "activity_name", "activity_month_end", "invoice_date",
                "billing_delay_days", "billing_delay_bucket",
                "invoice_amount", "customer_name", "branch_name", "pm_name"]
        st.dataframe(type_b[[c for c in cols if c in type_b.columns]],
                     use_container_width=True, hide_index=True, height=500)
