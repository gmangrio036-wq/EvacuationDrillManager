# EvacCommand 3D — Evacuation Drill Manager

> **⚠️ SAFETY NOTICE:** This application is for **training, drills, and simulation demos only**.
> It is **NOT** intended for use in real emergencies. All seed data is fictional, no real alerts
> are sent, no real locations are tracked, and no emergency services are contacted.

A modern **multipage Streamlit command-center application** backed by a **Python + PostgreSQL**
service layer (SQLAlchemy 2.0 + psycopg3) with an optional **FastAPI** REST API and a fully
interactive, offline **Three.js 3D WebGL Evacuation Simulator**.

---

## ✨ What Was Built

### 1. Unique Streamlit Multipage Command Center (`Home.py` + `pages/`)
Built using Streamlit's grouped `st.navigation` API with a custom dark obsidian-slate glassmorphic
theme (`ui/theme.py`), live animated status pulse indicators, KPI cards, and Plotly analytics charts:

| Group | Page | Description |
|---|---|---|
| **Command** | `Dashboard` | Live status hero banner (Normal vs Active Drill), KPI strip, recent event timeline, roll call donut chart, and quick actions. |
| **Command** | `3D Simulator` | Interactive Three.js WebGL 3D evacuation viewer driven by live database records & Python pathfinding, plus Plotly evacuation curve, exit load chart, route inspector table, and **Save Run to DB**. |
| **Operations** | `Drill Control` | Start/end training drills with explicit confirmation, active drill tracker, roll call progress bar, and drill history table. |
| **Operations** | `Roll Call` | Searchable, floor-filterable occupant accountability board (Safe / Missing / Needs Help / Unknown) with live Plotly breakdown. |
| **Operations** | `Instructions` | Editable general or building-specific emergency instructions stored in the database with formatted preview. |
| **Configuration** | `Buildings & Maps` | Full CRUD editor for buildings, floors, rooms, exits, and assembly points — updates immediately reflect in the 3D Simulator. |
| **Configuration** | `People Registry` | Add/remove occupants assigned to buildings, floors, and rooms, and toggle the *needs assistance* flag. |
| **System** | `Reports & Logs` | Latest drill summary, drill history, saved 3D simulation runs, event audit log, and Markdown / CSV / JSON exports. |
| **System** | `Roles & Database` | Training role switch (Admin / Warden / Occupant), live PostgreSQL connection tester & engine switcher, full JSON backup export, and database reset. |

### 2. Python Backend & PostgreSQL Database (`backend/` + `schema.sql`)
- **`backend/config.py`** — Loads `DATABASE_URL` and options from `.env` via `python-dotenv`.
- **`backend/models.py`** — Normalized SQLAlchemy 2.0 ORM schema:
  `app_settings`, `buildings`, `floors`, `rooms`, `exit_points`, `assembly_points`,
  `people`, `drills`, `rollcall_entries`, `instructions`, `event_logs`, `simulation_runs`.
- **`backend/database.py`** — PostgreSQL-first engine with connection pooling, health checks,
  automatic schema creation (`Base.metadata.create_all`), live connection testing, and an optional
  local SQLite fallback (`USE_SQLITE_FALLBACK=true`) so the app can still be previewed immediately
  if PostgreSQL is not yet running.
- **`backend/seed.py`** — Idempotent fictional training seed data (**Tower A** with 2 floors,
  **Tower B** with 1 floor, 7 occupants, general evacuation instructions, default role).
- **`backend/repository.py`** — Clean CRUD, roll call aggregation, simulation history persistence,
  dashboard telemetry snapshot, JSON export, and reset services.
- **`backend/simulator.py`** — Pure-Python deterministic evacuation simulation engine computing
  3D coordinates, nearest-open-exit pathfinding, blocked-exit rerouting, per-person ETAs, exit load
  distribution, and time-series evacuation curves.
- **`backend/api.py`** — Optional FastAPI REST backend exposing all core endpoints
  (`/health`, `/dashboard`, `/buildings`, `/people`, `/drills`, `/rollcall`, `/instructions`,
  `/events`, `/simulate`, `/data/export`).
- **`schema.sql`** — Standalone PostgreSQL DDL script for manual database provisioning.

### 3. Interactive Offline 3D WebGL Simulator (`ui/sim3d_component.py`)
- Embeds the local `vendor/three.min.js` and `vendor/OrbitControls.js` directly — **no CDN or
  internet connection required**.
- Real building geometry generated from PostgreSQL records (floor slabs, perimeter walls, rooms,
  exits, red barrier visual for blocked exits, assembly point pads + beacons, stair cores).
- Real registered occupants placed in their assigned rooms first, color-coded by state
  (**blue** = evacuating, **amber** = needs assistance, **green** = safe).
- Live controls inside the 3D HUD: **Play/Pause**, **Step (+0.5s)**, **Reset**, **1x / 2x / 4x**
  speed, **timeline scrubber**, **camera presets** (Free, Top, Front, Assembly), **layer toggles**
  (People, Routes, Walls, Heatmap), and **raycast click-to-inspect** for rooms, exits, and assembly points.

---

## 📁 Project Structure

```text
EvacuationDrillManager/
├── Home.py                     # Main Streamlit multipage entrypoint (st.navigation)
├── pages/
│   ├── dashboard.py            # Command Dashboard
│   ├── simulator_3d.py         # 3D Evacuation Simulator & Analytics
│   ├── drill_control.py        # Drill Control Center
│   ├── roll_call.py            # Roll Call Station
│   ├── instructions.py         # Emergency Instructions
│   ├── buildings_manager.py    # Buildings & Floor Maps CRUD
│   ├── people_registry.py      # People Registry CRUD
│   ├── reports_logs.py         # Reports, History & Event Log
│   └── roles_database.py       # Role Switch & PostgreSQL Settings
├── backend/
│   ├── config.py               # .env & connection config
│   ├── database.py             # PostgreSQL engine, sessions & fallback
│   ├── models.py               # SQLAlchemy 2.0 ORM schema
│   ├── seed.py                 # Idempotent fictional training seed data
│   ├── repository.py           # CRUD, roll call, reports & export layer
│   ├── simulator.py            # Python deterministic evacuation engine
│   └── api.py                  # Optional FastAPI REST API
├── ui/
│   ├── theme.py                # Custom glassmorphic CSS & UI helpers
│   ├── charts.py               # Plotly dark-theme analytics charts
│   └── sim3d_component.py      # Self-contained Three.js 3D WebGL component
├── vendor/                     # Local Three.js & OrbitControls (offline)
├── schema.sql                  # Standalone PostgreSQL DDL script
├── .env.example                # Environment variable template
├── requirements.txt            # Python dependencies
├── index.html, app.js, sim3d.js, styles.css  # Original browser-only version (preserved)
└── README.md                   # This file
```

---

## 🚀 Setup & Running

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure PostgreSQL
1. Ensure PostgreSQL is running and create the database:
   ```sql
   CREATE DATABASE evacuation_drill_db;
   ```
2. *(Optional)* Run `schema.sql` manually if you prefer explicit DDL provisioning (otherwise the
   app automatically creates all tables and seeds fictional data on first startup):
   ```bash
   psql -U postgres -d evacuation_drill_db -f schema.sql
   ```
3. Copy `.env.example` to `.env` and update `DATABASE_URL` with your PostgreSQL credentials:
   ```env
   DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/evacuation_drill_db
   USE_SQLITE_FALLBACK=true
   ```
   > **Tip:** If PostgreSQL is not running yet, the app automatically falls back to a local SQLite
   > file (`data/evacuation_fallback.db`) and shows a clear status badge in the sidebar. Once
   > PostgreSQL is up, use **Roles & Database → Test / Switch Active Engine** (or restart Streamlit)
   > to connect directly to PostgreSQL.

### 3. Run the Streamlit Multipage App
```bash
streamlit run Home.py
```

### 4. *(Optional)* Run the FastAPI REST Backend
```bash
uvicorn backend.api:app --host 127.0.0.1 --port 8000 --reload
```
Interactive API docs will be available at `http://127.0.0.1:8000/docs`.

---

## Notes & Legacy Files
- The original standalone browser-only files (`index.html`, `app.js`, `sim3d.js`, `styles.css`)
  remain preserved in the repository root and can still be opened directly in a browser.
- The **Role Switch** (`Admin` / `Warden` / `Occupant`) is a training aid only and does not provide
  real authentication or security.
- The **3D Simulator** uses a simplified deterministic movement model (room → nearest open exit →
  assembly point) for training visualization and is not a certified life-safety engineering tool.
