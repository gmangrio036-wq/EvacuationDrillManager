"""Buildings & Floor Maps — CRUD with confirmation modals and empty states."""
from __future__ import annotations

import streamlit as st

from backend import repository as repo
from ui.theme import render_empty_state, render_page_header, render_status_bar, section_label


@st.dialog("Delete Building?")
def confirm_delete_building(building_id: str, name: str) -> None:
    st.write(f"Delete **{name}** and all its floors, rooms, exits, and assembly points?")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Confirm Delete", type="primary", width="stretch"):
            repo.delete_building(building_id)
            st.rerun()
    with c2:
        if st.button("Cancel", width="stretch"):
            st.rerun()


@st.dialog("Delete Floor?")
def confirm_delete_floor(floor_id: str, floor_num: int) -> None:
    st.write(f"Delete **Floor {floor_num}** and its rooms, exits, and assembly points?")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Confirm Delete", type="primary", width="stretch"):
            repo.delete_floor(floor_id)
            st.rerun()
    with c2:
        if st.button("Cancel", width="stretch"):
            st.rerun()


render_page_header(
    "CONFIGURATION / SPATIAL MODEL",
    "Buildings & Floor Maps",
    "Define facility geometry, rooms, exits, and assembly points synced directly to the 3D Simulator.",
)

role = repo.get_active_role()
can_edit = repo.ROLE_PERMS[role]["buildings"]
if not can_edit:
    render_status_bar(
        "Read-Only Role",
        "Switch to Admin in Roles & Database to modify buildings and floor layouts.",
        state="assist",
        badge=role.upper(),
    )

buildings = repo.list_buildings()
col_list, col_edit = st.columns([0.95, 2.05])

with col_list:
    section_label("Facilities")
    selected_idx = 0
    if buildings:
        b_names = [b["name"] for b in buildings]
        selected_name = st.radio("Select facility", b_names, label_visibility="collapsed")
        selected_idx = b_names.index(selected_name)
    else:
        render_empty_state("No facilities", "Create your first building below to begin.")

    with st.expander("Add New Building", expanded=not bool(buildings)):
        with st.form("add_building_form"):
            nb_name = st.text_input("Building name", placeholder="e.g. Tower C", disabled=not can_edit)
            nb_desc = st.text_area("Description", height=64, disabled=not can_edit)
            if st.form_submit_button("Create Building", type="primary", disabled=not can_edit, width="stretch"):
                try:
                    repo.create_building(nb_name, nb_desc)
                    st.success(f"Created '{nb_name}'.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

with col_edit:
    if buildings:
        b = buildings[selected_idx]
        section_label(f"Editing · {b['name']}")

        with st.form(f"edit_bld_{b['id']}"):
            c1, c2 = st.columns([1.15, 2])
            with c1:
                upd_name = st.text_input("Name", value=b["name"], disabled=not can_edit)
            with c2:
                upd_desc = st.text_input("Description", value=b.get("description", ""), disabled=not can_edit)
            s1, s2 = st.columns([1.2, 1])
            with s1:
                save_bld = st.form_submit_button("Save Building", type="primary", disabled=not can_edit, width="stretch")
            with s2:
                add_flr = st.form_submit_button("Add Floor", disabled=not can_edit, width="stretch")
            if save_bld:
                try:
                    repo.update_building(b["id"], upd_name, upd_desc)
                    st.success("Building saved.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            if add_flr:
                repo.add_floor(b["id"])
                st.success("Floor added.")
                st.rerun()

        if st.button("Delete Building", disabled=not can_edit, key=f"del_bld_btn_{b['id']}"):
            confirm_delete_building(b["id"], b["name"])

        section_label("Floors & Spaces")
        for f in b["floors"]:
            flr_title = f.get("label") or f"Floor {f['number']}"
            with st.expander(
                f"Floor {f['number']} — {flr_title} ({len(f['rooms'])} rooms · {len(f['exits'])} exits · {len(f['assembly'])} asm)",
                expanded=True,
            ):
                with st.form(f"edit_flr_{f['id']}"):
                    fl_label = st.text_input("Floor label", value=f.get("label", f"Floor {f['number']}"), disabled=not can_edit)
                    fl_rooms = st.text_input(
                        "Rooms (comma separated)",
                        value=", ".join(r["name"] for r in f["rooms"]),
                        disabled=not can_edit,
                    )
                    fl_exits = st.text_input(
                        "Exits (comma separated)",
                        value=", ".join(x["name"] for x in f["exits"]),
                        disabled=not can_edit,
                    )
                    fl_asm = st.text_input(
                        "Assembly points (comma separated)",
                        value=", ".join(a["name"] for a in f["assembly"]),
                        disabled=not can_edit,
                    )
                    if st.form_submit_button(f"Save Floor {f['number']}", type="primary", disabled=not can_edit):
                        repo.update_floor_layout(
                            f["id"],
                            rooms=fl_rooms.split(","),
                            exits=fl_exits.split(","),
                            assembly_points=fl_asm.split(","),
                            label=fl_label,
                        )
                        st.success(f"Floor {f['number']} saved.")
                        st.rerun()
                if st.button(
                    f"Delete Floor {f['number']}",
                    key=f"del_flr_btn_{f['id']}",
                    disabled=not can_edit or len(b["floors"]) <= 1,
                ):
                    confirm_delete_floor(f["id"], f["number"])
    else:
        render_empty_state("No facility selected", "Add a building in the left rail to configure floors, rooms, and exits.")
