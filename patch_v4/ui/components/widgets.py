"""Reusable UI components — KPI cards, headers, badges, formatters."""
from __future__ import annotations

import pandas as pd
import streamlit as st


COLORS = {
    "primary":    "#1f4e79",
    "secondary":  "#2e75b6",
    "accent":     "#f4b400",
    "success":    "#0F6E56",
    "warning":    "#d97706",
    "danger":     "#b91c1c",
    "muted":      "#6b7280",
    "text":       "#1f2937",
    "text_muted": "#6b7280",
    "border":     "#e5e7eb",
}

SEVERITY_COLORS = {
    "INFO":     "#3b82f6",
    "WARNING":  "#f59e0b",
    "HIGH":     "#ea580c",
    "CRITICAL": "#dc2626",
}


def to_float(v, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def to_numeric_series(s: pd.Series, fill: float = 0.0) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").fillna(fill).astype(float)


def format_money(v, currency: str = "USD") -> str:
    if v is None or v == "":
        return "—"
    f = to_float(v, default=None)  # type: ignore
    if f is None:
        return "—"
    a = abs(f)
    if a >= 1_000_000_000:
        return f"${f/1_000_000_000:.2f}B"
    if a >= 1_000_000:
        return f"${f/1_000_000:.2f}M"
    if a >= 1_000:
        return f"${f/1_000:.1f}K"
    return f"${f:,.0f}"


def format_pct(v) -> str:
    if v is None or v == "":
        return "—"
    try:
        return f"{float(v):.1f}%"
    except (TypeError, ValueError):
        return "—"


def format_int(v) -> str:
    if v is None or v == "":
        return "—"
    try:
        return f"{int(float(v)):,}"
    except (TypeError, ValueError):
        return "—"


# Aliases
fmt_money = format_money
fmt_pct = format_pct
fmt_int = format_int


def kpi_card(label: str, value: str, delta: str | None = None, help_text: str | None = None):
    st.metric(label=label, value=value, delta=delta, help=help_text)


def severity_badge(severity: str) -> str:
    palette = {
        "CRITICAL": ("#dc2626", "#fee2e2"),
        "HIGH":     ("#ea580c", "#ffedd5"),
        "WARNING":  ("#d97706", "#fef3c7"),
        "INFO":     ("#2563eb", "#dbeafe"),
    }
    fg, bg = palette.get(severity, ("#374151", "#e5e7eb"))
    return (
        f'<span style="background:{bg};color:{fg};padding:2px 10px;'
        f'border-radius:4px;font-size:11px;font-weight:600;">{severity}</span>'
    )


def page_header(title: str, subtitle: str | None = None):
    st.markdown(
        f"""
        <div style="border-bottom:1px solid #e5e7eb;padding-bottom:12px;margin-bottom:24px;">
            <h1 style="margin:0;font-size:28px;color:#111827;font-weight:600;">{title}</h1>
            {f'<p style="margin:4px 0 0;color:#6b7280;font-size:14px;">{subtitle}</p>' if subtitle else ''}
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title: str):
    st.markdown(
        f'<h3 style="color:#1f2937;font-weight:600;font-size:18px;margin-top:8px;'
        f'margin-bottom:12px;">{title}</h3>',
        unsafe_allow_html=True,
    )


def empty_state(msg: str):
    st.markdown(
        f'<div style="text-align:center;padding:40px;color:#6b7280;">'
        f'<p style="font-size:14px;">{msg}</p></div>',
        unsafe_allow_html=True,
    )


def require_auth():
    if not st.session_state.get("access_token"):
        st.warning("Please log in.")
        st.stop()


def has_role(*roles: str) -> bool:
    return st.session_state.get("role") in roles
