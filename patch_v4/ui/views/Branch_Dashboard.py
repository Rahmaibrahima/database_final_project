"""Branch Performance Dashboard."""
import pandas as pd
import streamlit as st

from ui.components.charts import branch_collection_chart, funnel_chart
from ui.components.widgets import (
    format_money, format_pct, page_header, require_auth,
    section_header, to_float, to_numeric_series,
)
from ui.utils.api_client import client


def render():
    require_auth()
    page_header("Branch Performance", "Country and branch-level operational scorecards.")

    try:
        branches = client.get("/reference/branches")
    except Exception as e:
        st.error(f"Failed to load branches: {e}")
        return

    if not branches:
        st.info("No branches available.")
        return

    branch_options = ["All Branches"] + [f"{b['name']} ({b['code']})" for b in branches]
    selected_label = st.selectbox("Filter by branch", branch_options)
    selected_id = None
    if selected_label != "All Branches":
        idx = branch_options.index(selected_label) - 1
        selected_id = branches[idx]["id"]

    params = {"branch_id": selected_id} if selected_id else None

    try:
        perf = pd.DataFrame(client.get("/analytics/branch-performance", params=params))
    except Exception as e:
        st.error(f"Failed to load performance: {e}")
        return

    if perf.empty:
        st.info("No branch performance data available.")
        return

    section_header("Snapshot")
    col1, col2, col3, col4 = st.columns(4)
    inv_sum = to_numeric_series(perf["total_invoiced"]).sum()
    col_sum = to_numeric_series(perf["total_collected"]).sum()
    out_sum = to_numeric_series(perf["total_outstanding"]).sum()
    rate = (col_sum / inv_sum * 100) if inv_sum else 0

    col1.metric("Total Invoiced", format_money(inv_sum))
    col2.metric("Total Collected", format_money(col_sum))
    col3.metric("Outstanding", format_money(out_sum))
    col4.metric("Collection Rate", format_pct(rate))

    st.divider()
    section_header("Collection Rate by Branch")
    chart_df = perf.copy()
    chart_df["collection_rate_pct"] = to_numeric_series(chart_df["collection_rate_pct"])
    st.plotly_chart(branch_collection_chart(chart_df), use_container_width=True)

    if selected_id:
        st.divider()
        section_header("Branch Funnel")
        try:
            funnel_rows = client.get("/analytics/funnel", params={"branch_id": selected_id})
            if funnel_rows:
                r = funnel_rows[0]
                stages = {
                    "PO Value":      to_float(r.get("stage1_po_value")),
                    "Activity Done": to_float(r.get("stage2_done_value")),
                    "Invoiced":      to_float(r.get("stage3_invoiced_value")),
                    "Collected":     to_float(r.get("stage4_collected_value")),
                }
                st.plotly_chart(funnel_chart(stages), use_container_width=True)
        except Exception as e:
            st.warning(f"Funnel unavailable: {e}")

    st.divider()
    section_header("Detail")
    display_cols = [
        "branch_name", "country_name", "total_projects", "active_projects",
        "total_customers", "total_invoiced", "total_collected", "total_outstanding",
        "collection_rate_pct", "weighted_avg_dso",
        "open_critical_alerts", "open_high_alerts",
    ]
    st.dataframe(perf[[c for c in display_cols if c in perf.columns]],
                 use_container_width=True, hide_index=True)
