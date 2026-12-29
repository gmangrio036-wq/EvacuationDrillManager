"""Command Dashboard — high-density ops-slate overview."""
from __future__ import annotations

import streamlit as st

from backend import repository as repo
from backend.simulator import compute_simulation
from ui.charts import evacuation_curve_chart, rollcall_donut_chart
from ui.theme import (
    PALETTE,
    format_ts,
    kpi_card,
    render_event_list,
    render_status_bar,
    render_training_notice,
    section_label,
)

snap = repo.get_dashboard_snapshot()
ad = snap["activeDrill"]

# Hero status strip (single reusable component)
if ad:
    render_status_bar(
        title=f"{ad['type']} Drill In Progress — {ad['name']}",
        detail=f"Facility: {ad['buildingName']} · Active roll call accountability underway.",
        state="active",
        badge="DRILL ACTIVE",
        meta=f"STARTED {format_ts(ad['startedAt'])}",
    )
else:
    render_status_bar(
        title="System Standby — All Facilities Clear",
        detail="No active drill running. Ready for scheduled training exercises or 3D egress simulation.",
        state="safe",
        badge="NORMAL",
        meta=f"{snap['buildings']} BUILDINGS · {snap['people']} REGISTERED",
    )

# 4-column standardized KPI row
k1, k2, k3, k4 = st.columns(4)
with k1:
    kpi_card("Facilities", snap["buildings"], "Configured buildings", delta=f"{snap['simulations']} sims", accent=PALETTE["active"])
with k2:
    kpi_card("Occupants", snap["people"], "Registered roster", delta=f"{snap['needsHelp']} assist", accent=PALETTE["assist"] if snap["needsHelp"] else PALETTE["text"])
with k3:
    kpi_card("Drills Logged", snap["drills"], "Historical sessions", delta="ACTIVE" if ad else "IDLE", accent=PALETTE["text"])
with k4:
    kpi_card(
        "Unmarked Roll Call",
        snap["openRollCall"],
        "Active drill pending" if ad else "No active drill",
        delta="ACTION" if snap["openRollCall"] else "CLEAR",
        accent=PALETTE["assist"] if snap["openRollCall"] else PALETTE["safe"],
    )

st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

# 2-column split: Roll Call donut + Evacuation curve
left_chart, right_chart = st.columns([1, 1.35])

with left_chart:
    counts = repo.get_rollcall_counts(ad["id"] if ad else None)
    st.plotly_chart(rollcall_donut_chart(counts, height=275), width="stretch", config={"displayModeBar": False})

with right_chart:
    buildings = repo.list_buildings()
    if buildings:
        target_b = buildings[0]
        if ad and ad.get("buildingId"):
            match = next((b for b in buildings if b["id"] == ad["buildingId"]), None)
            if match:
                target_b = match
        sim_preview = compute_simulation(
            building=target_b,
            people_records=repo.list_people(),
            scenario="normal",
            people_count=max(10, min(30, snap["people"] or 20)),
        )
        st.plotly_chart(
            evacuation_curve_chart(
                sim_preview["curve"],
                sim_preview["metrics"]["peopleCount"],
                height=275,
                title=f"Projected Egress Curve — {target_b['name']}",
            ),
            width="stretch",
            config={"displayModeBar": False},
        )
    else:
        st.info("Add a building to preview its projected evacuation curve.")

# Compact event feed below
section_label("Recent Operational Events")
render_event_list(repo.list_events(limit=6))
render_training_notice()
