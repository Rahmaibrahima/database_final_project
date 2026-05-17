"""Customer Intelligence Dashboard."""
import pandas as pd
import streamlit as st

from ui.components.charts import customer_risk_scatter
from ui.components.widgets import (
    empty_state, format_money, format_pct, has_role,
    page_header, require_auth, section_header, to_float, to_numeric_series,
)
from ui.utils.api_client import client


def render():
    require_auth()
    page_header("Customer Intelligence", "Risk-weighted exposure, payment behavior, credit posture.")

    try:
        behavior = pd.DataFrame(client.get("/analytics/customer-behavior"))
    except Exception as e:
        st.error(f"Failed to load: {e}")
        return

    if behavior.empty:
        empty_state("No customer data available.")
        return

    behavior["total_outstanding"] = to_numeric_series(behavior["total_outstanding"])
    behavior["overdue_amount"]    = to_numeric_series(behavior["overdue_amount"])
    behavior["risk_score"]        = to_numeric_series(behavior["risk_score"])

    total_outstanding = behavior["total_outstanding"].sum()
    total_overdue     = behavior["overdue_amount"].sum()
    blacklisted       = (behavior["blacklisted"] == True).sum()  # noqa: E712
    high_risk         = (behavior["risk_score"] >= 70).sum()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Outstanding", format_money(total_outstanding))
    c2.metric("Overdue Exposure", format_money(total_overdue))
    c3.metric("High-Risk Customers", f"{int(high_risk)}")
    c4.metric("Blacklisted", f"{int(blacklisted)}")

    st.divider()
    section_header("Risk vs Exposure")
    st.plotly_chart(customer_risk_scatter(behavior), use_container_width=True)

    st.divider()
    section_header("Top 10 Risk-Weighted Exposures")
    try:
        top_risk = pd.DataFrame(client.get("/analytics/customer-behavior/top-risk", params={"limit": 10}))
        if not top_risk.empty:
            cols = ["customer_name", "segment", "total_outstanding", "overdue_amount",
                    "risk_score", "credit_utilization_pct", "behavior_status"]
            st.dataframe(top_risk[[c for c in cols if c in top_risk.columns]],
                         use_container_width=True, hide_index=True)
        else:
            empty_state("No risk-weighted data.")
    except Exception as e:
        st.warning(f"Top risk unavailable: {e}")
