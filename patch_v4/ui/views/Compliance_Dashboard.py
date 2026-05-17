"""Compliance & Alerts Dashboard."""
import pandas as pd
import streamlit as st

from ui.components.charts import severity_donut
from ui.components.widgets import (
    has_role, page_header, require_auth, section_header, severity_badge,
)
from ui.utils.api_client import client


def render():
    require_auth()
    page_header("Compliance & Alerts", "Open governance items and resolution tracking.")

    cols = st.columns([3, 1])
    with cols[1]:
        if has_role("ADMIN", "PM"):
            if st.button("🔍 Run Scan", use_container_width=True, type="primary"):
                with st.spinner("Running scanners..."):
                    try:
                        result = client.post("/compliance/scan")
                        st.success(f"Scan complete: {result['total']} new alerts")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Scan failed: {e}")

    try:
        summary = client.get("/compliance/summary")
    except Exception as e:
        st.error(f"Failed: {e}")
        return

    c1, c2 = st.columns([1, 2])
    with c1:
        st.plotly_chart(severity_donut(summary.get("by_severity", {})), use_container_width=True)
    with c2:
        section_header("Severity Breakdown")
        by_sev = summary.get("by_severity", {})
        for sev in ["CRITICAL", "HIGH", "WARNING", "INFO"]:
            count = by_sev.get(sev, 0)
            if count:
                st.markdown(f"{severity_badge(sev)} &nbsp; **{count}** open", unsafe_allow_html=True)
        st.metric("Total Open", summary.get("total_open", 0))

    st.divider()
    section_header("Alert List")
    c1, c2, c3 = st.columns(3)
    status_filter = c1.selectbox("Status", ["OPEN", "ACKNOWLEDGED", "RESOLVED", "SUPPRESSED"])
    sev_filter = c2.selectbox("Severity", ["All", "CRITICAL", "HIGH", "WARNING", "INFO"])
    entity_filter = c3.selectbox("Entity Type", ["All", "INVOICE", "PURCHASE_ORDER", "ACTIVITY", "CUSTOMER", "PROJECT"])

    params = {"status": status_filter, "limit": 500}
    if sev_filter != "All":
        params["severity"] = sev_filter
    if entity_filter != "All":
        params["entity_type"] = entity_filter

    try:
        alerts = client.get("/compliance/alerts", params=params)
    except Exception as e:
        st.error(f"Failed: {e}")
        return

    if not alerts:
        st.info("No alerts match filters.")
        return

    df = pd.DataFrame(alerts)
    cols = ["severity", "alert_code", "title", "alert_type", "triggered_at", "status"]
    st.dataframe(df[[c for c in cols if c in df.columns]],
                 use_container_width=True, hide_index=True, height=400)
