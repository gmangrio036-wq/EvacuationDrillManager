# Evacuation Drill Manager

A browser-based evacuation drill management tool for **training and drills only**.
Not for use in real emergencies.

## Features
- Dashboard with live status (Normal / Drill running)
- Drill management (start / end with confirmation, history, durations)
- Roll call per drill (Safe / Missing / Needs help / Unknown) with search and floor filter
- Buildings, floors, rooms, exits and assembly points (fully editable)
- People registry (occupants assigned to building / floor / room, needs-assistance flag)
- Editable emergency instructions (general or per building)
- Reports, event log and printable drill summary
- 3D simulator (Three.js, local files) driven by your building data:
  people movement, blocked-exit re-routing, layers, camera presets, playback controls
- Role switch (Admin / Warden / Occupant) — a training aid, not real security
- Export / import / reset data (stored only in your browser)

## How to run
Double-click `index.html` in any modern browser. No server, no install, no internet needed.

## Files
- `index.html` — the app
- `app.js` — data model and screens
- `sim3d.js` — 3D simulator
- `styles.css` — styling
- `vendor/` — local Three.js and OrbitControls (classic, non-module builds)

## Safety notice
Fictional / user-entered data only. No alerts are sent, no location is tracked,
and no emergency service is contacted by this app. For real emergencies, always
follow your local emergency plan and call your local emergency number.
