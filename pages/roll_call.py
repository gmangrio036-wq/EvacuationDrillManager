"""Roll Call Station — sticky filters, inline badges, and confirmation modal."""
from __future__ import annotations

import streamlit as st

from backend import repository as repo
from ui.charts import rollcall_donut_chart
from ui.theme import (
    PALETTE,
    kpi_card,
    render_empty_state,
    render_page_header,
    render_status_bar,
    status_badge_html,
)

@st.dialog("Clear Roll Call Statuses?")
def confirm_clear_dialog(drill_id: str) -> None:
    st.write("This resets every occupant's status for the active drill back to **Unmarked**.")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Confirm Clear", type="primary", width="stretch"):
            repo.clear_rollcall(drill_id)
            st.rerun()
    with c2:
        if st.button("Cancel", width="stretch"):
            st.rerun()


render_page_header(
    "OPERATIONS / ACCOUNTABILITY",
    "Roll Call Station",
    "Track occupant status in real time with floor filtering and instant status transitions.",
)

role = repo.get_active_role()
can_edit = repo.ROLE_PERMS[role]["rollcall"]
ad = repo.get_active_drill()

if ad:
    render_status_bar(
        title=f"Active Roll Call — {ad['name']}",
        detail=f"Facility: {ad['buildingName']} · Type: {ad['type']}",
        state="active",
        badge="LIVE",
    )
else:
    render_status_bar(
        title="No Active Drill",
        detail="Start a drill in Drill Control to enable live roll call status updates.",
        state="safe",
        badge="READ-ONLY",
    )

counts = repo.get_rollcall_counts(ad["id"] if ad else None)
k1, k2, k3, k4 = st.columns(4)
with k1:
    kpi_card("Safe", counts["safe"], "Accounted for", delta=f"of {counts['total']}", accent=PALETTE["safe"])
with k2:
    kpi_card("Missing", counts["missing"], "Unaccounted", accent=PALETTE["critical"] if counts["missing"] else PALETTE["text"])
with k3:
    kpi_card("Needs Help", counts["needs-help"], "Assistance needed", accent=PALETTE["assist"] if counts["needs-help"] else PALETTE["text"])
with k4:
    kpi_card("Unmarked", counts["unmarked"], f"{counts['unknown']} unknown", accent=PALETTE["active"] if counts["unmarked"] else PALETTE["safe"])

# Sticky filter bar
st.markdown('<div class="ops-sticky-anchor"></div>', unsafe_allow_html=True)
f1, f2, f3 = st.columns([2.2, 1.4, 0.85])
with f1:
    search = st.text_input("Search", placeholder="Search occupant, building, or room...", label_visibility="collapsed")
with f2:
    buildings = repo.list_buildings()
    floor_options = {"All floors": ""}
    for b in buildings:
        for f in b["floors"]:
            floor_options[f"{b['name']} · Floor {f['number']}"] = f["id"]
    selected_floor_id = floor_options[st.selectbox("Floor", list(floor_options.keys()), label_visibility="collapsed")]
with f3:
    if st.button("Clear Statuses", disabled=not (ad and can_edit), width="stretch"):
        confirm_clear_dialog(ad["id"])

people = repo.list_people()
rc_map = repo.get_rollcall_map(ad["id"]) if ad else {}

q = search.strip().lower()
filtered = [
    p for p in people
    if (not selected_floor_id or p.get("floorId") == selected_floor_id)
    and (not q or q in f"{p['name']} {p['buildingName']} floor {p.get('floorNumber')} {p['roomName']}".lower())
]

col_list, col_chart = st.columns([1.75, 1])

with col_list:
    if not filtered:
        render_empty_state("No matching occupants", "Adjust your search query or floor filter to see registered personnel.")
    for p in filtered:
        cur = rc_map.get(p["id"])
        assist_html = ' <span class="ops-pill assist">Assist</span>' if p["needsHelp"] else ""
        with st.container(border=True):
            info_col, btn_col = st.columns([1.35, 1.65])
            with info_col:
                st.markdown(
                    f"**{p['name']}** {status_badge_html(cur)}{assist_html}",
                    unsafe_allow_html=True,
                )
                st.caption(f"{p['buildingName']} · F{p.get('floorNumber') or '?'} · {p['roomName']}")
            with btn_col:
                b1, b2, b3, b4 = st.columns(4)
                for col_w, st_key, lbl in [
                    (b1, "safe", "Safe"),
                    (b2, "missing", "Missing"),
                    (b3, "needs-help", "Help"),
                    (b4, "unknown", "Unknown"),
                ]:
                    with col_w:
                        if st.button(
                            lbl,
                            key=f"rc_{p['id']}_{st_key}",
                            type="primary" if cur == st_key else "secondary",
                            disabled=not (ad and can_edit),
                            width="stretch",
                        ):
                            repo.set_rollcall_status(ad["id"], p["id"], st_key)
                            st.rerun()

with col_chart:
    st.plotly_chart(rollcall_donut_chart(counts, height=280), width="stretch", config={"displayModeBar": False})
