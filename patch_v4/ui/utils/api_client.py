"""HTTP client for the FastAPI backend.

Supports BOTH access patterns:
    - Function calls:  api.login(...), api.list_branches(), etc.
    - Singleton:       client.login(...), client.get(...), client.post(...)
    - APP_NAME constant for any code that imports it from here
"""
from __future__ import annotations

import os
from typing import Any

import httpx
import streamlit as st


# Re-exports so the old `from ui.utils.config import APP_NAME` style ALSO works
APP_NAME = "TRIG Platform"


# ─── Settings ─────────────────────────────────────────────────
def api_base() -> str:
    return os.getenv("STREAMLIT_API_BASE_URL", "http://localhost:8000/api/v1")


# Hardened timeouts — connect: 5s, read: 60s, write: 30s, pool: 5s
_DEFAULT_TIMEOUT = httpx.Timeout(connect=5.0, read=60.0, write=30.0, pool=5.0)
_UPLOAD_TIMEOUT  = httpx.Timeout(connect=5.0, read=120.0, write=60.0, pool=5.0)


def _headers() -> dict[str, str]:
    token = st.session_state.get("access_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


class APIError(Exception):
    pass


# ─── Singleton client (NEW STYLE) ─────────────────────────────
class APIClient:
    """OO-style client. Use `from ui.utils.api_client import client`."""

    def __init__(self, base_url: str | None = None):
        self._base = (base_url or api_base()).rstrip("/")

    @property
    def base_url(self) -> str:
        return self._base

    def _url(self, path: str) -> str:
        return f"{self._base}{path}"

    def _check_auth(self, r: httpx.Response) -> None:
        if r.status_code == 401:
            st.session_state.pop("access_token", None)
            st.error("Session expired — please log in again")
            st.rerun()

    def login(self, username: str, password: str) -> dict[str, Any]:
        r = httpx.post(
            self._url("/auth/login"),
            json={"username": username, "password": password},
            timeout=_DEFAULT_TIMEOUT,
        )
        r.raise_for_status()
        return r.json()

    def get(self, path: str, params: dict | None = None) -> Any:
        r = httpx.get(self._url(path), headers=_headers(), params=params, timeout=_DEFAULT_TIMEOUT)
        self._check_auth(r)
        r.raise_for_status()
        return r.json()

    def post(self, path: str, json: dict | None = None) -> Any:
        r = httpx.post(self._url(path), headers=_headers(), json=json, timeout=_DEFAULT_TIMEOUT)
        self._check_auth(r)
        r.raise_for_status()
        return r.json()

    def patch(self, path: str, json: dict | None = None) -> Any:
        r = httpx.patch(self._url(path), headers=_headers(), json=json, timeout=_DEFAULT_TIMEOUT)
        self._check_auth(r)
        r.raise_for_status()
        return r.json()

    def post_file(self, path: str, files: dict, data: dict | None = None) -> Any:
        r = httpx.post(
            self._url(path), headers=_headers(),
            files=files, data=data, timeout=_UPLOAD_TIMEOUT,
        )
        self._check_auth(r)
        r.raise_for_status()
        return r.json()


# Singleton — what `from ui.utils.api_client import client` returns
client = APIClient()


# ─── Function-style helpers (OLD STYLE - kept for backward compat) ─────
def _request(method: str, path: str, **kwargs) -> Any:
    url = f"{api_base()}{path}"
    headers = _headers()
    kwargs.setdefault("timeout", _DEFAULT_TIMEOUT)
    headers.update(kwargs.pop("headers", {}))
    r = httpx.request(method, url, headers=headers, **kwargs)
    if r.status_code == 401:
        st.session_state.pop("access_token", None)
        raise APIError("Session expired")
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except Exception:
            detail = r.text
        raise APIError(f"{r.status_code}: {detail}")
    return r.json() if r.content else None


def login(username: str, password: str) -> dict:
    return _request("POST", "/auth/login", json={"username": username, "password": password})


def me() -> dict:
    return _request("GET", "/auth/me")


def list_branches() -> list[dict]:
    return _request("GET", "/reference/branches")


def list_customers() -> list[dict]:
    return _request("GET", "/reference/customers")


def list_pms() -> list[dict]:
    return _request("GET", "/reference/pms")


def list_countries() -> list[dict]:
    return _request("GET", "/reference/countries")


def executive_kpis() -> dict:
    return _request("GET", "/analytics/executive/kpis")


def aging(branch_id: str | None = None, limit: int = 500) -> list[dict]:
    params: dict = {"limit": limit}
    if branch_id:
        params["branch_id"] = branch_id
    return _request("GET", "/analytics/aging", params=params)


def aging_summary(branch_id: str | None = None) -> list[dict]:
    params = {"branch_id": branch_id} if branch_id else None
    return _request("GET", "/analytics/aging/summary", params=params)


def aging_type_b(branch_id: str | None = None) -> list[dict]:
    params = {"branch_id": branch_id} if branch_id else None
    return _request("GET", "/analytics/aging/type-b", params=params)


def funnel(branch_id: str | None = None) -> list[dict]:
    params = {"branch_id": branch_id} if branch_id else None
    return _request("GET", "/analytics/funnel", params=params)


def funnel_consolidated() -> dict:
    return _request("GET", "/analytics/funnel/consolidated")


def branch_performance(branch_id: str | None = None) -> list[dict]:
    params = {"branch_id": branch_id} if branch_id else None
    return _request("GET", "/analytics/branch-performance", params=params)


def customer_behavior(customer_id: str | None = None) -> list[dict]:
    params = {"customer_id": customer_id} if customer_id else None
    return _request("GET", "/analytics/customer-behavior", params=params)


def top_risk_customers(limit: int = 10) -> list[dict]:
    return _request("GET", "/analytics/customer-behavior/top-risk", params={"limit": limit})


def pm_performance(pm_id: str | None = None) -> list[dict]:
    params = {"pm_id": pm_id} if pm_id else None
    return _request("GET", "/analytics/pm-performance", params=params)


def alerts(status: str = "OPEN", severity: str | None = None, branch_id: str | None = None) -> list[dict]:
    params: dict = {"status": status, "limit": 500}
    if severity:
        params["severity"] = severity
    if branch_id:
        params["branch_id"] = branch_id
    return _request("GET", "/compliance/alerts", params=params)


def alert_summary() -> dict:
    return _request("GET", "/compliance/summary")


def trigger_scan() -> dict:
    return _request("POST", "/compliance/scan")


def update_alert(alert_id: str, status: str, **kwargs) -> dict:
    body = {"status": status, **kwargs}
    return _request("PATCH", f"/compliance/alerts/{alert_id}", json=body)


def upload_file(file_bytes: bytes, file_name: str, target_table: str, source_system: str | None = None) -> dict:
    files = {"file": (file_name, file_bytes)}
    data = {"target_table": target_table}
    if source_system:
        data["source_system"] = source_system
    return _request("POST", "/uploads/", files=files, data=data, timeout=_UPLOAD_TIMEOUT)


def list_batches(limit: int = 50) -> list[dict]:
    return _request("GET", "/uploads/batches", params={"limit": limit})


def list_insights(status: str = "NEW") -> list[dict]:
    return _request("GET", "/ai/insights", params={"status": status, "limit": 100})


def generate_branch_insight(branch_id: str) -> dict:
    return _request("POST", f"/ai/insights/branch/{branch_id}")


def generate_customer_insight(customer_id: str) -> dict:
    return _request("POST", f"/ai/insights/customer/{customer_id}")


def explain_alert(alert_id: str) -> dict:
    return _request("POST", f"/ai/explain/alert/{alert_id}")
