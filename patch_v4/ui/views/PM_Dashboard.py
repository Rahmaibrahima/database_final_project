"""Project Manager performance dashboard."""
import pandas as pd
import streamlit as st

from ui.components.charts import pm_performance_bar
from ui.components.widgets import (
    format_money, format_pct, page_header, require_auth,
    section_header, to_numeric_series,
)
from ui.utils.api_client import client


def render():
    require_auth()
    page_header("PM Performance", "Portfolio value, delivery, and collection efficiency by PM.")

    try:
        df = pd.DataFrame(client.get("/analytics/pm-performance"))
    except Exception as e:
        st.error(f"Failed to load: {e}")
        return

    if df.empty:
        st.info("No PM data available.")
        return

    for col in ("active_projects", "total_portfolio_value", "total_invoiced",
                "total_collected", "on_time_delivery_pct", "avg_days_to_pay",
                "performance_score"):
        if col in df.columns:
            df[col] = to_numeric_series(df[col])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total PMs", f"{len(df):,}")
    c2.metric("Active Projects", f"{int(df['active_projects'].sum()):,}")
    c3.metric("Portfolio Value", format_money(df["total_portfolio_value"].sum()))

    otd_series = df["on_time_delivery_pct"].dropna()
    otd_series = otd_series[otd_series > 0]
    avg_otd = otd_series.mean() if len(otd_series) else None
    c4.metric("Avg On-Time Delivery", format_pct(avg_otd))

    st.divider()
    section_header("Top Performers — Invoiced vs Collected")
    st.plotly_chart(pm_performance_bar(df), use_container_width=True)

    st.divider()
    section_header("PM Scorecard")
    cols = ["full_name", "employee_id", "branch", "total_projects", "active_projects",
            "total_portfolio_value", "total_invoiced", "total_collected",
            "on_time_delivery_pct", "avg_days_to_pay",
            "open_compliance_alerts", "performance_score"]
    st.dataframe(df[[c for c in cols if c in df.columns]], use_container_width=True, hide_index=True)
