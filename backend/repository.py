"""Repository / service layer for all CRUD, roll call, reporting, and data tools."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import selectinload

from backend.database import session_scope
from backend.models import (
    AppSetting,
    AssemblyPoint,
    Base,
    Building,
    Drill,
    EventLog,
    ExitPoint,
    Floor,
    Instruction,
    Person,
    RollCallEntry,
    Room,
    SimulationRun,
)
from backend.seed import new_id, seed_if_empty

STATUS_OPTS = ["safe", "missing", "needs-help", "unknown"]
STATUS_LABELS = {
    "safe": "Safe",
    "missing": "Missing",
    "needs-help": "Needs help",
    "unknown": "Unknown",
}
ROLE_PERMS = {
    "admin": {"drill": True, "rollcall": True, "instructions": True, "buildings": True, "people": True, "data": True},
    "warden": {"drill": True, "rollcall": True, "instructions": False, "buildings": False, "people": False, "data": False},
    "occupant": {"drill": False, "rollcall": False, "instructions": False, "buildings": False, "people": False, "data": False},
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def format_duration(started_iso: str | None, ended_iso: str | None) -> str:
    if not started_iso or not ended_iso:
        return ""
    try:
        s = datetime.fromisoformat(started_iso)
        e = datetime.fromisoformat(ended_iso)
        secs = max(0, int((e - s).total_seconds()))
        m, sec = divmod(secs, 60)
        h, m = divmod(m, 60)
        if h:
            return f"{h} h {m} min {sec} sec"
        return f"{m} min {sec} sec"
    except Exception:
        return ""


def _log(session, event_type: str, message: str) -> None:
    session.add(EventLog(id=new_id("evt"), event_type=event_type, message=message))


# ---------------- Settings / Role ----------------
def get_active_role() -> str:
    with session_scope() as session:
        row = session.get(AppSetting, "active_role")
        if row and row.value in ROLE_PERMS:
            return row.value
        return "admin"


def set_active_role(role: str) -> str:
    role = role.lower()
    if role not in ROLE_PERMS:
        raise ValueError(f"Invalid role: {role}")
    with session_scope() as session:
        row = session.get(AppSetting, "active_role")
        if row:
            row.value = role
        else:
            session.add(AppSetting(key="active_role", value=role))
        _log(session, "role", f"Training role switched to {role.title()}")
    return role


# ---------------- Buildings / Floors / Rooms / Exits / Assembly ----------------
def _serialize_building(b: Building) -> dict[str, Any]:
    return {
        "id": b.id,
        "name": b.name,
        "description": b.description,
        "floors": [
            {
                "id": f.id,
                "number": f.number,
                "label": f.label or f"Floor {f.number}",
                "rooms": [{"id": r.id, "name": r.name} for r in f.rooms],
                "exits": [{"id": x.id, "name": x.name} for x in f.exits],
                "assembly": [{"id": a.id, "name": a.name} for a in f.assembly_points],
            }
            for f in sorted(b.floors, key=lambda fl: fl.number)
        ],
    }


def list_buildings() -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = (
            select(Building)
            .options(
                selectinload(Building.floors).selectinload(Floor.rooms),
                selectinload(Building.floors).selectinload(Floor.exits),
                selectinload(Building.floors).selectinload(Floor.assembly_points),
            )
            .order_by(Building.name)
        )
        rows = session.scalars(stmt).all()
        return [_serialize_building(b) for b in rows]


def get_building(building_id: str) -> dict[str, Any] | None:
    with session_scope() as session:
        stmt = (
            select(Building)
            .where(Building.id == building_id)
            .options(
                selectinload(Building.floors).selectinload(Floor.rooms),
                selectinload(Building.floors).selectinload(Floor.exits),
                selectinload(Building.floors).selectinload(Floor.assembly_points),
            )
        )
        b = session.scalars(stmt).first()
        return _serialize_building(b) if b else None


def create_building(name: str, description: str = "") -> dict[str, Any]:
    name = name.strip()
    if not name:
        raise ValueError("Building name is required.")
    with session_scope() as session:
        b = Building(id=new_id("bld"), name=name, description=description.strip())
        f = Floor(id=new_id("flr"), building_id=b.id, number=1, label="Ground Floor")
        session.add_all([
            b,
            f,
            Room(id=new_id("rm"), floor_id=f.id, name="Main Room"),
            ExitPoint(id=new_id("ex"), floor_id=f.id, name="Exit 1"),
            AssemblyPoint(id=new_id("ap"), floor_id=f.id, name="Assembly Point 1"),
        ])
        _log(session, "building", f"Building '{name}' created")
        return get_building_in_session(session, b.id)


def get_building_in_session(session, building_id: str) -> dict[str, Any]:
    stmt = (
        select(Building)
        .where(Building.id == building_id)
        .options(
            selectinload(Building.floors).selectinload(Floor.rooms),
            selectinload(Building.floors).selectinload(Floor.exits),
            selectinload(Building.floors).selectinload(Floor.assembly_points),
        )
    )
    b = session.scalars(stmt).one()
    return _serialize_building(b)


def update_building(building_id: str, name: str, description: str = "") -> dict[str, Any]:
    name = name.strip()
    if not name:
        raise ValueError("Building name cannot be empty.")
    with session_scope() as session:
        b = session.get(Building, building_id)
        if not b:
            raise ValueError("Building not found.")
        b.name = name
        b.description = description.strip()
        _log(session, "building", f"Building renamed/updated: '{name}'")
        return get_building_in_session(session, building_id)


def delete_building(building_id: str) -> None:
    with session_scope() as session:
        b = session.get(Building, building_id)
        if not b:
            return
        name = b.name
        session.delete(b)
        _log(session, "building", f"Building '{name}' deleted")


def add_floor(building_id: str, number: int | None = None, label: str = "") -> dict[str, Any]:
    with session_scope() as session:
        b = session.scalars(
            select(Building).where(Building.id == building_id).options(selectinload(Building.floors))
        ).first()
        if not b:
            raise ValueError("Building not found.")
        if number is None:
            number = max((f.number for f in b.floors), default=0) + 1
        f = Floor(id=new_id("flr"), building_id=b.id, number=number, label=label.strip() or f"Floor {number}")
        session.add_all([
            f,
            Room(id=new_id("rm"), floor_id=f.id, name="Room 1"),
            ExitPoint(id=new_id("ex"), floor_id=f.id, name=f"Exit F{number}"),
            AssemblyPoint(id=new_id("ap"), floor_id=f.id, name="AP 1"),
        ])
        _log(session, "building", f"Added Floor {number} to '{b.name}'")
        return get_building_in_session(session, building_id)


def delete_floor(floor_id: str) -> None:
    with session_scope() as session:
        f = session.get(Floor, floor_id)
        if not f:
            return
        session.delete(f)
        _log(session, "building", f"Deleted Floor {f.number}")


def update_floor_layout(
    floor_id: str,
    rooms: list[str],
    exits: list[str],
    assembly_points: list[str],
    label: str | None = None,
) -> None:
    with session_scope() as session:
        f = session.scalars(
            select(Floor)
            .where(Floor.id == floor_id)
            .options(
                selectinload(Floor.rooms),
                selectinload(Floor.exits),
                selectinload(Floor.assembly_points),
            )
        ).first()
        if not f:
            raise ValueError("Floor not found.")
        if label is not None:
            f.label = label.strip() or f"Floor {f.number}"

        # Sync rooms preserving existing IDs where names match
        clean_rooms = [x.strip() for x in rooms if x.strip()]
        existing_rooms = {r.name: r for r in f.rooms}
        for r in list(f.rooms):
            if r.name not in clean_rooms:
                session.delete(r)
        for nm in clean_rooms:
            if nm not in existing_rooms:
                session.add(Room(id=new_id("rm"), floor_id=f.id, name=nm))

        clean_exits = [x.strip() for x in exits if x.strip()]
        existing_exits = {x.name: x for x in f.exits}
        for x in list(f.exits):
            if x.name not in clean_exits:
                session.delete(x)
        for nm in clean_exits:
            if nm not in existing_exits:
                session.add(ExitPoint(id=new_id("ex"), floor_id=f.id, name=nm))

        clean_asm = [x.strip() for x in assembly_points if x.strip()]
        existing_asm = {a.name: a for a in f.assembly_points}
        for a in list(f.assembly_points):
            if a.name not in clean_asm:
                session.delete(a)
        for nm in clean_asm:
            if nm not in existing_asm:
                session.add(AssemblyPoint(id=new_id("ap"), floor_id=f.id, name=nm))

        _log(session, "building", f"Updated Floor {f.number} layout ({len(clean_rooms)} rooms, {len(clean_exits)} exits)")


# ---------------- People ----------------
def list_people() -> list[dict[str, Any]]:
    with session_scope() as session:
        b_map = {b.id: b.name for b in session.scalars(select(Building)).all()}
        f_map = {f.id: f.number for f in session.scalars(select(Floor)).all()}
        r_map = {r.id: r.name for r in session.scalars(select(Room)).all()}
        rows = session.scalars(select(Person).order_by(Person.name)).all()
        return [
            {
                "id": p.id,
                "name": p.name,
                "role": p.role,
                "buildingId": p.building_id,
                "buildingName": b_map.get(p.building_id or "", "Unassigned"),
                "floorId": p.floor_id,
                "floorNumber": f_map.get(p.floor_id or ""),
                "roomId": p.room_id,
                "roomName": r_map.get(p.room_id or "", "Unassigned"),
                "needsHelp": bool(p.needs_help),
                "createdAt": _iso(p.created_at),
            }
            for p in rows
        ]


def create_person(
    name: str,
    role: str = "Occupant",
    building_id: str | None = None,
    floor_id: str | None = None,
    room_id: str | None = None,
    needs_help: bool = False,
) -> dict[str, Any]:
    name = name.strip()
    if not name:
        raise ValueError("Person name is required.")
    with session_scope() as session:
        p = Person(
            id=new_id("per"),
            name=name,
            role=role,
            building_id=building_id or None,
            floor_id=floor_id or None,
            room_id=room_id or None,
            needs_help=bool(needs_help),
        )
        session.add(p)
        _log(session, "people", f"Added person '{name}' ({role})")
        return {"id": p.id, "name": p.name}


def update_person_needs_help(person_id: str, needs_help: bool) -> None:
    with session_scope() as session:
        p = session.get(Person, person_id)
        if not p:
            raise ValueError("Person not found.")
        p.needs_help = bool(needs_help)


def delete_person(person_id: str) -> None:
    with session_scope() as session:
        p = session.get(Person, person_id)
        if not p:
            return
        name = p.name
        session.delete(p)
        _log(session, "people", f"Removed person '{name}'")


# ---------------- Drills & Roll Call ----------------
def _serialize_drill(d: Drill, b_map: dict[str, str]) -> dict[str, Any]:
    started = _iso(d.started_at)
    ended = _iso(d.ended_at)
    return {
        "id": d.id,
        "name": d.name,
        "type": d.drill_type,
        "buildingId": d.building_id,
        "buildingName": b_map.get(d.building_id or "", "All / Unknown"),
        "notes": d.notes,
        "startedAt": started,
        "endedAt": ended,
        "isActive": bool(d.is_active),
        "duration": format_duration(started, ended),
    }


def list_drills() -> list[dict[str, Any]]:
    with session_scope() as session:
        b_map = {b.id: b.name for b in session.scalars(select(Building)).all()}
        rows = session.scalars(select(Drill).order_by(Drill.started_at.desc())).all()
        return [_serialize_drill(d, b_map) for d in rows]


def get_active_drill() -> dict[str, Any] | None:
    with session_scope() as session:
        b_map = {b.id: b.name for b in session.scalars(select(Building)).all()}
        d = session.scalars(
            select(Drill).where(Drill.is_active.is_(True)).order_by(Drill.started_at.desc())
        ).first()
        return _serialize_drill(d, b_map) if d else None


def start_drill(name: str, drill_type: str, building_id: str | None, notes: str = "") -> dict[str, Any]:
    name = name.strip() or "Evacuation Drill"
    with session_scope() as session:
        existing = session.scalars(select(Drill).where(Drill.is_active.is_(True))).first()
        if existing:
            raise ValueError(f"Drill '{existing.name}' is already active. End it first.")
        d = Drill(
            id=new_id("drl"),
            name=name,
            drill_type=drill_type,
            building_id=building_id or None,
            notes=notes.strip(),
            started_at=utcnow(),
            is_active=True,
        )
        session.add(d)
        _log(session, "drill-start", f"{name} ({drill_type}) started")
        b_map = {b.id: b.name for b in session.scalars(select(Building)).all()}
        return _serialize_drill(d, b_map)


def end_drill(drill_id: str | None = None) -> dict[str, Any] | None:
    with session_scope() as session:
        if drill_id:
            d = session.get(Drill, drill_id)
        else:
            d = session.scalars(select(Drill).where(Drill.is_active.is_(True))).first()
        if not d:
            return None
        d.ended_at = utcnow()
        d.is_active = False
        _log(session, "drill-end", f"{d.name} ended")
        b_map = {b.id: b.name for b in session.scalars(select(Building)).all()}
        return _serialize_drill(d, b_map)


def get_rollcall_map(drill_id: str) -> dict[str, str]:
    with session_scope() as session:
        rows = session.scalars(
            select(RollCallEntry).where(RollCallEntry.drill_id == drill_id)
        ).all()
        return {r.person_id: r.status for r in rows}


def set_rollcall_status(drill_id: str, person_id: str, status: str) -> None:
    if status not in STATUS_OPTS:
        raise ValueError(f"Invalid roll call status: {status}")
    with session_scope() as session:
        existing = session.scalars(
            select(RollCallEntry).where(
                RollCallEntry.drill_id == drill_id,
                RollCallEntry.person_id == person_id,
            )
        ).first()
        if existing:
            existing.status = status
            existing.updated_at = utcnow()
        else:
            session.add(
                RollCallEntry(
                    id=new_id("rc"),
                    drill_id=drill_id,
                    person_id=person_id,
                    status=status,
                    updated_at=utcnow(),
                )
            )
        person = session.get(Person, person_id)
        pname = person.name if person else person_id
        _log(session, "rollcall", f"{pname} marked {STATUS_LABELS[status]}")


def clear_rollcall(drill_id: str) -> None:
    with session_scope() as session:
        session.execute(delete(RollCallEntry).where(RollCallEntry.drill_id == drill_id))
        _log(session, "rollcall", "Roll call statuses cleared")


def get_rollcall_counts(drill_id: str | None) -> dict[str, int]:
    people = list_people()
    rc = get_rollcall_map(drill_id) if drill_id else {}
    counts = {"safe": 0, "missing": 0, "needs-help": 0, "unknown": 0, "unmarked": 0, "total": len(people)}
    for p in people:
        st = rc.get(p["id"])
        if st in counts:
            counts[st] += 1
        else:
            counts["unmarked"] += 1
    return counts


# ---------------- Instructions ----------------
def get_instruction(building_id: str | None = None) -> str:
    with session_scope() as session:
        if building_id:
            row = session.scalars(
                select(Instruction).where(Instruction.building_id == building_id)
            ).first()
        else:
            row = session.scalars(
                select(Instruction).where(Instruction.building_id.is_(None))
            ).first()
        return row.content if row else ""


def save_instruction(content: str, building_id: str | None = None) -> None:
    with session_scope() as session:
        if building_id:
            row = session.scalars(
                select(Instruction).where(Instruction.building_id == building_id)
            ).first()
        else:
            row = session.scalars(
                select(Instruction).where(Instruction.building_id.is_(None))
            ).first()
        if row:
            row.content = content
            row.updated_at = utcnow()
        else:
            session.add(
                Instruction(
                    id=new_id("ins"),
                    building_id=building_id or None,
                    content=content,
                    updated_at=utcnow(),
                )
            )
        scope = "building-specific" if building_id else "general"
        _log(session, "instructions", f"Updated {scope} emergency instructions")


# ---------------- Events ----------------
def list_events(limit: int = 100) -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = session.scalars(
            select(EventLog).order_by(EventLog.created_at.desc()).limit(limit)
        ).all()
        return [
            {
                "id": e.id,
                "ts": _iso(e.created_at),
                "type": e.event_type,
                "message": e.message,
            }
            for e in rows
        ]


def clear_events() -> None:
    with session_scope() as session:
        session.execute(delete(EventLog))


# ---------------- Simulation Runs ----------------
def save_simulation_run(
    building_id: str | None,
    building_name: str,
    scenario: str,
    blocked_exit_name: str,
    people_count: int,
    total_time_sec: float,
    evacuated_count: int,
    stuck_count: int,
    busiest_exit: str,
) -> dict[str, Any]:
    with session_scope() as session:
        run = SimulationRun(
            id=new_id("sim"),
            building_id=building_id or None,
            building_name=building_name,
            scenario=scenario,
            blocked_exit_name=blocked_exit_name or "",
            people_count=int(people_count),
            total_time_sec=float(total_time_sec),
            evacuated_count=int(evacuated_count),
            stuck_count=int(stuck_count),
            busiest_exit=busiest_exit or "",
        )
        session.add(run)
        _log(
            session,
            "simulation",
            f"Saved 3D sim run for {building_name} ({scenario}): {evacuated_count}/{people_count} evacuated in {total_time_sec:.1f}s",
        )
        return {"id": run.id}


def list_simulation_runs(limit: int = 30) -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = session.scalars(
            select(SimulationRun).order_by(SimulationRun.created_at.desc()).limit(limit)
        ).all()
        return [
            {
                "id": r.id,
                "buildingId": r.building_id,
                "buildingName": r.building_name,
                "scenario": r.scenario,
                "blockedExit": r.blocked_exit_name,
                "peopleCount": r.people_count,
                "totalTimeSec": round(r.total_time_sec, 2),
                "evacuatedCount": r.evacuated_count,
                "stuckCount": r.stuck_count,
                "busiestExit": r.busiest_exit,
                "createdAt": _iso(r.created_at),
            }
            for r in rows
        ]


# ---------------- Dashboard Stats ----------------
def get_dashboard_snapshot() -> dict[str, Any]:
    with session_scope() as session:
        b_count = session.scalar(select(func.count(Building.id))) or 0
        p_count = session.scalar(select(func.count(Person.id))) or 0
        d_count = session.scalar(select(func.count(Drill.id))) or 0
        s_count = session.scalar(select(func.count(SimulationRun.id))) or 0
        assist_count = session.scalar(select(func.count(Person.id)).where(Person.needs_help.is_(True))) or 0
    ad = get_active_drill()
    open_rc = get_rollcall_counts(ad["id"])["unmarked"] if ad else 0
    return {
        "buildings": b_count,
        "people": p_count,
        "needsHelp": assist_count,
        "drills": d_count,
        "simulations": s_count,
        "openRollCall": open_rc,
        "activeDrill": ad,
        "role": get_active_role(),
    }


# ---------------- Export / Import / Reset ----------------
def export_all_data() -> dict[str, Any]:
    buildings = list_buildings()
    people = list_people()
    drills = list_drills()
    events = list_events(limit=500)
    sim_runs = list_simulation_runs(limit=200)
    with session_scope() as session:
        instr_rows = session.scalars(select(Instruction)).all()
        instructions = {r.building_id or "": r.content for r in instr_rows}
        rc_rows = session.scalars(select(RollCallEntry)).all()
        rollcall: dict[str, dict[str, str]] = {}
        for rc in rc_rows:
            rollcall.setdefault(rc.drill_id, {})[rc.person_id] = rc.status
    return {
        "role": get_active_role(),
        "buildings": buildings,
        "people": people,
        "drills": drills,
        "rollcall": rollcall,
        "instructions": instructions,
        "events": events,
        "simulationRuns": sim_runs,
    }


def reset_database() -> None:
    """Wipe all tables and re-seed initial fictional training data."""
    with session_scope() as session:
        for tbl in reversed(Base.metadata.sorted_tables):
            session.execute(tbl.delete())
        seed_if_empty(session)
