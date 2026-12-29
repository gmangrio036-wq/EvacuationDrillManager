"""EvacCommand 3D — Aerospace / Civil Ops-Slate Evacuation Drill Manager.

Run with:
    streamlit run Home.py
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="EvacCommand 3D",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

from backend.database import ensure_db  # noqa: E402
from ui.theme import inject_theme, render_sidebar_chrome, render_telemetry_strip  # noqa: E402

ensure_db()
inject_theme()
render_sidebar_chrome()

# Persistent compact top telemetry strip (DB engine, role, live drill timer)
render_telemetry_strip()

pages = {
    "Command": [
        st.Page("pages/dashboard.py", title="Dashboard", icon="📡", default=True),
        st.Page("pages/simulator_3d.py", title="3D Simulator", icon="🧊"),
    ],
    "Operations": [
        st.Page("pages/drill_control.py", title="Drill Control", icon="🚨"),
        st.Page("pages/roll_call.py", title="Roll Call", icon="✅"),
        st.Page("pages/instructions.py", title="Instructions", icon="📋"),
    ],
    "Configuration": [
        st.Page("pages/buildings_manager.py", title="Buildings & Maps", icon="🏢"),
        st.Page("pages/people_registry.py", title="People Registry", icon="👥"),
    ],
    "System": [
        st.Page("pages/reports_logs.py", title="Reports & Logs", icon="📊"),
        st.Page("pages/roles_database.py", title="Roles & Database", icon="🗄️"),
    ],
}

nav = st.navigation(pages)
nav.run()
