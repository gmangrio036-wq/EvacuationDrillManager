"""Offline Three.js 3D Evacuation Simulator component for EvacCommand 3D.

Key engineering features:
- Embeds local vendor/three.min.js and vendor/OrbitControls.js (zero CDN).
- Rerun stability: computes a deterministic state key from
  (building_id, blocked_exits, scenario, people_count) and persists playback
  tick, speed, playing flag, camera preset, and layer visibility across
  minor Streamlit reruns using sessionStorage.
- Architectural readability: hemisphere + key + rim directional lighting,
  grounded floor grid, muted room wireframes (EdgesGeometry) so occupant
  markers (#38BDF8 / #F59E0B / #10B981) and exit beacons pop clearly.
- Non-overlapping floating HUD rail inside the canvas viewport.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

BASE_DIR = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=2)
def _load_vendor_js(filename: str) -> str:
    return (BASE_DIR / "vendor" / filename).read_text(encoding="utf-8")


def _state_signature(sim_payload: dict[str, Any]) -> str:
    building = sim_payload.get("building") or {}
    key_obj = {
        "building_id": building.get("id", ""),
        "floors": len(building.get("floors") or []),
        "blocked_exit_id": sim_payload.get("blockedExitId") or "",
        "scenario": sim_payload.get("scenario") or "normal",
        "people_count": len(sim_payload.get("people") or []),
    }
    raw = json.dumps(key_obj, sort_keys=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def render_3d_simulator(sim_payload: dict[str, Any], height: int = 620) -> None:
    """Render the interactive Three.js 3D evacuation simulator inside Streamlit."""
    three_js = _load_vendor_js("three.min.js")
    orbit_js = _load_vendor_js("OrbitControls.js")
    state_sig = _state_signature(sim_payload)
    payload_json = json.dumps(sim_payload).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: #0B0F17;
    color: #F1F5F9;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    overflow: hidden;
    height: 100%;
  }}
  .sim-root {{
    position: relative;
    width: 100%;
    height: {height - 2}px;
    background: #0B0F17;
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 8px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .viewport {{
    position: relative;
    flex: 1;
    min-height: 360px;
    overflow: hidden;
  }}
  #stage {{ width: 100%; height: 100%; display: block; }}

  /* Floating HUD rails — non-overlapping corner anchors */
  .hud-card {{
    position: absolute;
    background: rgba(17, 24, 39, 0.90);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 11px;
    z-index: 10;
  }}
  .hud-telemetry {{
    top: 10px;
    left: 10px;
    display: flex;
    align-items: center;
    gap: 14px;
    pointer-events: none;
  }}
  .hud-stat {{ display: flex; flex-direction: column; gap: 1px; }}
  .hud-stat .k {{
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 9px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #64748B;
  }}
  .hud-stat .v {{
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-variant-numeric: tabular-nums;
    font-size: 12px;
    font-weight: 700;
    color: #F1F5F9;
  }}
  .v.safe {{ color: #10B981; }}
  .v.active {{ color: #38BDF8; }}
  .v.assist {{ color: #F59E0B; }}

  .hud-controls {{
    top: 10px;
    right: 10px;
    display: flex;
    align-items: center;
    gap: 4px;
    flex-wrap: wrap;
    max-width: 52%;
    justify-content: flex-end;
  }}
  .hud-sep {{
    width: 1px;
    height: 16px;
    background: rgba(148, 163, 184, 0.22);
    margin: 0 3px;
  }}
  button {{
    background: #161F30;
    color: #CBD5E1;
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-radius: 4px;
    padding: 3px 8px;
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 10px;
    font-weight: 600;
    cursor: pointer;
    letter-spacing: 0.03em;
    transition: border-color 0.12s ease, background 0.12s ease;
  }}
  button:hover {{ border-color: #38BDF8; color: #F8FAFC; }}
  button[aria-pressed="true"] {{
    background: rgba(56, 189, 248, 0.18);
    border-color: #38BDF8;
    color: #E0F2FE;
  }}
  button.primary {{
    background: #0284C7;
    border-color: rgba(56, 189, 248, 0.65);
    color: #FFFFFF;
  }}
  button.primary:hover {{ background: #0369A1; }}

  .hud-inspect {{
    bottom: 10px;
    left: 10px;
    max-width: 54%;
    font-size: 11px;
    color: #CBD5E1;
    pointer-events: none;
  }}
  .hud-inspect strong {{ color: #F1F5F9; }}
  .hud-inspect .tag {{
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 9px;
    text-transform: uppercase;
    padding: 1px 5px;
    border-radius: 3px;
    margin-left: 6px;
    background: rgba(56, 189, 248, 0.14);
    color: #38BDF8;
    border: 1px solid rgba(56, 189, 248, 0.30);
  }}
  .hud-inspect .tag.blocked {{
    background: rgba(239, 68, 68, 0.16);
    color: #F87171;
    border-color: rgba(239, 68, 68, 0.38);
  }}

  .hud-legend {{
    bottom: 10px;
    right: 10px;
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 10px;
    color: #94A3B8;
    pointer-events: none;
  }}
  .dot {{
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    margin-right: 4px;
    vertical-align: middle;
  }}

  .done-badge {{
    position: absolute;
    top: 54px;
    left: 50%;
    transform: translateX(-50%);
    background: rgba(16, 185, 129, 0.16);
    border: 1px solid #10B981;
    color: #6EE7B7;
    padding: 4px 12px;
    border-radius: 4px;
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    display: none;
    z-index: 12;
  }}

  /* Bottom playback rail */
  .dock {{
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 12px;
    background: #111827;
    border-top: 1px solid rgba(148, 163, 184, 0.16);
  }}
  .speed-grp {{ display: flex; gap: 3px; }}
  #timeline {{
    flex: 1;
    accent-color: #38BDF8;
    cursor: pointer;
    height: 4px;
  }}
  .time-read {{
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-variant-numeric: tabular-nums;
    font-size: 11px;
    font-weight: 700;
    color: #38BDF8;
    min-width: 54px;
    text-align: right;
  }}
  .err-box {{
    padding: 36px;
    text-align: center;
    color: #F87171;
    font-size: 13px;
  }}
</style>
</head>
<body>
<div class="sim-root">
  <div class="viewport">
    <div id="stage"></div>

    <div class="hud-card hud-telemetry">
      <div class="hud-stat"><span class="k">Sim Time</span><span class="v active" id="m-time">0.0 s</span></div>
      <div class="hud-stat"><span class="k">Evacuated</span><span class="v safe" id="m-evac">0/0</span></div>
      <div class="hud-stat"><span class="k">Remaining</span><span class="v assist" id="m-left">0</span></div>
      <div class="hud-stat"><span class="k">Busiest Exit</span><span class="v" id="m-exit">—</span></div>
    </div>

    <div class="hud-card hud-controls">
      <button type="button" data-cam="free" aria-pressed="true">Free</button>
      <button type="button" data-cam="top" aria-pressed="false">Top</button>
      <button type="button" data-cam="front" aria-pressed="false">Front</button>
      <button type="button" data-cam="assembly" aria-pressed="false">Asm</button>
      <span class="hud-sep"></span>
      <button type="button" data-layer="people" aria-pressed="true">People</button>
      <button type="button" data-layer="routes" aria-pressed="true">Routes</button>
      <button type="button" data-layer="walls" aria-pressed="true">Walls</button>
      <button type="button" data-layer="heatmap" aria-pressed="false">Heat</button>
    </div>

    <div class="done-badge" id="done-badge">✓ All Occupants Reached Assembly</div>

    <div class="hud-card hud-inspect" id="sel-info">
      Drag to orbit · Scroll to zoom · Click a room, exit, or assembly point to inspect.
    </div>

    <div class="hud-card hud-legend">
      <span><i class="dot" style="background:#38BDF8;"></i>Evacuating</span>
      <span><i class="dot" style="background:#F59E0B;"></i>Needs assist</span>
      <span><i class="dot" style="background:#10B981;"></i>Safe</span>
      <span><i class="dot" style="background:#EF4444;"></i>Blocked</span>
    </div>
  </div>

  <div class="dock">
    <button type="button" class="primary" id="btn-play">Pause</button>
    <button type="button" id="btn-step">+0.5s</button>
    <button type="button" id="btn-reset">Reset</button>
    <div class="speed-grp" id="speed-grp">
      <button type="button" data-speed="1" aria-pressed="true">1x</button>
      <button type="button" data-speed="2" aria-pressed="false">2x</button>
      <button type="button" data-speed="4" aria-pressed="false">4x</button>
    </div>
    <input type="range" id="timeline" min="0" max="300" step="1" value="0" aria-label="Simulation timeline scrubber" />
    <span class="time-read" id="t-read">0.0 s</span>
  </div>
</div>

<script>{three_js}</script>
<script>{orbit_js}</script>
<script>
(function() {{
  "use strict";
  const PAYLOAD = {payload_json};
  const STATE_SIG = "{state_sig}";
  const STORE_KEY = "evac3d_bridge_" + STATE_SIG;
  const FLOOR_H = 4, FLOOR_SIZE = 20;
  const stage = document.getElementById("stage");

  // Restore persisted UI/playback state across minor Streamlit reruns
  let saved = {{ simTime: 0, playing: true, speed: 1, cam: "free", layers: {{ people: true, routes: true, walls: true, heatmap: false }} }};
  try {{
    const raw = sessionStorage.getItem(STORE_KEY);
    if (raw) {{
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object") {{
        saved = Object.assign(saved, parsed);
        if (parsed.layers) saved.layers = Object.assign({{ people: true, routes: true, walls: true, heatmap: false }}, parsed.layers);
      }}
    }}
  }} catch (e) {{}}

  function persistState() {{
    try {{ sessionStorage.setItem(STORE_KEY, JSON.stringify(saved)); }} catch (e) {{}}
  }}

  function layoutRooms(n) {{
    const cols = Math.min(3, Math.max(1, n));
    const rows = Math.ceil(n / cols);
    const pts = [];
    for (let i = 0; i < n; i++) {{
      const col = i % cols, row = Math.floor(i / cols);
      pts.push({{
        x: cols > 1 ? (col - (cols - 1) / 2) * 6.5 : 0,
        z: rows > 1 ? (row - (rows - 1) / 2) * 11 : 0
      }});
    }}
    return pts;
  }}
  function layoutExits(n) {{
    const pts = [];
    const spacing = n > 1 ? Math.min(11, 16 / (n - 1)) : 0;
    for (let i = 0; i < n; i++) pts.push({{ x: (i - (n - 1) / 2) * spacing, z: 9.9 }});
    return pts;
  }}
  function layoutAssembly(n) {{
    const pts = [];
    const spacing = n > 1 ? Math.min(8, 14 / (n - 1)) : 0;
    for (let i = 0; i < n; i++) pts.push({{ x: (i - (n - 1) / 2) * spacing, z: 14 }});
    return pts;
  }}

  try {{
    const w = stage.clientWidth || 960;
    const h = stage.clientHeight || 520;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0B0F17);
    scene.fog = new THREE.Fog(0x0B0F17, 56, 140);

    const camera = new THREE.PerspectiveCamera(42, w / h, 0.1, 340);
    const renderer = new THREE.WebGLRenderer({{ antialias: true, powerPreference: "high-performance" }});
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    stage.appendChild(renderer.domElement);

    const controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.minDistance = 7;
    controls.maxDistance = 90;
    controls.maxPolarAngle = Math.PI * 0.49;

    // Architectural lighting: Hemisphere + Key + Rim directional light
    scene.add(new THREE.HemisphereLight(0xB8D4F8, 0x0B0F17, 0.78));
    const keyLight = new THREE.DirectionalLight(0xF8FAFC, 0.72);
    keyLight.position.set(22, 36, 18);
    scene.add(keyLight);
    const rimLight = new THREE.DirectionalLight(0x38BDF8, 0.34);
    rimLight.position.set(-24, 14, -22);
    scene.add(rimLight);

    // Grounded precision grid
    const ground = new THREE.Mesh(
      new THREE.BoxGeometry(72, 0.18, 72),
      new THREE.MeshLambertMaterial({{ color: 0x0E1524 }})
    );
    ground.position.set(0, -0.10, 0);
    scene.add(ground);
    const grid = new THREE.GridHelper(72, 36, 0x263248, 0x151E2E);
    grid.position.y = 0.01;
    scene.add(grid);

    const building = PAYLOAD.building || {{ floors: [] }};
    const blockedId = PAYLOAD.blockedExitId || null;
    const wallsGroup = new THREE.Group();
    scene.add(wallsGroup);
    const selTargets = [];
    const animBeacons = [];
    const animBlockedRings = [];

    function addBox(gw, gh, gd, color, x, y, z, parent, opts) {{
      const o = opts || {{}};
      const mat = o.basic
        ? new THREE.MeshBasicMaterial({{ color: color, transparent: !!o.opacity, opacity: o.opacity || 1 }})
        : new THREE.MeshLambertMaterial({{ color: color, transparent: !!o.opacity, opacity: o.opacity || 1 }});
      const geo = new THREE.BoxGeometry(gw, gh, gd);
      const m = new THREE.Mesh(geo, mat);
      m.position.set(x, y, z);
      (parent || scene).add(m);
      if (o.edgeColor !== undefined) {{
        const edges = new THREE.EdgesGeometry(geo);
        const line = new THREE.LineSegments(
          edges,
          new THREE.LineBasicMaterial({{ color: o.edgeColor, transparent: true, opacity: o.edgeOpacity || 0.5 }})
        );
        m.add(line);
      }}
      return m;
    }}

    (building.floors || []).forEach((f, fi) => {{
      const floorY = fi * FLOOR_H;
      // Floor slab with subtle technical edge wireframe
      addBox(FLOOR_SIZE, 0.20, FLOOR_SIZE, 0x111827, 0, floorY - 0.10, 0, scene, {{ edgeColor: 0x334155, edgeOpacity: 0.55 }});

      // Low translucent architectural perimeter walls
      const WH = 1.2, WT = 0.22;
      const wOpts = {{ opacity: 0.36, edgeColor: 0x64748B, edgeOpacity: 0.45 }};
      addBox(FLOOR_SIZE, WH, WT, 0x334155, 0, floorY + WH / 2, -FLOOR_SIZE / 2, wallsGroup, wOpts);
      addBox(FLOOR_SIZE, WH, WT, 0x334155, 0, floorY + WH / 2, FLOOR_SIZE / 2, wallsGroup, wOpts);
      addBox(WT, WH, FLOOR_SIZE, 0x334155, -FLOOR_SIZE / 2, floorY + WH / 2, 0, wallsGroup, wOpts);
      addBox(WT, WH, FLOOR_SIZE, 0x334155, FLOOR_SIZE / 2, floorY + WH / 2, 0, wallsGroup, wOpts);

      // Muted room pads + crisp wireframes so occupant markers pop
      const rooms = (f.rooms && f.rooms.length) ? f.rooms : [{{ id: "r0", name: "Room" }}];
      const rPos = layoutRooms(rooms.length);
      rooms.forEach((r, ri) => {{
        const pad = addBox(
          5.0, 0.18, 5.0, 0x172033, rPos[ri].x, floorY + 0.09, rPos[ri].z,
          scene, {{ edgeColor: 0x475569, edgeOpacity: 0.65 }}
        );
        pad.userData = {{ kind: "Room", name: r.name, floor: f.number, building: building.name, blocked: false }};
        selTargets.push(pad);
      }});

      // Exits — bright semantic beacons (#10B981 open, #EF4444 blocked)
      const exits = f.exits || [];
      const ePos = layoutExits(exits.length);
      exits.forEach((e, ei) => {{
        const isBlocked = (e.id === blockedId);
        const exitColor = isBlocked ? 0xEF4444 : 0x10B981;
        const door = addBox(
          1.45, 2.25, 0.34, exitColor, ePos[ei].x, floorY + 1.12, ePos[ei].z,
          scene, {{ edgeColor: isBlocked ? 0xFCA5A5 : 0x6EE7B7, edgeOpacity: 0.9 }}
        );
        door.userData = {{
          kind: isBlocked ? "Blocked Exit" : "Open Exit",
          name: e.name,
          floor: f.number,
          building: building.name,
          blocked: isBlocked
        }};
        selTargets.push(door);
        if (isBlocked) {{
          const bar = new THREE.Mesh(
            new THREE.BoxGeometry(2.1, 0.24, 0.48),
            new THREE.MeshBasicMaterial({{ color: 0xEF4444 }})
          );
          bar.position.set(ePos[ei].x, floorY + 1.15, ePos[ei].z + 0.14);
          bar.rotation.z = 0.38;
          scene.add(bar);
          const pulseMat = new THREE.MeshBasicMaterial({{ color: 0xEF4444, transparent: true, opacity: 0.55, side: THREE.DoubleSide }});
          const pulseRing = new THREE.Mesh(new THREE.RingGeometry(0.85, 1.12, 24), pulseMat);
          pulseRing.position.set(ePos[ei].x, floorY + 1.12, ePos[ei].z + 0.25);
          scene.add(pulseRing);
          animBlockedRings.push(pulseRing);
        }}
      }});

      // Assembly points — crisp cyan ring + diamond beacon
      const asms = f.assembly || [];
      const aPos = layoutAssembly(asms.length);
      asms.forEach((a, ai) => {{
        const ring = new THREE.Mesh(
          new THREE.RingGeometry(1.35, 1.75, 36),
          new THREE.MeshBasicMaterial({{ color: 0x38BDF8, side: THREE.DoubleSide }})
        );
        ring.rotation.x = -Math.PI / 2;
        ring.position.set(aPos[ai].x, floorY + 0.04, aPos[ai].z);
        scene.add(ring);

        const disc = new THREE.Mesh(
          new THREE.CylinderGeometry(1.32, 1.32, 0.06, 32),
          new THREE.MeshLambertMaterial({{ color: 0x0C4A6E, transparent: true, opacity: 0.72 }})
        );
        disc.position.set(aPos[ai].x, floorY + 0.03, aPos[ai].z);
        scene.add(disc);

        const beacon = new THREE.Mesh(
          new THREE.OctahedronGeometry(0.42, 0),
          new THREE.MeshBasicMaterial({{ color: 0x38BDF8 }})
        );
        beacon.position.set(aPos[ai].x, floorY + 1.3, aPos[ai].z);
        scene.add(beacon);
        animBeacons.push({{ mesh: beacon, baseY: floorY + 1.3, phase: ai * 1.1 + fi }});

        const hit = new THREE.Mesh(
          new THREE.BoxGeometry(3.8, 1.6, 3.8),
          new THREE.MeshBasicMaterial({{ visible: false }})
        );
        hit.position.set(aPos[ai].x, floorY + 0.8, aPos[ai].z);
        hit.userData = {{ kind: "Assembly Point", name: a.name, floor: f.number, building: building.name, blocked: false }};
        scene.add(hit);
        selTargets.push(hit);
      }});

      // Stair core connecting upper floors
      if (fi > 0) {{
        addBox(2.2, FLOOR_H, 2.2, 0x1E293B, -8.2, floorY - FLOOR_H / 2, 0, scene, {{ opacity: 0.75, edgeColor: 0x64748B, edgeOpacity: 0.7 }});
      }}
    }});

    // Occupants & deterministic route lines
    const people = (PAYLOAD.people || []).map(p => {{
      const route = p.route || [];
      const segs = [0];
      let totalLen = 0;
      for (let i = 1; i < route.length; i++) {{
        const a = route[i - 1], b = route[i];
        totalLen += Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z);
        segs.push(totalLen);
      }}
      return Object.assign({{}}, p, {{ segs, routeLen: totalLen }});
    }});

    const geoBody = new THREE.CylinderGeometry(0.16, 0.16, 0.56, 12);
    const geoHead = new THREE.SphereGeometry(0.16, 12, 8);
    const personMeshes = [];
    const routeLines = [];

    people.forEach(p => {{
      const g = new THREE.Group();
      const bodyMat = new THREE.MeshBasicMaterial({{ color: p.needsHelp ? 0xF59E0B : 0x38BDF8 }});
      const body = new THREE.Mesh(geoBody, bodyMat);
      body.position.y = 0.42;
      const head = new THREE.Mesh(geoHead, new THREE.MeshBasicMaterial({{ color: 0xF8FAFC }}));
      head.position.y = 0.84;
      g.add(body); g.add(head);
      scene.add(g);
      p.mesh = g; p.bodyMat = bodyMat;
      personMeshes.push(g);

      if (p.route.length >= 2) {{
        const pts = p.route.map(pt => new THREE.Vector3(pt.x, pt.y + 0.06, pt.z));
        const geo = new THREE.BufferGeometry().setFromPoints(pts);
        const line = new THREE.Line(geo, new THREE.LineBasicMaterial({{
          color: p.needsHelp ? 0xF59E0B : 0x38BDF8, transparent: true, opacity: 0.48
        }}));
        scene.add(line);
        routeLines.push(line);
      }}
    }});

    // Density heatmap layer
    const heatGroup = new THREE.Group();
    const heatCells = [];
    const hGeo = new THREE.PlaneGeometry(0.95, 0.95);
    hGeo.rotateX(-Math.PI / 2);
    for (let cx = 0; cx < 20; cx++) {{
      for (let cz = 0; cz < 18; cz++) {{
        const mat = new THREE.MeshBasicMaterial({{ color: 0xEF4444, transparent: true, opacity: 0, depthWrite: false }});
        const m = new THREE.Mesh(hGeo, mat);
        m.position.set(-9.5 + cx, 0.04, -9.5 + cz);
        heatGroup.add(m);
        heatCells.push({{ x: m.position.x, z: m.position.z, mat }});
      }}
    }}
    scene.add(heatGroup);

    function personPos(p, tSec) {{
      if (p.stuck || !p.route.length) return {{ x: p.route[0].x, y: p.route[0].y, z: p.route[0].z, done: false }};
      const t = tSec - p.delay;
      if (t <= 0) return {{ x: p.route[0].x, y: p.route[0].y, z: p.route[0].z, done: false }};
      const d = t * p.speed;
      if (d >= p.routeLen) {{
        const last = p.route[p.route.length - 1];
        return {{ x: last.x, y: last.y, z: last.z, done: true }};
      }}
      let i = 1;
      while (i < p.segs.length - 1 && p.segs[i] < d) i++;
      const a = p.route[i - 1], b = p.route[i];
      const seg = p.segs[i] - p.segs[i - 1];
      const f = seg > 0 ? (d - p.segs[i - 1]) / seg : 1;
      return {{ x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, z: a.z + (b.z - a.z) * f, done: false }};
    }}

    function updateHeatmap(tSec) {{
      if (!heatGroup.visible) return;
      const counts = new Array(heatCells.length).fill(0);
      let maxC = 1;
      people.forEach(p => {{
        const pos = personPos(p, tSec);
        if (pos.done) return;
        for (let c = 0; c < heatCells.length; c++) {{
          const dx = pos.x - heatCells[c].x, dz = pos.z - heatCells[c].z;
          if (dx * dx + dz * dz < 4.5) counts[c]++;
        }}
      }});
      for (let k = 0; k < counts.length; k++) if (counts[k] > maxC) maxC = counts[k];
      heatCells.forEach((cell, i) => {{
        const v = counts[i] / maxC;
        cell.mat.opacity = v === 0 ? 0 : 0.16 + 0.56 * v;
        cell.mat.color.setHSL(0.02 + 0.34 * (1 - v), 0.9, 0.55);
      }});
    }}

    const maxSec = Math.max(15, Math.ceil(((PAYLOAD.metrics && PAYLOAD.metrics.totalTimeSec) || 20) + 2));
    const TMAX = maxSec * 10;
    const slider = document.getElementById("timeline");
    slider.max = String(TMAX);
    saved.simTime = Math.max(0, Math.min(TMAX, saved.simTime || 0));

    function applyCamera(preset) {{
      saved.cam = preset;
      const bh = Math.max(1, (building.floors || []).length) * FLOOR_H;
      let pos, tgt;
      if (preset === "top") {{ pos = [0.01, bh * 2.8 + 15, 0.01]; tgt = [0, bh / 2, 2]; }}
      else if (preset === "front") {{ pos = [0, bh * 0.8 + 3, 24 + bh]; tgt = [0, bh / 2, 0]; }}
      else if (preset === "assembly") {{ pos = [9, bh * 0.65 + 4, 26 + bh * 0.3]; tgt = [0, bh / 2, 9]; }}
      else {{ pos = [21 + bh, 15 + bh, 23 + bh]; tgt = [0, bh / 2, 2]; }}
      camera.position.set(pos[0], pos[1], pos[2]);
      controls.target.set(tgt[0], tgt[1], tgt[2]);
      controls.update();
      document.querySelectorAll("[data-cam]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.cam === preset)));
      persistState();
    }}

    function applyLayers() {{
      personMeshes.forEach(m => m.visible = saved.layers.people);
      routeLines.forEach(r => r.visible = saved.layers.routes);
      wallsGroup.visible = saved.layers.walls;
      heatGroup.visible = saved.layers.heatmap;
      document.querySelectorAll("[data-layer]").forEach(b => b.setAttribute("aria-pressed", String(!!saved.layers[b.dataset.layer])));
      if (saved.layers.heatmap) updateHeatmap(saved.simTime / 10);
    }}

    function syncPlayUI() {{
      document.getElementById("btn-play").textContent = saved.playing ? "Pause" : "Play";
      document.querySelectorAll("#speed-grp button").forEach(x => x.setAttribute("aria-pressed", String(parseInt(x.dataset.speed, 10) === saved.speed)));
    }}

    function renderFrame() {{
      const tSec = saved.simTime / 10;
      let evac = 0;
      people.forEach(p => {{
        const pos = personPos(p, tSec);
        p.mesh.position.set(pos.x, pos.y, pos.z);
        p.bodyMat.color.setHex(pos.done ? 0x10B981 : (p.needsHelp ? 0xF59E0B : 0x38BDF8));
        if (pos.done) evac++;
      }});
      updateHeatmap(tSec);

      const total = people.length;
      document.getElementById("m-time").textContent = tSec.toFixed(1) + " s";
      document.getElementById("m-evac").textContent = evac + "/" + total;
      document.getElementById("m-left").textContent = String(total - evac);
      document.getElementById("m-exit").textContent = (PAYLOAD.metrics && PAYLOAD.metrics.busiestExit) || "—";
      document.getElementById("t-read").textContent = tSec.toFixed(1) + " s";
      if (document.activeElement !== slider) slider.value = String(Math.round(saved.simTime));

      const doneEl = document.getElementById("done-badge");
      if (total > 0 && evac >= total) {{
        doneEl.style.display = "block";
        if (saved.playing) {{ saved.playing = false; syncPlayUI(); persistState(); }}
      }} else {{
        doneEl.style.display = "none";
      }}
    }}

    applyCamera(saved.cam);
    applyLayers();
    syncPlayUI();

    document.getElementById("btn-play").addEventListener("click", () => {{
      if (saved.simTime >= TMAX && !saved.playing) saved.simTime = 0;
      saved.playing = !saved.playing;
      syncPlayUI();
      persistState();
    }});
    document.getElementById("btn-step").addEventListener("click", () => {{
      saved.playing = false;
      saved.simTime = Math.min(TMAX, saved.simTime + 5);
      syncPlayUI(); renderFrame(); persistState();
    }});
    document.getElementById("btn-reset").addEventListener("click", () => {{
      saved.playing = false;
      saved.simTime = 0;
      syncPlayUI(); renderFrame(); persistState();
    }});
    document.querySelectorAll("#speed-grp button").forEach(btn => {{
      btn.addEventListener("click", () => {{
        saved.speed = parseInt(btn.dataset.speed, 10) || 1;
        syncPlayUI(); persistState();
      }});
    }});
    slider.addEventListener("input", () => {{
      saved.playing = false;
      saved.simTime = parseInt(slider.value, 10) || 0;
      syncPlayUI(); renderFrame(); persistState();
    }});
    document.querySelectorAll("[data-cam]").forEach(btn => {{
      btn.addEventListener("click", () => applyCamera(btn.dataset.cam));
    }});
    document.querySelectorAll("[data-layer]").forEach(btn => {{
      btn.addEventListener("click", () => {{
        const l = btn.dataset.layer;
        saved.layers[l] = !saved.layers[l];
        applyLayers(); persistState();
      }});
    }});

    // Click-to-inspect raycaster (distinguishes click vs orbit drag)
    let pDown = null;
    renderer.domElement.addEventListener("pointerdown", e => {{ pDown = {{ x: e.clientX, y: e.clientY }}; }});
    renderer.domElement.addEventListener("pointerup", e => {{
      if (!pDown) return;
      const dx = e.clientX - pDown.x, dy = e.clientY - pDown.y;
      pDown = null;
      if (dx * dx + dy * dy > 25) return;
      const rect = renderer.domElement.getBoundingClientRect();
      const nx = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      const ny = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      const ray = new THREE.Raycaster();
      ray.setFromCamera({{ x: nx, y: ny }}, camera);
      const hits = ray.intersectObjects(selTargets);
      const info = document.getElementById("sel-info");
      if (hits.length) {{
        const u = hits[0].object.userData;
        const tagCls = u.blocked ? "tag blocked" : "tag";
        info.innerHTML = "<strong>" + u.name + "</strong><span class='" + tagCls + "'>" + u.kind + "</span> · " + u.building + " · Floor " + u.floor;
      }} else {{
        info.textContent = "Drag to orbit · Scroll to zoom · Click a room, exit, or assembly point to inspect.";
      }}
    }});

    window.addEventListener("resize", () => {{
      const nw = stage.clientWidth || 960;
      const nh = stage.clientHeight || 520;
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    }});

    // Clean disposal on iframe unload to prevent WebGL context leaks on page switch
    window.addEventListener("beforeunload", () => {{
      persistState();
      try {{ controls.dispose(); renderer.dispose(); }} catch (e) {{}}
    }});

    let lastTs = performance.now();
    let persistTick = 0;
    function loop(now) {{
      requestAnimationFrame(loop);
      const dt = Math.min((now - lastTs) / 1000, 0.1);
      lastTs = now;
      const tAnim = now * 0.002;
      for (let i = 0; i < animBeacons.length; i++) {{
        const b = animBeacons[i];
        b.mesh.rotation.y += dt * 1.6;
        b.mesh.position.y = b.baseY + Math.sin(tAnim * 1.4 + b.phase) * 0.18;
      }}
      for (let i = 0; i < animBlockedRings.length; i++) {{
        const r = animBlockedRings[i];
        const s = 1.0 + 0.35 * ((Math.sin(tAnim * 2.5 + i) + 1) * 0.5);
        r.scale.set(s, s, 1);
        r.material.opacity = 0.25 + 0.45 * ((Math.cos(tAnim * 2.5 + i) + 1) * 0.5);
      }}
      if (saved.playing) {{
        saved.simTime = Math.min(TMAX, saved.simTime + dt * 10 * saved.speed);
        if (saved.simTime >= TMAX) {{ saved.playing = false; syncPlayUI(); persistState(); }}
        renderFrame();
        persistTick += dt;
        if (persistTick > 0.5) {{ persistTick = 0; persistState(); }}
      }}
      controls.update();
      renderer.render(scene, camera);
    }}
    renderFrame();
    requestAnimationFrame(loop);
  }} catch (err) {{
    stage.innerHTML = '<div class="err-box"><strong>3D WebGL Renderer Unavailable</strong><br>' + err.message + '</div>';
  }}
}})();
</script>
</body>
</html>
"""
    components.html(html, height=height, scrolling=False)
