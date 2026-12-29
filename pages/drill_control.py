"""Drill Control Center — start/end training drills with confirmation."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from backend import repository as repo
from ui.theme import (
    format_ts,
    render_empty_state,
    render_page_header,
    render_status_bar,
    render_training_notice,
    section_label,
)

render_page_header(
    "OPERATIONS / DISPATCH",
    "Drill Control Center",
    "Initiate and conclude scheduled training drills with explicit confirmation and audit logging.",
)

role = repo.get_active_role()
can_drill = repo.ROLE_PERMS[role]["drill"]
ad = repo.get_active_drill()

if not can_drill:
    render_status_bar(
        "Read-Only Role",
        "Switch to Admin or Warden in Roles & Database to start or end drills.",
        state="assist",
        badge=role.upper(),
    )

buildings = repo.list_buildings()
b_opts = {b["name"]: b["id"] for b in buildings}

col_form, col_state = st.columns([1.15, 1])

with col_form:
    section_label("Launch Drill")
    with st.container(border=True):
        with st.form("start_drill_form"):
            d_name = st.text_input("Drill name", value="Q4 Evacuation Drill", disabled=bool(ad) or not can_drill)
            d_type = st.selectbox("Drill type", ["Evacuation", "Fire", "Lockdown", "Earthquake", "Other"], disabled=bool(ad) or not can_drill)
            d_bname = st.selectbox("Target facility", list(b_opts.keys()) if b_opts else ["No facilities"], disabled=bool(ad) or not can_drill)
            d_notes = st.text_area("Scenario notes", placeholder="Optional objectives or simulated hazards...", height=76, disabled=bool(ad) or not can_drill)
            confirmed = st.checkbox("Confirm training drill (no live alerts transmitted).", disabled=bool(ad) or not can_drill)
            if st.form_submit_button("Start Drill", type="primary", disabled=bool(ad) or not can_drill, width="stretch"):
                if not confirmed:
                    st.error("Check the training confirmation box before starting.")
                else:
                    try:
                        repo.start_drill(d_name, d_type, b_opts.get(d_bname), d_notes)
                        st.success(f"Drill '{d_name}' started.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

with col_state:
    section_label("Active Session State")
    if ad:
        render_status_bar(
            title=f"{ad['name']} ({ad['type']})",
            detail=f"Facility: {ad['buildingName']} · Started {format_ts(ad['startedAt'])}",
            state="active",
            badge="RUNNING",
        )
        counts = repo.get_rollcall_counts(ad["id"])
        marked = counts["total"] - counts["unmarked"]
        st.progress(0.0 if counts["total"] == 0 else marked / counts["total"], text=f"Roll call marked: {marked}/{counts['total']}")
        confirm_end = st.checkbox("Confirm concluding this drill and returning to Standby", disabled=not can_drill)
        if st.button("End Active Drill", type="primary", disabled=not (can_drill and confirm_end), width="stretch"):
            repo.end_drill(ad["id"])
            st.success("Drill concluded.")
            st.rerun()
    else:
        render_status_bar(
            title="Standby — No Active Drill",
            detail="Complete the launch form on the left to begin a new training session.",
            state="safe",
            badge="NORMAL",
        )
    render_training_notice()

section_label("Drill History")
drills = repo.list_drills()
if drills:
    df = pd.DataFrame([
        {
            "Name": d["name"],
            "Type": d["type"],
            "Facility": d["buildingName"],
            "State": "ACTIVE" if d["isActive"] else "Completed",
            "Started": format_ts(d["startedAt"]),
            "Ended": format_ts(d["endedAt"]) if d["endedAt"] else "—",
            "Duration": d["duration"] or "—",
        }
        for d in drills
    ])
    st.dataframe(df, width="stretch", hide_index=True)
else:
    render_empty_state("No drills logged", "Completed and active drills will appear here chronologically.")
