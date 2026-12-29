"""Reports & Event Log — deterministic simulation snapshots, drills, and exports."""
from __future__ import annotations

import json
import pandas as pd
import streamlit as st

from backend import repository as repo
from ui.theme import format_ts, render_empty_state, render_event_list, render_page_header, section_label

render_page_header(
    "SYSTEM / TELEMETRY & AUDIT",
    "Reports & Event Log",
    "Inspect completed drills, deterministic 3D simulation snapshots, audit events, and exportable reports.",
)

drills = repo.list_drills()
ad = repo.get_active_drill()
focus_drill = ad or (drills[0] if drills else None)

section_label("Latest Drill Summary")
if focus_drill:
    counts = repo.get_rollcall_counts(focus_drill["id"])
    summary_md = f"""# Evacuation Drill Summary
- **Drill Name:** {focus_drill['name']}
- **Type:** {focus_drill['type']}
- **Facility:** {focus_drill['buildingName']}
- **Started:** {format_ts(focus_drill['startedAt'])}
- **Ended:** {format_ts(focus_drill['endedAt']) if focus_drill['endedAt'] else 'Running'}
- **Duration:** {focus_drill['duration'] or 'In progress'}
- **Roll Call:** Safe {counts['safe']} | Missing {counts['missing']} | Needs help {counts['needs-help']} | Unknown {counts['unknown']} | Unmarked {counts['unmarked']} (total {counts['total']})

*Training and simulation record — fictional data only.*
"""
    with st.container(border=True):
        st.markdown(summary_md)
        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button(
                "Download Summary (.md)",
                data=summary_md,
                file_name="drill_summary.md",
                mime="text/markdown",
                width="stretch",
            )
        with dl2:
            st.download_button(
                "Export Full Snapshot (.json)",
                data=json.dumps(repo.export_all_data(), indent=2),
                file_name="evac_drill_export.json",
                mime="application/json",
                width="stretch",
            )
else:
    render_empty_state("No drills recorded", "Start a drill in Drill Control to generate a printable summary.")

tab_sims, tab_drills, tab_events = st.tabs(["3D Simulation Snapshots", "Drill History", "Event Log"])

with tab_sims:
    runs = repo.list_simulation_runs(limit=50)
    if runs:
        rows = []
        for r in runs:
            scenario_raw = r["scenario"]
            seed = "—"
            if "[" in scenario_raw and scenario_raw.endswith("]"):
                seed = scenario_raw.split("[")[-1].rstrip("]")
            rows.append({
                "Timestamp": format_ts(r["createdAt"]),
                "Facility": r["buildingName"],
                "Seed": seed,
                "Scenario": scenario_raw,
                "Blocked Exits": r["blockedExit"] or "None",
                "Occupants": r["peopleCount"],
                "Evacuated": r["evacuatedCount"],
                "Stuck": r["stuckCount"],
                "ETA Summary": f"{r['totalTimeSec']}s total",
                "Busiest Exit / Metadata": r["busiestExit"],
            })
        df_s = pd.DataFrame(rows)
        st.dataframe(df_s, width="stretch", hide_index=True)
        st.download_button(
            "Download Snapshots (.csv)",
            data=df_s.to_csv(index=False),
            file_name="simulation_snapshots.csv",
            mime="text/csv",
        )
    else:
        render_empty_state("No saved simulation snapshots", "Open the 3D Simulator and click Save Run to DB to archive deterministic telemetry.")

with tab_drills:
    if drills:
        df_d = pd.DataFrame([
            {
                "Name": d["name"],
                "Type": d["type"],
                "Facility": d["buildingName"],
                "State": "Active" if d["isActive"] else "Completed",
                "Started": format_ts(d["startedAt"]),
                "Ended": format_ts(d["endedAt"]) if d["endedAt"] else "—",
                "Duration": d["duration"] or "—",
            }
            for d in drills
        ])
        st.dataframe(df_d, width="stretch", hide_index=True)
        st.download_button(
            "Download Drill History (.csv)",
            data=df_d.to_csv(index=False),
            file_name="drill_history.csv",
            mime="text/csv",
        )
    else:
        render_empty_state("No drill records", "Historical drill runs will appear here once recorded.")

with tab_events:
    c1, c2 = st.columns([3.2, 0.9])
    with c2:
        role = repo.get_active_role()
        if st.button("Clear Log", disabled=not repo.ROLE_PERMS[role]["data"], width="stretch"):
            repo.clear_events()
            st.rerun()
    render_event_list(repo.list_events(limit=100))
