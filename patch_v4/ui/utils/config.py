"""UI-wide constants and configuration."""
import os

APP_NAME    = "TRIG Platform"
APP_TAGLINE = "Telecom Revenue Intelligence & Governance"
APP_ICON    = "📊"

API_BASE_URL = os.getenv("STREAMLIT_API_BASE_URL", "http://localhost:8000/api/v1")
