"""AI Insights page."""
import streamlit as st

from ui.components.widgets import (
    empty_state, format_money, has_role, page_header, require_auth,
    section_header, severity_badge, to_float,
)
from ui.utils.api_client import client


def render():
    require_auth()
    page_header("AI Insights", "LLM-generated strategic analysis.")

    if has_role("ADMIN", "PM"):
        with st.expander("➕ Generate New Insight"):
            tab_b, tab_c = st.tabs(["Branch", "Customer"])
            with tab_b:
                branches = client.get("/reference/branches")
                if branches:
                    branch_label = st.selectbox("Branch",
                        [f"{b['name']} ({b['code']})" for b in branches], key="ai_b_sel")
                    idx = [f"{b['name']} ({b['code']})" for b in branches].index(branch_label)
                    if st.button("Generate Branch Insight", type="primary", key="ai_b_gen"):
                        with st.spinner("LLM reasoning..."):
                            try:
                                insight = client.post(f"/ai/insights/branch/{branches[idx]['id']}")
                                st.success("✓ Created.")
                                st.markdown(f"**{insight['title']}**")
                                st.write(insight["description"])
                            except Exception as e:
                                st.error(f"Failed: {e}")
            with tab_c:
                customers = client.get("/reference/customers")
                if customers:
                    cust_label = st.selectbox("Customer",
                        [f"{c['name']} ({c['code']})" for c in customers], key="ai_c_sel")
                    idx = [f"{c['name']} ({c['code']})" for c in customers].index(cust_label)
                    if st.button("Generate Customer Insight", type="primary", key="ai_c_gen"):
                        with st.spinner("LLM reasoning..."):
                            try:
                                insight = client.post(f"/ai/insights/customer/{customers[idx]['id']}")
                                st.success("✓ Created.")
                                st.markdown(f"**{insight['title']}**")
                                st.write(insight["description"])
                            except Exception as e:
                                st.error(f"Failed: {e}")

    st.divider()
    c1, c2, c3 = st.columns(3)
    status = c1.selectbox("Status", ["NEW", "REVIEWED", "ACTIONED", "DISMISSED"])
    itype = c2.selectbox("Type", ["All", "REVENUE_RISK", "CHURN_RISK", "PAYMENT_PATTERN",
                                  "ANOMALY", "FORECAST", "RECOMMENDATION"])
    limit = c3.number_input("Limit", value=50, min_value=10, max_value=500, step=10)

    params = {"status": status, "limit": int(limit)}
    if itype != "All":
        params["insight_type"] = itype

    try:
        insights = client.get("/ai/insights", params=params)
    except Exception as e:
        st.error(f"Failed: {e}")
        return

    if not insights:
        empty_state("No insights match filters.")
        return

    section_header(f"{len(insights)} Insights")
    for ins in insights:
        with st.container(border=True):
            cols = st.columns([4, 1])
            with cols[0]:
                st.markdown(f"**{ins['title']}** &nbsp; {severity_badge(ins['priority'])}",
                            unsafe_allow_html=True)
                st.caption(f"Type: {ins['insight_type']} | Confidence: {to_float(ins['confidence_score']):.0%}")
                st.write(ins["description"])
                if ins.get("recommended_action"):
                    st.info(f"**Action:** {ins['recommended_action']}")
            with cols[1]:
                if ins.get("estimated_impact"):
                    st.metric("Est. Impact", format_money(to_float(ins["estimated_impact"])))
                st.caption(ins["created_at"][:10])
