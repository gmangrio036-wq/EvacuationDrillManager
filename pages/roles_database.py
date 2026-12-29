"""Roles & Database Settings — PostgreSQL engine switcher and reset modal."""
from __future__ import annotations

import json
import streamlit as st

from backend import repository as repo
from backend.config import get_database_url
from backend.database import get_db_info, init_db, test_postgres_connection
from ui.theme import render_page_header, render_status_bar, section_label


@st.dialog("Reset Entire Database?")
def confirm_reset_db() -> None:
    st.write("This permanently wipes all facilities, people, drills, roll call records, and snapshots, then restores fictional defaults.")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Confirm Reset", type="primary", width="stretch"):
            repo.reset_database()
            st.rerun()
    with c2:
        if st.button("Cancel", width="stretch"):
            st.rerun()


render_page_header(
    "SYSTEM / ADMINISTRATION",
    "Roles & Database Settings",
    "Configure training access roles, inspect PostgreSQL connectivity, export backups, or restore defaults.",
)

# Role switch
section_label("Training Role Switch")
st.caption("Simulated permission aid only — not production authentication.")

role_defs = [
    ("admin", "Admin", "Full CRUD across drills, roll call, buildings, roster, instructions, and DB tools."),
    ("warden", "Warden", "Operations access: start/end drills and update roll call accountability."),
    ("occupant", "Occupant", "Read-only: inspect dashboard, maps, instructions, and 3D simulator."),
]
active_role = repo.get_active_role()
cols = st.columns(3)
for col, (rid, rname, rdesc) in zip(cols, role_defs):
    with col:
        with st.container(border=True):
            st.markdown(f"**{rname}**")
            st.caption(rdesc)
            if st.button(
                "Active Role" if active_role == rid else f"Switch to {rname}",
                key=f"role_{rid}",
                type="primary" if active_role == rid else "secondary",
                width="stretch",
            ):
                repo.set_active_role(rid)
                st.rerun()

# Database engine panel
section_label("Database Engine Connectivity")
db_info = get_db_info()

if db_info.get("is_postgres"):
    render_status_bar(
        "PostgreSQL Connected",
        f"Active target: {db_info.get('target')}",
        state="safe",
        badge="POSTGRESQL",
    )
else:
    render_status_bar(
        "SQLite Fallback Active",
        f"PostgreSQL unreachable ({db_info.get('target')}). Update DATABASE_URL once PostgreSQL is running.",
        state="assist",
        badge="FALLBACK",
    )

with st.expander("Test or Switch DATABASE_URL", expanded=not bool(db_info.get("is_postgres"))):
    test_url = st.text_input("DATABASE_URL", value=get_database_url())
    tc1, tc2 = st.columns(2)
    with tc1:
        if st.button("Test Connection", width="stretch"):
            ok, msg = test_postgres_connection(test_url)
            if ok:
                st.success(f"Connected successfully:\n\n`{msg}`")
            else:
                st.error(f"Connection failed:\n\n`{msg}`")
    with tc2:
        if st.button("Switch Active Engine", type="primary", width="stretch"):
            try:
                info = init_db(force_url=test_url)
                st.success(f"Switched active engine to `{info['dialect']}` ({info['target']}).")
                st.rerun()
            except Exception as exc:
                st.error(f"Switch failed: {exc}")

# Data management
section_label("Backup & Reset")
can_data = repo.ROLE_PERMS[active_role]["data"]
dc1, dc2 = st.columns(2)
with dc1:
    st.download_button(
        "Export Database Backup (.json)",
        data=json.dumps(repo.export_all_data(), indent=2),
        file_name="evac_drill_backup.json",
        mime="application/json",
        width="stretch",
        disabled=not can_data,
    )
with dc2:
    if st.button("Reset Database to Defaults", disabled=not can_data, width="stretch"):
        confirm_reset_db()
