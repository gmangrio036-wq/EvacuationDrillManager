"""3D Evacuation Simulator — viewport-first full-bleed layout with collapsible inspector."""
from __future__ import annotations

import hashlib
import pandas as pd
import streamlit as st

from backend import repository as repo
from backend.simulator import compute_simulation
from ui.charts import evacuation_curve_chart, exit_utilization_chart
from ui.sim3d_component import render_3d_simulator
from ui.theme import (
    PALETTE,
    kpi_card,
    render_empty_state,
    render_page_header,
    render_training_notice,
    section_label,
)

buildings = repo.list_buildings()
if not buildings:
    render_page_header("COMMAND / SPATIAL", "3D Evacuation Simulator", "Deterministic Three.js egress viewport.")
    render_empty_state("No buildings configured", "Create a building in Buildings & Maps before running a 3D simulation.")
    st.stop()

b_map = {b["name"]: b for b in buildings}

# Compact header + collapsible inspector toggle
hdr_col, toggle_col = st.columns([3.4, 1.0])
with hdr_col:
    render_page_header(
        "COMMAND / SPATIAL",
        "3D Evacuation Simulator",
        "Offline Three.js WebGL viewport driven by live database geometry and deterministic Python pathfinding.",
    )
with toggle_col:
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    show_inspector = st.toggle("Inspector Drawer", value=True)

# Defaults kept in session state for stability
st.session_state.setdefault("sim_building", list(b_map.keys())[0])
if st.session_state["sim_building"] not in b_map:
    st.session_state["sim_building"] = list(b_map.keys())[0]
st.session_state.setdefault("sim_scenario", "Normal Drill")
st.session_state.setdefault("sim_people_count", 20)
st.session_state.setdefault("sim_blocked_choice", "None (all open)")

# Viewport-first split: full-bleed 3D canvas + optional compact right inspector drawer
if show_inspector:
    col_view, col_drawer = st.columns([3.1, 1.05], gap="small")
else:
    col_view = st.container()
    col_drawer = None

if col_drawer is not None:
    with col_drawer:
        with st.container(border=True):
            section_label("Scenario Inspector")
            sel_b_name = st.selectbox("Facility", list(b_map.keys()), key="sim_building")
            building = b_map[sel_b_name]

            scenario_label = st.selectbox(
                "Scenario",
                ["Normal Drill", "Blocked Exit", "High Occupancy (30+)"],
                key="sim_scenario",
            )
            scenario_key = {
                "Normal Drill": "normal",
                "Blocked Exit": "blocked",
                "High Occupancy (30+)": "more",
            }[scenario_label]

            exit_opts: dict[str, str | None] = {"None (all open)": None}
            for f in building.get("floors", []):
                for ex in f.get("exits", []):
                    exit_opts[f"{ex['name']} (F{f['number']})"] = ex["id"]

            cur_block = st.session_state["sim_blocked_choice"]
            if cur_block not in exit_opts:
                cur_block = "None (all open)"
                st.session_state["sim_blocked_choice"] = cur_block

            block_choice = st.selectbox("Block Exit", list(exit_opts.keys()), key="sim_blocked_choice")
            blocked_exit_id = exit_opts[block_choice]
            if scenario_key == "normal" and blocked_exit_id:
                scenario_key = "blocked"

            people_count = st.slider(
                "Occupants",
                min_value=1,
                max_value=60,
                key="sim_people_count",
            )

            sim_result = compute_simulation(
                building=building,
                people_records=repo.list_people(),
                scenario=scenario_key,
                people_count=people_count,
                blocked_exit_id=blocked_exit_id,
            )
            metrics = sim_result["metrics"]

            det_seed = hashlib.sha1(
                f"{building['id']}|{scenario_key}|{blocked_exit_id or 'none'}|{metrics['peopleCount']}".encode()
            ).hexdigest()[:8]

            st.caption(f"Deterministic Seed: `{det_seed}`")
            st.caption(f"Blocked: **{sim_result['blockedExitName'] or 'None'}**")
            st.caption(f"Est. Clear Time: **{metrics['totalTimeSec']} s**")
            st.caption(f"Mean ETA: **{metrics['avgTimeSec']} s**")
else:
    building = b_map[st.session_state["sim_building"]]
    scenario_label = st.session_state["sim_scenario"]
    scenario_key = {
        "Normal Drill": "normal",
        "Blocked Exit": "blocked",
        "High Occupancy (30+)": "more",
    }[scenario_label]
    exit_opts = {"None (all open)": None}
    for f in building.get("floors", []):
        for ex in f.get("exits", []):
            exit_opts[f"{ex['name']} (F{f['number']})"] = ex["id"]
    blocked_exit_id = exit_opts.get(st.session_state["sim_blocked_choice"])
    if scenario_key == "normal" and blocked_exit_id:
        scenario_key = "blocked"
    people_count = st.session_state["sim_people_count"]
    sim_result = compute_simulation(
        building=building,
        people_records=repo.list_people(),
        scenario=scenario_key,
        people_count=people_count,
        blocked_exit_id=blocked_exit_id,
    )
    metrics = sim_result["metrics"]
    det_seed = hashlib.sha1(
        f"{building['id']}|{scenario_key}|{blocked_exit_id or 'none'}|{metrics['peopleCount']}".encode()
    ).hexdigest()[:8]

# Full-bleed viewport (~72-78vh on 1440x900 / 1280x800 desktops)
with col_view:
    render_3d_simulator(sim_result, height=620)

# Below-the-fold: Save Run + KPI strip + Charts + Route inspector
st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
act1, act2 = st.columns([1.1, 3.1])
with act1:
    if st.button("Save Run to DB", type="primary", width="stretch"):
        eta_summary = f"total={metrics['totalTimeSec']}s|avg={metrics['avgTimeSec']}s|seed={det_seed}"
        blocked_tag = sim_result["blockedExitName"] or "None"
        repo.save_simulation_run(
            building_id=building["id"],
            building_name=building["name"],
            scenario=f"{scenario_label} [{det_seed}]",
            blocked_exit_name=blocked_tag,
            people_count=metrics["peopleCount"],
            total_time_sec=metrics["totalTimeSec"],
            evacuated_count=metrics["evacuatedCount"],
            stuck_count=metrics["stuckCount"],
            busiest_exit=f"{metrics['busiestExit']} ({eta_summary})",
        )
        st.success(f"Snapshot saved (seed `{det_seed}`). View in **Reports & Logs**.")
with act2:
    render_training_notice()

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
k1, k2, k3, k4 = st.columns(4)
with k1:
    kpi_card("Est. Clear Time", f"{metrics['totalTimeSec']} s", f"Mean ETA {metrics['avgTimeSec']} s", delta=f"seed {det_seed}", accent=PALETTE["active"])
with k2:
    kpi_card("Evacuated", f"{metrics['evacuatedCount']}/{metrics['peopleCount']}", "Reached assembly point", delta=f"{round(metrics['evacuatedCount'] / max(1, metrics['peopleCount']) * 100)}%", accent=PALETTE["safe"])
with k3:
    kpi_card("Blocked / Stuck", metrics["stuckCount"], sim_result["blockedExitName"] or "All exits open", accent=PALETTE["critical"] if metrics["stuckCount"] else PALETTE["safe"])
with k4:
    kpi_card("Busiest Exit", metrics["busiestExit"], "Primary egress load", accent=PALETTE["assist"])

c1, c2 = st.columns([1.25, 1])
with c1:
    st.plotly_chart(evacuation_curve_chart(sim_result["curve"], metrics["peopleCount"]), width="stretch", config={"displayModeBar": False})
with c2:
    st.plotly_chart(exit_utilization_chart(metrics["exitBreakdown"]), width="stretch", config={"displayModeBar": False})

with st.expander("Occupant Route Telemetry & ETAs"):
    df_routes = pd.DataFrame([
        {
            "Occupant": p["name"],
            "Source": "Roster" if p["isRegistered"] else "Sim",
            "Floor": f"F{p['floor']}",
            "Origin": p["roomName"],
            "Exit": p["exitName"],
            "Assist": "Yes" if p["needsHelp"] else "No",
            "Speed (m/s)": p["speed"],
            "Dist (m)": p["routeLength"],
            "ETA (s)": p["etaSec"] if p["etaSec"] is not None else "STUCK",
        }
        for p in sim_result["people"]
    ])
    st.dataframe(df_routes, width="stretch", hide_index=True)
