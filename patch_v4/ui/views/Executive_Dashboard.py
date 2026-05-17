"""Executive Dashboard — top-level KPIs."""
import pandas as pd
import streamlit as st

from ui.components.charts import aging_bar, funnel_chart, severity_donut
from ui.components.widgets import (
    format_int, format_money, format_pct, kpi_card,
    page_header, require_auth, section_header, to_float,
)
from ui.utils.api_client import client


def render():
    require_auth()
    page_header("Executive Dashboard", "Global view across all branches, customers, and revenue lifecycle.")

    try:
        kpis = client.get("/analytics/executive/kpis")
    except Exception as e:
        st.error(f"Failed to load KPIs: {e}")
        return

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        kpi_card("Total Invoiced", format_money(kpis.get("total_invoiced")))
        kpi_card("Active Projects", format_int(kpis.get("active_projects")))
    with col2:
        kpi_card("Total Collected", format_money(kpis.get("total_collected")))
        kpi_card("Total Customers", format_int(kpis.get("total_customers")))
    with col3:
        kpi_card("Outstanding", format_money(kpis.get("total_outstanding")))
        kpi_card("Branches", format_int(kpis.get("total_branches")))
    with col4:
        kpi_card("Collection Rate", format_pct(kpis.get("global_collection_rate")))
        kpi_card("Critical Alerts", format_int(kpis.get("open_critical_alerts")))

    st.divider()
    section_header("Revenue Lifecycle")
    col_l, col_r = st.columns([1, 1])
    with col_l:
        try:
            stages = client.get("/analytics/funnel/consolidated")
            st.plotly_chart(funnel_chart(stages), use_container_width=True)
        except Exception as e:
            st.warning(f"Funnel unavailable: {e}")
    with col_r:
        try:
            summary = pd.DataFrame(client.get("/analytics/aging/summary"))
            st.plotly_chart(aging_bar(summary), use_container_width=True)
        except Exception as e:
            st.warning(f"Aging unavailable: {e}")

    st.divider()
    section_header("Compliance Posture")
    col_l, col_r = st.columns([1, 2])
    with col_l:
        try:
            s = client.get("/compliance/summary")
            st.plotly_chart(severity_donut(s.get("by_severity", {})), use_container_width=True)
        except Exception as e:
            st.warning(f"Alerts unavailable: {e}")
    with col_r:
        try:
            alerts = client.get("/compliance/alerts", params={"status": "OPEN", "limit": 10})
            if alerts:
                df = pd.DataFrame(alerts)
                cols = [c for c in ["severity", "title", "alert_type", "triggered_at", "status"] if c in df.columns]
                st.dataframe(df[cols], use_container_width=True, hide_index=True)
            else:
                st.info("No open alerts. Good shape.")
        except Exception as e:
            st.warning(f"Alerts list unavailable: {e}")
