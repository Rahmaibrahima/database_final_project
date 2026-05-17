"""Plotly chart builders. Self-contained."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from ui.components.widgets import COLORS, SEVERITY_COLORS, to_numeric_series

AGING_COLORS = {
    "CURRENT": "#0F6E56",
    "1-30":    "#84cc16",
    "31-60":   "#f59e0b",
    "61-90":   "#ea580c",
    "90+":     "#dc2626",
    "PAID":    "#6b7280",
}


def _style(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=20, r=20, t=40, b=20),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Inter, system-ui, sans-serif", size=12, color="#1f2937"),
        title=dict(font=dict(size=14, color="#1f2937")),
        legend=dict(bgcolor="rgba(0,0,0,0)", borderwidth=0),
    )
    fig.update_xaxes(gridcolor="#e5e7eb", zeroline=False)
    fig.update_yaxes(gridcolor="#e5e7eb", zeroline=False)
    return fig


def _empty(msg: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, xref="paper", yref="paper", x=0.5, y=0.5,
                       showarrow=False, font=dict(size=14, color=COLORS["muted"]))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _style(fig, height=300)


def aging_bar(summary: pd.DataFrame) -> go.Figure:
    if summary.empty:
        return _empty("No aging data")
    df = summary.copy()
    df["total_outstanding"] = to_numeric_series(df["total_outstanding"])
    fig = px.bar(
        df, x="bucket", y="total_outstanding",
        text="total_outstanding", color="bucket",
        color_discrete_map=AGING_COLORS, title="Outstanding by Aging Bucket",
    )
    fig.update_traces(texttemplate="$%{text:,.0f}", textposition="outside", showlegend=False)
    fig.update_layout(yaxis_title="Outstanding (USD)", xaxis_title="")
    return _style(fig)


def funnel_chart(stages) -> go.Figure:
    # Accept either dict or list of dicts
    if isinstance(stages, dict):
        labels = list(stages.keys())
        values = [float(v) if v is not None else 0.0 for v in stages.values()]
    else:
        labels, values = [], []
    fig = go.Figure(go.Funnel(
        y=labels, x=values, textposition="inside",
        textinfo="value+percent initial",
        marker=dict(color=[COLORS["primary"], COLORS["secondary"], COLORS["accent"], COLORS["success"]]),
        opacity=0.9,
    ))
    fig.update_layout(title="Revenue Funnel — PO to Cash")
    return _style(fig, height=400)


def branch_collection_chart(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty("No branch data")
    df = df.copy()
    df["collection_rate_pct"] = to_numeric_series(df["collection_rate_pct"])
    df = df.sort_values("collection_rate_pct", ascending=True).head(20)
    fig = px.bar(
        df, x="collection_rate_pct", y="branch_name", orientation="h",
        text="collection_rate_pct", title="Collection Rate by Branch (%)",
        color="collection_rate_pct",
        color_continuous_scale=[(0, COLORS["danger"]), (0.5, COLORS["warning"]), (1, COLORS["success"])],
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig.update_layout(yaxis_title="", xaxis_title="Collection %", coloraxis_showscale=False)
    return _style(fig, height=480)


def severity_donut(by_severity: dict) -> go.Figure:
    if not by_severity:
        return _empty("No open alerts")
    labels = list(by_severity.keys())
    values = list(by_severity.values())
    colors = [SEVERITY_COLORS.get(lbl, "#6b7280") for lbl in labels]
    fig = go.Figure(go.Pie(
        labels=labels, values=values, hole=0.55,
        marker=dict(colors=colors), textinfo="label+value",
    ))
    fig.update_layout(title="Open Alerts by Severity", showlegend=True)
    return _style(fig, height=340)


def customer_risk_scatter(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty("No customer data")
    df = df.copy()
    df["risk_score"] = to_numeric_series(df["risk_score"])
    df["total_outstanding"] = to_numeric_series(df["total_outstanding"])
    df["total_invoiced_value"] = to_numeric_series(df.get("total_invoiced_value", pd.Series([0]*len(df))))
    fig = px.scatter(
        df, x="risk_score", y="total_outstanding",
        size="total_invoiced_value", color="behavior_status",
        hover_name="customer_name",
        title="Risk Score vs Outstanding Exposure",
        size_max=40,
        color_discrete_map={
            "CURRENT":      COLORS["success"],
            "OVERDUE":      COLORS["warning"],
            "LIMIT_BREACH": COLORS["danger"],
            "BLACKLISTED":  "#000000",
            "NO_EXPOSURE":  COLORS["muted"],
        },
    )
    fig.update_layout(yaxis_title="Outstanding (USD)", xaxis_title="Risk Score (0–100)")
    return _style(fig, height=420)


def pm_performance_bar(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty("No PM data")
    df = df.copy()
    df["total_invoiced"] = to_numeric_series(df["total_invoiced"])
    df["total_collected"] = to_numeric_series(df["total_collected"])
    df = df.sort_values("total_invoiced", ascending=True).tail(15)
    fig = go.Figure()
    fig.add_bar(name="Invoiced", y=df["full_name"], x=df["total_invoiced"],
                orientation="h", marker_color=COLORS["secondary"])
    fig.add_bar(name="Collected", y=df["full_name"], x=df["total_collected"],
                orientation="h", marker_color=COLORS["success"])
    fig.update_layout(barmode="group", title="Top PMs — Invoiced vs Collected",
                      yaxis_title="", xaxis_title="USD")
    return _style(fig, height=520)
