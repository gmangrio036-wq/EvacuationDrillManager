"""Emergency Instructions — ops-slate procedure editor."""
from __future__ import annotations

import streamlit as st

from backend import repository as repo
from ui.theme import render_page_header, render_status_bar, section_label

render_page_header(
    "OPERATIONS / SOP",
    "Emergency Instructions",
    "Maintain general or facility-specific evacuation procedures persisted in the database.",
)

role = repo.get_active_role()
can_edit = repo.ROLE_PERMS[role]["instructions"]
if not can_edit:
    render_status_bar(
        "Read-Only Role",
        "Switch to Admin in Roles & Database to edit emergency instructions.",
        state="assist",
        badge=role.upper(),
    )

buildings = repo.list_buildings()
opts = {"General (all facilities)": None}
for b in buildings:
    opts[b["name"]] = b["id"]

choice = st.selectbox("Procedure Scope", list(opts.keys()))
b_id = opts[choice]
current_text = repo.get_instruction(b_id)

col_edit, col_prev = st.columns([1.25, 1])
with col_edit:
    section_label("Editor")
    with st.form("instr_form"):
        new_text = st.text_area(
            "Instructions (Markdown supported)",
            value=current_text,
            height=320,
            disabled=not can_edit,
            label_visibility="collapsed",
        )
        if st.form_submit_button("Save Instructions", type="primary", disabled=not can_edit):
            repo.save_instruction(new_text, b_id)
            st.success(f"Saved procedure for **{choice}**.")
            st.rerun()

with col_prev:
    section_label("Live Preview")
    with st.container(border=True):
        st.markdown(current_text or "_No instructions configured for this scope yet._")
