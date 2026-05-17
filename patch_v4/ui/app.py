"""Main Streamlit app — login + page navigation.

Flow:
    1. Login page (no sidebar)
    2. After login → Upload & Data Entry (default home)
    3. Sidebar provides navigation to all dashboards
"""
import streamlit as st
import httpx

from ui.utils.api_client import client
from ui.utils.config import APP_NAME, APP_TAGLINE, APP_ICON


st.set_page_config(
    page_title=APP_NAME,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .block-container {padding-top: 2rem; padding-bottom: 2rem;}
        section[data-testid="stSidebar"] h1 {font-size: 18px; padding-top: 16px;}
        [data-testid="stMetric"] {
            background: #f9fafb;
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            padding: 16px;
        }
        [data-testid="stMetricLabel"] {color: #6b7280; font-size: 12px;}
        [data-testid="stMetricValue"] {color: #111827; font-weight: 600;}
        .stButton > button {border-radius: 6px; font-weight: 500;}
    </style>
    """,
    unsafe_allow_html=True,
)


def login_screen():
    _, col, _ = st.columns([1, 2, 1])
    with col:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown(
            f'<h1 style="text-align:center;color:#1f4e79;">{APP_ICON} {APP_NAME}</h1>'
            f'<p style="text-align:center;color:#6b7280;">{APP_TAGLINE}</p>',
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)
        with st.form("login"):
            username = st.text_input("Username", value="admin")
            password = st.text_input("Password", type="password", value="admin")
            submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")
            if submitted:
                try:
                    resp = client.login(username, password)
                    st.session_state["access_token"] = resp["access_token"]
                    st.session_state["username"] = resp["username"]
                    st.session_state["role"] = resp["role"]
                    st.rerun()
                except httpx.HTTPStatusError as e:
                    if e.response.status_code == 401:
                        st.error("Invalid username or password.")
                    else:
                        st.error(f"Login failed: {e.response.text}")
                except httpx.HTTPError as e:
                    st.error(
                        f"Backend unreachable. Make sure FastAPI is running on port 8000.\n\n{e}"
                    )
        st.caption("Default credentials: admin / admin")


def main():
    if not st.session_state.get("access_token"):
        login_screen()
        return

    # Upload first — primary landing after login
    pages = {
        "📤 Upload & Data Entry":   "Upload_Data",
        "🏠 Executive Dashboard":   "Executive_Dashboard",
        "🌍 Branch Performance":    "Branch_Dashboard",
        "👥 Customer Intelligence": "Customer_Dashboard",
        "👤 PM Performance":        "PM_Dashboard",
        "💰 Aging Analysis":         "Aging_Dashboard",
        "⚠️ Compliance & Alerts":    "Compliance_Dashboard",
        "🧠 AI Insights":            "AI_Insights",
    }

    with st.sidebar:
        st.markdown(f"### {APP_ICON} {APP_NAME}")
        st.caption(
            f"Signed in as **{st.session_state['username']}** "
            f"({st.session_state['role']})"
        )
        st.divider()
        choice = st.radio("Navigation", list(pages.keys()), label_visibility="collapsed")
        st.divider()
        if st.button("Sign Out", use_container_width=True):
            for k in ("access_token", "username", "role"):
                st.session_state.pop(k, None)
            st.rerun()

    page_module = pages[choice]
    try:
        mod = __import__(f"ui.views.{page_module}", fromlist=["render"])
        mod.render()
    except (ImportError, AttributeError) as e:
        st.error(f"Page failed to load: {e}")
    except Exception as e:
        st.error(f"Unexpected error rendering page: {e}")


if __name__ == "__main__":
    main()
