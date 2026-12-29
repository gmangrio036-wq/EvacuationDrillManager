"""Deterministic Python evacuation simulation engine.

Computes 3D coordinates, route paths, blocked-exit rerouting, per-exit
utilization, evacuation timeline curve, and summary metrics directly from
the database building & people records. Used both for analytics charts and
to feed the Three.js 3D WebGL viewer.
"""
from __future__ import annotations

import math
from typing import Any

FLOOR_H = 4.0
FLOOR_SIZE = 20.0


def layout_rooms(n: int) -> list[dict[str, float]]:
    cols = min(3, max(1, n))
    rows = math.ceil(n / cols) if n > 0 else 1
    pts: list[dict[str, float]] = []
    for i in range(n):
        col = i % cols
        row = i // cols
        pts.append({
            "x": (col - (cols - 1) / 2.0) * 6.5 if cols > 1 else 0.0,
            "z": (row - (rows - 1) / 2.0) * 11.0 if rows > 1 else 0.0,
        })
    return pts


def layout_exits(n: int) -> list[dict[str, float]]:
    pts: list[dict[str, float]] = []
    spacing = min(11.0, 16.0 / (n - 1)) if n > 1 else 0.0
    for i in range(n):
        pts.append({"x": (i - (n - 1) / 2.0) * spacing, "z": 9.9})
    return pts


def layout_assembly(n: int) -> list[dict[str, float]]:
    pts: list[dict[str, float]] = []
    spacing = min(8.0, 14.0 / (n - 1)) if n > 1 else 0.0
    for i in range(n):
        pts.append({"x": (i - (n - 1) / 2.0) * spacing, "z": 14.0})
    return pts


def _pick_default_blocked_exit(building: dict[str, Any]) -> str | None:
    for f in building.get("floors", []):
        for e in f.get("exits", []):
            nm = (e.get("name") or "").lower()
            if "exit a" in nm or "exit 1" in nm or "first" in nm:
                return e["id"]
    for f in building.get("floors", []):
        if f.get("exits"):
            return f["exits"][0]["id"]
    return None


def find_exit_name(building: dict[str, Any], exit_id: str | None) -> str:
    if not exit_id:
        return ""
    for f in building.get("floors", []):
        for e in f.get("exits", []):
            if e["id"] == exit_id:
                return e["name"]
    return ""


def compute_simulation(
    building: dict[str, Any],
    people_records: list[dict[str, Any]],
    scenario: str = "normal",
    people_count: int = 20,
    blocked_exit_id: str | None = None,
) -> dict[str, Any]:
    """Run deterministic evacuation pathfinding and return full telemetry + 3D payload."""
    floors = building.get("floors", [])
    if scenario == "more":
        people_count = max(people_count, 30)
    people_count = max(1, min(int(people_count), 60))

    effective_blocked_id = blocked_exit_id
    if scenario == "blocked" and not effective_blocked_id:
        effective_blocked_id = _pick_default_blocked_exit(building)

    spots: list[tuple[dict[str, Any], int, dict[str, Any], int]] = []
    for fi, f in enumerate(floors):
        rooms = f.get("rooms") or [{"id": f"room-{fi}-0", "name": "Room"}]
        for ri, r in enumerate(rooms):
            spots.append((f, fi, r, ri))

    if not spots:
        return {
            "building": building,
            "scenario": scenario,
            "blockedExitId": effective_blocked_id,
            "blockedExitName": find_exit_name(building, effective_blocked_id),
            "people": [],
            "metrics": {
                "peopleCount": 0,
                "evacuatedCount": 0,
                "stuckCount": 0,
                "totalTimeSec": 0.0,
                "avgTimeSec": 0.0,
                "busiestExit": "None",
                "exitBreakdown": {},
            },
            "curve": [],
        }

    floor_idx_by_id = {f["id"]: fi for fi, f in enumerate(floors)}
    real_people = [p for p in people_records if p.get("buildingId") == building.get("id")]

    sim_people: list[dict[str, Any]] = []
    exit_counts: dict[str, int] = {}
    arrival_times: list[float] = []
    stuck_count = 0

    for i in range(people_count):
        f_obj, fi, r_obj, ri = spots[i % len(spots)]
        rp = real_people[i] if i < len(real_people) else None

        if rp:
            if rp.get("floorId") in floor_idx_by_id:
                fi = floor_idx_by_id[rp["floorId"]]
                f_obj = floors[fi]
            if rp.get("roomId"):
                for ridx, r_cand in enumerate(f_obj.get("rooms") or []):
                    if r_cand["id"] == rp["roomId"]:
                        r_obj = r_cand
                        ri = ridx
                        break

        floor_y = fi * FLOOR_H
        r_pos = layout_rooms(len(f_obj.get("rooms") or [1]))
        pos = r_pos[min(ri, len(r_pos) - 1)]
        start = {
            "x": round(pos["x"] + ((i % 3) - 1) * 0.65, 3),
            "y": round(floor_y + 0.5, 3),
            "z": round(pos["z"] + ((i % 5) - 2) * 0.45, 3),
            "floor": f_obj["number"],
        }

        exits = f_obj.get("exits") or []
        open_exits = [e for e in exits if e["id"] != effective_blocked_id]
        exit_wp = None
        best_d = float("inf")
        if open_exits:
            e_pos = layout_exits(len(exits))
            for e in open_exits:
                idx = exits.index(e)
                ep = e_pos[min(idx, len(e_pos) - 1)]
                d2 = (ep["x"] - start["x"]) ** 2 + (ep["z"] - start["z"]) ** 2
                if d2 < best_d:
                    best_d = d2
                    exit_wp = {
                        "x": round(ep["x"], 3),
                        "y": round(start["y"], 3),
                        "z": round(ep["z"], 3),
                        "exitId": e["id"],
                        "name": e["name"],
                    }

        asms = f_obj.get("assembly") or []
        asm_wp = None
        if asms:
            a_pos = layout_assembly(len(asms))
            best_ai = min(
                range(len(asms)),
                key=lambda ai: (a_pos[ai]["x"] - start["x"]) ** 2,
            )
            asm_wp = {
                "x": round(a_pos[best_ai]["x"], 3),
                "y": round(start["y"], 3),
                "z": round(a_pos[best_ai]["z"], 3),
                "assemblyId": asms[best_ai]["id"],
                "name": asms[best_ai]["name"],
            }

        route = [start]
        if exit_wp:
            route.append(exit_wp)
        if asm_wp:
            route.append(asm_wp)

        total_len = 0.0
        for j in range(1, len(route)):
            a, b = route[j - 1], route[j]
            total_len += math.sqrt(
                (b["x"] - a["x"]) ** 2 + (b["y"] - a["y"]) ** 2 + (b["z"] - a["z"]) ** 2
            )

        needs_help = bool(rp.get("needsHelp")) if rp else (i % 11 == 0)
        speed = (0.78 if needs_help else 1.12) + (i % 7) * 0.05
        delay = (i % 9) * 0.45
        stuck = len(route) < 2

        if stuck:
            stuck_count += 1
            eta = None
        else:
            eta = round(delay + total_len / speed, 2)
            arrival_times.append(eta)

        chosen_exit_name = exit_wp["name"] if exit_wp else "Blocked (no exit)"
        exit_counts[chosen_exit_name] = exit_counts.get(chosen_exit_name, 0) + 1

        sim_people.append({
            "id": rp["id"] if rp else f"sim-{i + 1}",
            "name": rp["name"] if rp else f"Occupant {i + 1}",
            "needsHelp": needs_help,
            "isRegistered": bool(rp),
            "floor": f_obj["number"],
            "roomName": r_obj.get("name", "Room"),
            "exitName": chosen_exit_name,
            "exitId": exit_wp["exitId"] if exit_wp else None,
            "speed": round(speed, 3),
            "delay": round(delay, 3),
            "routeLength": round(total_len, 2),
            "etaSec": eta,
            "stuck": stuck,
            "route": route,
        })

    max_time = max(arrival_times, default=0.0)
    avg_time = sum(arrival_times) / len(arrival_times) if arrival_times else 0.0
    busiest_exit = max(exit_counts.items(), key=lambda kv: kv[1])[0] if exit_counts else "None"
    busiest_label = f"{busiest_exit} ({exit_counts[busiest_exit]})" if exit_counts else "None"

    # Time series curve for Plotly (evacuated count every 1 second)
    curve_max = max(5, int(math.ceil(max_time)) + 2)
    curve = []
    for t in range(curve_max + 1):
        evac = sum(1 for a in arrival_times if a <= t)
        curve.append({
            "timeSec": t,
            "evacuated": evac,
            "remaining": len(sim_people) - evac,
            "pct": round(evac / len(sim_people) * 100, 1) if sim_people else 0.0,
        })

    return {
        "building": building,
        "scenario": scenario,
        "blockedExitId": effective_blocked_id,
        "blockedExitName": find_exit_name(building, effective_blocked_id),
        "people": sim_people,
        "metrics": {
            "peopleCount": len(sim_people),
            "evacuatedCount": len(arrival_times),
            "stuckCount": stuck_count,
            "totalTimeSec": round(max_time, 1),
            "avgTimeSec": round(avg_time, 1),
            "busiestExit": busiest_label,
            "exitBreakdown": exit_counts,
        },
        "curve": curve,
    }
