"""People Registry — sticky filter bar, inline badges, and delete modal."""
from __future__ import annotations

import streamlit as st

from backend import repository as repo
from ui.theme import render_empty_state, render_page_header, render_status_bar, section_label


@st.dialog("Remove Occupant?")
def confirm_delete_person(person_id: str, name: str) -> None:
    st.write(f"Remove **{name}** from the registry? Their past roll call records will also be cleared.")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Confirm Remove", type="primary", width="stretch"):
            repo.delete_person(person_id)
            st.rerun()
    with c2:
        if st.button("Cancel", width="stretch"):
            st.rerun()


render_page_header(
    "CONFIGURATION / ROSTER",
    "People Registry",
    "Assign occupants to facilities, floors, and rooms for live roll call and 3D evacuation placement.",
)

role = repo.get_active_role()
can_edit = repo.ROLE_PERMS[role]["people"]
if not can_edit:
    render_status_bar(
        "Read-Only Role",
        "Switch to Admin in Roles & Database to add or remove occupants.",
        state="assist",
        badge=role.upper(),
    )

buildings = repo.list_buildings()
col_add, col_list = st.columns([0.95, 1.9])

with col_add:
    section_label("Register Occupant")
    with st.container(border=True):
        b_map = {b["name"]: b for b in buildings}
        sel_b = b_map.get(st.selectbox("Building", list(b_map.keys()) if b_map else ["None"], disabled=not can_edit))
        floors = sel_b["floors"] if sel_b else []
        f_map = {f"Floor {f['number']} ({f.get('label', '')})": f for f in floors}
        sel_f = f_map.get(st.selectbox("Floor", list(f_map.keys()) if f_map else ["None"], disabled=not can_edit))
        rooms = sel_f["rooms"] if sel_f else []
        r_map = {r["name"]: r for r in rooms}
        sel_r = r_map.get(st.selectbox("Room", list(r_map.keys()) if r_map else ["None"], disabled=not can_edit))

        with st.form("add_person_form"):
            p_name = st.text_input("Full name", placeholder="e.g. Taylor S.", disabled=not can_edit)
            p_role = st.selectbox("Role", ["Occupant", "Warden", "Visitor"], disabled=not can_edit)
            p_help = st.checkbox("Needs evacuation assistance", disabled=not can_edit)
            if st.form_submit_button("Add Occupant", type="primary", disabled=not can_edit, width="stretch"):
                try:
                    repo.create_person(
                        name=p_name,
                        role=p_role,
                        building_id=sel_b["id"] if sel_b else None,
                        floor_id=sel_f["id"] if sel_f else None,
                        room_id=sel_r["id"] if sel_r else None,
                        needs_help=p_help,
                    )
                    st.success(f"Added '{p_name}'.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

with col_list:
    section_label("Registered Roster")
    st.markdown('<div class="ops-sticky-anchor"></div>', unsafe_allow_html=True)
    sf1, sf2 = st.columns([2, 1])
    with sf1:
        q = st.text_input("Filter roster", placeholder="Search by name, role, or room...", label_visibility="collapsed").strip().lower()
    with sf2:
        only_assist = st.checkbox("Assist only")

    people = repo.list_people()
    filtered = [
        p for p in people
        if (not only_assist or p["needsHelp"])
        and (not q or q in f"{p['name']} {p['role']} {p['buildingName']} {p['roomName']}".lower())
    ]

    if not filtered:
        render_empty_state("No occupants found", "Adjust your filters or add a new occupant using the form.")
    for p in filtered:
        role_cls = "active" if p["role"] == "Warden" else ""
        assist_html = ' <span class="ops-pill assist">Needs Assist</span>' if p["needsHelp"] else ""
        with st.container(border=True):
            c1, c2, c3 = st.columns([2.2, 0.9, 0.8])
            with c1:
                st.markdown(
                    f'**{p["name"]}** <span class="ops-pill {role_cls}">{p["role"]}</span>{assist_html}',
                    unsafe_allow_html=True,
                )
                st.caption(f"{p['buildingName']} · F{p.get('floorNumber') or '?'} · {p['roomName']}")
            with c2:
                new_val = st.checkbox("Assist", value=p["needsHelp"], key=f"nh_{p['id']}", disabled=not can_edit)
                if new_val != p["needsHelp"]:
                    repo.update_person_needs_help(p["id"], new_val)
                    st.rerun()
            with c3:
                if st.button("Remove", key=f"del_p_{p['id']}", disabled=not can_edit, width="stretch"):
                    confirm_delete_person(p["id"], p["name"])
