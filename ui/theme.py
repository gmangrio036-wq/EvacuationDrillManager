"""Ops-slate command-center design system & reusable UI components for EvacCommand 3D.

Hierarchy:
  - Canvas:          #0B0F17
  - Elevated panels: #111827
  - Hairline border: 1px solid rgba(148, 163, 184, 0.16)
  - Semantic states: Safe/Normal #10B981 | Active/Evac #38BDF8 | Assist #F59E0B | Critical #EF4444
  - Typography:      Inter (UI) + JetBrains Mono (tabular-nums telemetry)
"""
from __future__ import annotations

import html
from datetime import datetime, timezone
import streamlit as st

from backend import repository as repo
from backend.database import get_db_info

# Semantic palette constants (shared with charts & 3D simulator)
PALETTE = {
    "canvas": "#0B0F17",
    "panel": "#111827",
    "panel_alt": "#0E1524",
    "border": "rgba(148, 163, 184, 0.16)",
    "border_strong": "rgba(148, 163, 184, 0.28)",
    "text": "#F1F5F9",
    "muted": "#94A3B8",
    "dim": "#64748B",
    "safe": "#10B981",
    "active": "#38BDF8",
    "assist": "#F59E0B",
    "critical": "#EF4444",
}

OPS_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {
  --bg-canvas: #0B0F17;
  --bg-panel: #111827;
  --bg-panel-alt: #0E1524;
  --border-hairline: rgba(148, 163, 184, 0.16);
  --border-strong: rgba(148, 163, 184, 0.28);
  --text-primary: #F1F5F9;
  --text-muted: #94A3B8;
  --text-dim: #64748B;
  --state-safe: #10B981;
  --state-active: #38BDF8;
  --state-assist: #F59E0B;
  --state-critical: #EF4444;
}

html, body, [class*="css"] {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  color: var(--text-primary);
}

.mono, .tabular {
  font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
  font-variant-numeric: tabular-nums;
}

/* ============================================================
   Keyframe Animations (hardware-accelerated, ops-grade)
   ============================================================ */
@keyframes fadeSlideUp {
  0% { opacity: 0; transform: translateY(10px); }
  100% { opacity: 1; transform: translateY(0); }
}
@keyframes fadeInLeft {
  0% { opacity: 0; transform: translateX(-8px); }
  100% { opacity: 1; transform: translateX(0); }
}
@keyframes pulseSafe {
  0% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.65); }
  70% { box-shadow: 0 0 0 7px rgba(16, 185, 129, 0); }
  100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
}
@keyframes pulseActive {
  0% { box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.72); }
  70% { box-shadow: 0 0 0 8px rgba(56, 189, 248, 0); }
  100% { box-shadow: 0 0 0 0 rgba(56, 189, 248, 0); }
}
@keyframes pulseCritical {
  0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.8); }
  70% { box-shadow: 0 0 0 9px rgba(239, 68, 68, 0); }
  100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
}
@keyframes pulseAssist {
  0% { box-shadow: 0 0 0 0 rgba(245, 158, 11, 0.72); }
  70% { box-shadow: 0 0 0 7px rgba(245, 158, 11, 0); }
  100% { box-shadow: 0 0 0 0 rgba(245, 158, 11, 0); }
}
@keyframes scanShimmer {
  0% { background-position: -200% 0; }
  100% { background-position: 200% 0; }
}
@keyframes subtleGlow {
  0%, 100% { border-color: rgba(56, 189, 248, 0.16); }
  50% { border-color: rgba(56, 189, 248, 0.36); }
}

/* Strip Streamlit default chrome cleanly while keeping sidebar toggle fully visible */
.stApp {
  background-color: var(--bg-canvas);
  color: var(--text-primary);
}
header[data-testid="stHeader"] {
  background: transparent !important;
  height: 3rem !important;
  z-index: 99 !important;
}
[data-testid="stDecoration"], footer, #MainMenu {
  display: none !important;
}
[data-testid="stAppViewContainer"] > .main .block-container {
  padding-top: 2.2rem;
  padding-bottom: 1.8rem;
  padding-left: 1.5rem;
  padding-right: 1.5rem;
  max-width: 100%;
  animation: fadeSlideUp 0.28s ease-out both;
}

/* Sidebar expand / collapse toggle buttons — always visible & high contrast */
[data-testid="collapsedControl"],
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stExpandSidebarButton"] {
  background-color: #161F30 !important;
  color: #F1F5F9 !important;
  border: 1px solid rgba(56, 189, 248, 0.35) !important;
  border-radius: 6px !important;
  opacity: 1 !important;
  visibility: visible !important;
  min-width: 34px !important;
  min-height: 34px !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  transition: transform 0.18s ease, border-color 0.18s ease, background-color 0.18s ease !important;
}
[data-testid="collapsedControl"]:hover,
[data-testid="stSidebarCollapseButton"] button:hover,
[data-testid="stExpandSidebarButton"]:hover {
  background-color: #1E2E47 !important;
  border-color: #38BDF8 !important;
  transform: scale(1.04);
}
[data-testid="collapsedControl"] svg,
[data-testid="stSidebarCollapseButton"] svg,
[data-testid="stExpandSidebarButton"] svg {
  fill: #E2E8F0 !important;
  color: #E2E8F0 !important;
  stroke: #E2E8F0 !important;
}

/* Sidebar ops-slate rail & navigation buttons */
[data-testid="stSidebar"] {
  background-color: #0D121D !important;
  border-right: 1px solid var(--border-hairline) !important;
}
[data-testid="stSidebar"] > div:first-child {
  padding-top: 0.75rem;
}
[data-testid="stSidebarNav"] {
  padding-top: 0.25rem !important;
}
[data-testid="stNavSectionHeader"],
[data-testid="stSidebarNav"] header,
[data-testid="stSidebarNav"] h2,
[data-testid="stSidebarNavSeparator"] {
  font-family: 'JetBrains Mono', ui-monospace, monospace !important;
  font-size: 0.66rem !important;
  font-weight: 700 !important;
  letter-spacing: 0.12em !important;
  text-transform: uppercase !important;
  color: #64748B !important;
  padding: 10px 10px 4px 10px !important;
  margin: 0 !important;
}
[data-testid="stSidebarNavItems"] {
  padding: 0 6px !important;
  display: flex !important;
  flex-direction: column !important;
  gap: 3px !important;
}
[data-testid="stSidebarNavItems"] li {
  list-style: none !important;
  margin: 0 !important;
  padding: 0 !important;
  animation: fadeInLeft 0.3s ease-out both;
}
[data-testid="stSidebarNavItems"] li:nth-child(2) { animation-delay: 0.03s; }
[data-testid="stSidebarNavItems"] li:nth-child(3) { animation-delay: 0.06s; }
[data-testid="stSidebarNavItems"] li:nth-child(4) { animation-delay: 0.09s; }
[data-testid="stSidebarNavItems"] li:nth-child(5) { animation-delay: 0.12s; }

[data-testid="stSidebarNavLink"],
[data-testid="stSidebarNav"] a {
  display: flex !important;
  align-items: center !important;
  gap: 10px !important;
  width: 100% !important;
  min-height: 38px !important;
  padding: 8px 12px !important;
  margin: 1px 0 !important;
  border-radius: 6px !important;
  border: 1px solid transparent !important;
  border-left: 3px solid transparent !important;
  background-color: transparent !important;
  color: #CBD5E1 !important;
  text-decoration: none !important;
  font-size: 0.86rem !important;
  font-weight: 500 !important;
  line-height: 1.25 !important;
  transition: background-color 0.18s ease, border-color 0.18s ease, transform 0.18s ease, color 0.18s ease !important;
}
[data-testid="stSidebarNavLink"] span,
[data-testid="stSidebarNav"] a span,
[data-testid="stSidebarNavLink"] p,
[data-testid="stSidebarNav"] a p {
  color: inherit !important;
  font-size: 0.86rem !important;
  font-weight: inherit !important;
  margin: 0 !important;
  white-space: nowrap !important;
  overflow: visible !important;
  text-overflow: ellipsis !important;
}
[data-testid="stSidebarNavLink"]:hover,
[data-testid="stSidebarNav"] a:hover {
  background-color: #161F30 !important;
  border-color: rgba(148, 163, 184, 0.18) !important;
  border-left-color: rgba(56, 189, 248, 0.6) !important;
  color: #F8FAFC !important;
  transform: translateX(3px);
}
[data-testid="stSidebarNavLink"][aria-current="page"],
[data-testid="stSidebarNav"] a[aria-current="page"] {
  background: linear-gradient(90deg, rgba(56, 189, 248, 0.16), rgba(17, 24, 39, 0.9)) !important;
  border-color: rgba(56, 189, 248, 0.25) !important;
  border-left: 3px solid #38BDF8 !important;
  color: #FFFFFF !important;
  font-weight: 600 !important;
}
/* Ensure sidebar icon emojis/svgs stay sharp and visible */
[data-testid="stSidebarNavLink"] [data-testid="stIconEmoji"],
[data-testid="stSidebarNavLink"] svg {
  opacity: 1 !important;
  flex-shrink: 0 !important;
  color: #7DD3FC !important;
}
/* General buttons inside sidebar */
[data-testid="stSidebar"] button {
  color: #E2E8F0 !important;
}

/* Brand block in sidebar */
.ops-brand {
  padding: 2px 6px 10px 6px;
  border-bottom: 1px solid var(--border-hairline);
  margin-bottom: 10px;
}
.ops-brand-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.ops-brand-mark {
  width: 24px;
  height: 24px;
  border-radius: 5px;
  background: rgba(56, 189, 248, 0.14);
  border: 1px solid rgba(56, 189, 248, 0.42);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 700;
  color: #38BDF8;
}
.ops-brand-name {
  font-size: 0.94rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text-primary);
}
.ops-brand-sub {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.65rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text-dim);
  margin-top: 3px;
}

/* Persistent top telemetry strip */
.ops-telemetry-strip {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 8px 14px;
  margin-bottom: 12px;
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  font-size: 0.74rem;
  animation: fadeSlideUp 0.25s ease-out both;
}
.ops-telemetry-strip::after {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, #38BDF8, #10B981, transparent);
  background-size: 200% 100%;
  animation: scanShimmer 5s linear infinite;
  opacity: 0.65;
}
.ops-telemetry-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.ops-telemetry-note {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--text-dim);
}

/* Status pills */
.ops-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 9px;
  border-radius: 4px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.69rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  border: 1px solid var(--border-hairline);
  background: var(--bg-panel-alt);
  color: var(--text-muted);
  white-space: nowrap;
}
.ops-pill.safe {
  color: #34D399;
  border-color: rgba(16, 185, 129, 0.35);
  background: rgba(16, 185, 129, 0.09);
}
.ops-pill.active {
  color: #38BDF8;
  border-color: rgba(56, 189, 248, 0.38);
  background: rgba(56, 189, 248, 0.09);
}
.ops-pill.assist {
  color: #FBBF24;
  border-color: rgba(245, 158, 11, 0.38);
  background: rgba(245, 158, 11, 0.09);
}
.ops-pill.critical {
  color: #F87171;
  border-color: rgba(239, 68, 68, 0.42);
  background: rgba(239, 68, 68, 0.10);
}
.ops-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  display: inline-block;
}
.ops-dot.safe { background: #10B981; animation: pulseSafe 2.4s ease-out infinite; }
.ops-dot.active { background: #38BDF8; animation: pulseActive 1.6s ease-out infinite; }
.ops-dot.assist { background: #F59E0B; animation: pulseAssist 1.9s ease-out infinite; }
.ops-dot.critical { background: #EF4444; animation: pulseCritical 1.1s ease-out infinite; }

/* Unified Status Bar component */
.ops-status-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 13px 18px;
  margin-bottom: 12px;
  border-radius: 8px;
  border: 1px solid var(--border-hairline);
  border-left-width: 3px;
  background: var(--bg-panel);
}
.ops-status-bar.safe { border-left-color: var(--state-safe); }
.ops-status-bar.active { border-left-color: var(--state-active); }
.ops-status-bar.assist { border-left-color: var(--state-assist); }
.ops-status-bar.critical { border-left-color: var(--state-critical); }

.ops-status-title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--text-primary);
  letter-spacing: -0.015em;
}
.ops-status-detail {
  margin: 2px 0 0 0;
  font-size: 0.82rem;
  color: var(--text-muted);
}
.ops-status-meta {
  font-family: 'JetBrains Mono', monospace;
  font-variant-numeric: tabular-nums;
  font-size: 0.72rem;
  color: var(--text-dim);
  text-align: right;
  white-space: nowrap;
}

/* Compact page header */
.ops-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 10px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--border-hairline);
}
.ops-eyebrow {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.67rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #38BDF8;
  margin-bottom: 2px;
}
.ops-title {
  margin: 0;
  font-size: 1.42rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text-primary);
  line-height: 1.18;
}
.ops-desc {
  margin: 2px 0 0 0;
  font-size: 0.82rem;
  color: var(--text-muted);
}

/* Standardized KPI card (single metric + delta/sublabel row) */
.ops-kpi {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  padding: 13px 15px;
  height: 100%;
  animation: fadeSlideUp 0.36s ease-out both;
  transition: transform 0.18s ease, border-color 0.18s ease, background-color 0.18s ease;
}
.ops-kpi:hover {
  transform: translateY(-2px);
  border-color: rgba(56, 189, 248, 0.45);
  background: #141C2B;
}
.ops-kpi-label {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.66rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--text-dim);
  margin-bottom: 6px;
}
.ops-kpi-value {
  font-family: 'JetBrains Mono', monospace;
  font-variant-numeric: tabular-nums;
  font-size: 1.62rem;
  font-weight: 700;
  line-height: 1.1;
  color: var(--text-primary);
  margin-bottom: 6px;
}
.ops-kpi-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 0.72rem;
  color: var(--text-muted);
}
.ops-kpi-delta {
  font-family: 'JetBrains Mono', monospace;
  font-variant-numeric: tabular-nums;
  font-size: 0.68rem;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-panel-alt);
}

/* Event feed rows with staggered entrance */
.ops-event-row {
  display: grid;
  grid-template-columns: 112px 96px 1fr;
  gap: 10px;
  align-items: center;
  padding: 7px 11px;
  margin-bottom: 4px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-panel);
  font-size: 0.80rem;
  animation: fadeInLeft 0.30s ease-out both;
  transition: transform 0.16s ease, border-color 0.16s ease, background-color 0.16s ease;
}
.ops-event-row:hover {
  transform: translateX(3px);
  border-color: rgba(56, 189, 248, 0.35);
  background: #141C2B;
}
.ops-event-row:nth-child(2) { animation-delay: 0.04s; }
.ops-event-row:nth-child(3) { animation-delay: 0.08s; }
.ops-event-row:nth-child(4) { animation-delay: 0.12s; }
.ops-event-row:nth-child(5) { animation-delay: 0.16s; }
.ops-event-row:nth-child(6) { animation-delay: 0.20s; }
.ops-event-ts {
  font-family: 'JetBrains Mono', monospace;
  font-variant-numeric: tabular-nums;
  font-size: 0.70rem;
  color: var(--text-dim);
}
.ops-event-tag {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.66rem;
  font-weight: 600;
  text-transform: uppercase;
  text-align: center;
  padding: 2px 6px;
  border-radius: 4px;
  background: rgba(56, 189, 248, 0.08);
  color: #7DD3FC;
  border: 1px solid rgba(56, 189, 248, 0.22);
}
.ops-event-msg { color: #CBD5E1; }

/* Sticky filter bar wrapper */
.ops-sticky-anchor + div {
  position: sticky;
  top: 0;
  z-index: 20;
  background: #0B0F17;
  padding: 8px 0 6px 0;
  border-bottom: 1px solid var(--border-hairline);
  margin-bottom: 8px;
}

/* Empty state panel */
.ops-empty {
  padding: 26px 18px;
  text-align: center;
  border-radius: 8px;
  border: 1px dashed var(--border-strong);
  background: var(--bg-panel-alt);
  color: var(--text-muted);
  font-size: 0.84rem;
}
.ops-empty strong {
  display: block;
  color: var(--text-primary);
  margin-bottom: 4px;
}

/* Subtle panel overrides for Streamlit native bordered containers */
[data-testid="stVerticalBlockBorderWrapper"] {
  background-color: var(--bg-panel);
  border: 1px solid var(--border-hairline) !important;
  border-radius: 8px !important;
}

/* Buttons with crisp hover/active motion */
div.stButton > button, div.stDownloadButton > button {
  border-radius: 6px;
  font-weight: 600;
  font-size: 0.80rem;
  border: 1px solid var(--border-strong);
  background-color: #161F30;
  color: #E2E8F0;
  padding: 0.35rem 0.72rem;
  transition: transform 0.14s ease, border-color 0.14s ease, background-color 0.14s ease, box-shadow 0.14s ease;
}
div.stButton > button:hover, div.stDownloadButton > button:hover {
  border-color: #38BDF8;
  background-color: #1C273C;
  transform: translateY(-1px);
  box-shadow: 0 2px 10px rgba(56, 189, 248, 0.14);
}
div.stButton > button:active, div.stDownloadButton > button:active {
  transform: translateY(0px);
}
div.stButton > button[kind="primary"] {
  background-color: #0284C7;
  border: 1px solid rgba(56, 189, 248, 0.55);
  color: #F8FAFC;
}
div.stButton > button[kind="primary"]:hover {
  background-color: #0369A1;
  box-shadow: 0 2px 12px rgba(14, 165, 233, 0.28);
}

/* Reduced-motion accessibility */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}

/* Compact training notice line */
.ops-notice {
  font-size: 0.72rem;
  color: var(--text-dim);
  padding: 6px 10px;
  border-left: 2px solid #F59E0B;
  background: rgba(245, 158, 11, 0.05);
  margin-top: 8px;
  border-radius: 0 4px 4px 0;
}

/* Section title helper */
.ops-sec-title {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.70rem;
  font-weight: 600;
  letter-spacing: 0.10em;
  text-transform: uppercase;
  color: var(--text-muted);
  margin: 10px 0 8px 0;
}

/* DataFrames & expanders */
[data-testid="stExpander"] {
  background-color: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
}
</style>
"""


def inject_theme() -> None:
    """Inject the calibrated ops-slate CSS globally."""
    st.markdown(OPS_CSS, unsafe_allow_html=True)


def _elapsed_str(started_iso: str | None) -> str:
    if not started_iso:
        return "00:00"
    try:
        dt = datetime.fromisoformat(started_iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        secs = max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))
        h, rem = divmod(secs, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    except Exception:
        return "00:00"


def render_sidebar_chrome() -> tuple[str, dict[str, bool]]:
    """Render minimal ops-slate brand rail in the sidebar."""
    role = repo.get_active_role()
    perms = repo.ROLE_PERMS.get(role, repo.ROLE_PERMS["occupant"])
    with st.sidebar:
        st.markdown(
            """
            <div class="ops-brand">
              <div class="ops-brand-row">
                <span class="ops-brand-mark">EC</span>
                <span class="ops-brand-name">EvacCommand 3D</span>
              </div>
              <div class="ops-brand-sub">Spatial Drill Operations Console</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    return role, perms


def render_telemetry_strip() -> None:
    """Compact persistent top telemetry strip: engine badge, role pill, live drill timer."""
    db_info = get_db_info()
    role = repo.get_active_role()
    ad = repo.get_active_drill()

    if db_info.get("is_postgres"):
        db_pill = '<span class="ops-pill safe"><span class="ops-dot safe"></span>DB: PostgreSQL</span>'
    else:
        db_pill = '<span class="ops-pill assist"><span class="ops-dot assist"></span>DB: SQLite Fallback</span>'

    role_pill = f'<span class="ops-pill"><span class="ops-dot active"></span>Role: {html.escape(role.title())}</span>'

    if ad:
        elapsed = _elapsed_str(ad.get("startedAt"))
        drill_pill = (
            f'<span class="ops-pill active">'
            f'<span class="ops-dot active"></span>'
            f'Drill Active · {html.escape(ad["type"])} · T+{elapsed}</span>'
        )
    else:
        drill_pill = '<span class="ops-pill safe"><span class="ops-dot safe"></span>Standby · All Clear</span>'

    st.markdown(
        f"""
        <div class="ops-telemetry-strip">
          <div class="ops-telemetry-group">{db_pill}{role_pill}{drill_pill}</div>
          <div class="ops-telemetry-note">Training &amp; Simulation Environment · Fictional Telemetry</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_bar(
    title: str,
    detail: str,
    state: str = "safe",
    badge: str = "NORMAL",
    meta: str = "",
) -> None:
    """Single reusable status banner across all pages."""
    valid_state = state if state in {"safe", "active", "assist", "critical"} else "safe"
    meta_html = f'<div class="ops-status-meta">{html.escape(meta)}</div>' if meta else ""
    st.markdown(
        f"""
        <div class="ops-status-bar {valid_state}">
          <div>
            <p class="ops-status-title">{html.escape(title)}</p>
            <p class="ops-status-detail">{html.escape(detail)}</p>
          </div>
          <div style="display:flex;align-items:center;gap:12px;">
            {meta_html}
            <span class="ops-pill {valid_state}"><span class="ops-dot {valid_state}"></span>{html.escape(badge)}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(eyebrow: str, title: str, desc: str) -> None:
    """Compact page title bar with eyebrow label."""
    st.markdown(
        f"""
        <div class="ops-header">
          <div>
            <div class="ops-eyebrow">{html.escape(eyebrow)}</div>
            <h1 class="ops-title">{html.escape(title)}</h1>
            <p class="ops-desc">{html.escape(desc)}</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_label(text: str) -> None:
    st.markdown(f'<div class="ops-sec-title">{html.escape(text)}</div>', unsafe_allow_html=True)


def kpi_card(
    label: str,
    value: str | int,
    sublabel: str = "",
    delta: str | None = None,
    accent: str = "#F1F5F9",
) -> None:
    """Standardized KPI card: single primary metric + delta/sublabel row."""
    delta_html = (
        f'<span class="ops-kpi-delta" style="color:{accent};">{html.escape(delta)}</span>'
        if delta
        else ""
    )
    st.markdown(
        f"""
        <div class="ops-kpi">
          <div class="ops-kpi-label">{html.escape(str(label))}</div>
          <div class="ops-kpi-value" style="color:{accent};">{html.escape(str(value))}</div>
          <div class="ops-kpi-foot">
            <span>{html.escape(sublabel)}</span>
            {delta_html}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_badge_html(status: str | None) -> str:
    """Return inline semantic status badge HTML for roll call / drill tables."""
    mapping = {
        "safe": ("safe", "Safe"),
        "missing": ("critical", "Missing"),
        "needs-help": ("assist", "Needs Help"),
        "unknown": ("active", "Unknown"),
        None: ("", "Unmarked"),
    }
    cls, lbl = mapping.get(status, ("", str(status or "Unmarked")))
    return f'<span class="ops-pill {cls}"><span class="ops-dot {cls}"></span>{html.escape(lbl)}</span>'


def render_empty_state(title: str, detail: str) -> None:
    st.markdown(
        f'<div class="ops-empty"><strong>{html.escape(title)}</strong>{html.escape(detail)}</div>',
        unsafe_allow_html=True,
    )


def render_training_notice() -> None:
    st.markdown(
        '<div class="ops-notice"><strong>Training Notice:</strong> This console is designed strictly for '
        'evacuation drill planning, tabletop exercises, and deterministic egress visualization using fictional data. '
        'It does not interface with live alarm systems or emergency dispatch.</div>',
        unsafe_allow_html=True,
    )


def format_ts(iso_str: str | None) -> str:
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%d %b %H:%M:%S")
    except Exception:
        return iso_str[:19]


def render_event_list(events: list[dict]) -> None:
    if not events:
        render_empty_state("No operational events", "Start a drill, update a building, or save a simulation run to populate the log.")
        return
    chunks = []
    for ev in events:
        ts = html.escape(format_ts(ev.get("ts")))
        et = html.escape(str(ev.get("type", "event")))
        msg = html.escape(str(ev.get("message", "")))
        chunks.append(
            f'<div class="ops-event-row">'
            f'<span class="ops-event-ts">{ts}</span>'
            f'<span class="ops-event-tag">{et}</span>'
            f'<span class="ops-event-msg">{msg}</span>'
            f'</div>'
        )
    st.markdown("".join(chunks), unsafe_allow_html=True)
