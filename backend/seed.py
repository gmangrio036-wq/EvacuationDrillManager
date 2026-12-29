"""Seed fictional training data if the database has no buildings yet."""
from __future__ import annotations

import uuid
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import (
    AppSetting,
    AssemblyPoint,
    Building,
    EventLog,
    ExitPoint,
    Floor,
    Instruction,
    Person,
    Room,
)


def new_id(prefix: str = "id") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


DEFAULT_INSTRUCTIONS = (
    "1. Stay calm and listen to your floor warden.\n"
    "2. Leave immediately by the nearest open exit.\n"
    "3. Do NOT use elevators / lifts.\n"
    "4. Assist anyone who needs help exiting safely.\n"
    "5. Walk calmly to your designated assembly point.\n"
    "6. Report to the warden for roll call and wait for the all-clear."
)


def seed_if_empty(session: Session) -> bool:
    """Insert sample buildings, people, instructions, and settings if empty."""
    count = session.scalar(select(func.count(Building.id))) or 0
    if count > 0:
        return False

    # Tower A (2 floors)
    b1 = Building(
        id=new_id("bld"),
        name="Tower A",
        description="Primary 2-floor training tower with dual ground exits and stair core.",
    )
    f1 = Floor(id=new_id("flr"), building_id=b1.id, number=1, label="Ground Floor")
    f1_rooms = [
        Room(id=new_id("rm"), floor_id=f1.id, name="Lobby"),
        Room(id=new_id("rm"), floor_id=f1.id, name="Office"),
        Room(id=new_id("rm"), floor_id=f1.id, name="Labs"),
    ]
    f1_exits = [
        ExitPoint(id=new_id("ex"), floor_id=f1.id, name="Exit A (stairs)"),
        ExitPoint(id=new_id("ex"), floor_id=f1.id, name="Exit B (door)"),
    ]
    f1_asm = [AssemblyPoint(id=new_id("ap"), floor_id=f1.id, name="AP 1 · North field")]

    f2 = Floor(id=new_id("flr"), building_id=b1.id, number=2, label="Upper Floor")
    f2_rooms = [
        Room(id=new_id("rm"), floor_id=f2.id, name="Office"),
        Room(id=new_id("rm"), floor_id=f2.id, name="Labs"),
        Room(id=new_id("rm"), floor_id=f2.id, name="Stair hall"),
    ]
    f2_exits = [
        ExitPoint(id=new_id("ex"), floor_id=f2.id, name="Exit C (stairs)"),
        ExitPoint(id=new_id("ex"), floor_id=f2.id, name="Exit C2 (east)"),
    ]
    f2_asm = [AssemblyPoint(id=new_id("ap"), floor_id=f2.id, name="AP 1 · North field")]

    # Tower B (1 floor)
    b2 = Building(
        id=new_id("bld"),
        name="Tower B",
        description="Single-floor annex with meeting rooms and direct lot access.",
    )
    b2f1 = Floor(id=new_id("flr"), building_id=b2.id, number=1, label="Ground Floor")
    b2f1_rooms = [
        Room(id=new_id("rm"), floor_id=b2f1.id, name="Office"),
        Room(id=new_id("rm"), floor_id=b2f1.id, name="Meeting room"),
        Room(id=new_id("rm"), floor_id=b2f1.id, name="Storage"),
    ]
    b2f1_exits = [
        ExitPoint(id=new_id("ex"), floor_id=b2f1.id, name="Exit D (door)"),
        ExitPoint(id=new_id("ex"), floor_id=b2f1.id, name="Exit E (side)"),
    ]
    b2f1_asm = [AssemblyPoint(id=new_id("ap"), floor_id=b2f1.id, name="AP 2 · East lot")]

    session.add_all([b1, b2])
    session.flush()
    session.add_all([f1, f2, b2f1])
    session.flush()
    session.add_all(f1_rooms + f1_exits + f1_asm)
    session.add_all(f2_rooms + f2_exits + f2_asm)
    session.add_all(b2f1_rooms + b2f1_exits + b2f1_asm)
    session.flush()

    # Fictional people registry
    people = [
        Person(
            id=new_id("per"), name="Alex P.", role="Occupant",
            building_id=b1.id, floor_id=f1.id, room_id=f1_rooms[0].id, needs_help=False,
        ),
        Person(
            id=new_id("per"), name="Sam R.", role="Occupant",
            building_id=b1.id, floor_id=f1.id, room_id=f1_rooms[1].id, needs_help=False,
        ),
        Person(
            id=new_id("per"), name="Maya K.", role="Occupant",
            building_id=b1.id, floor_id=f1.id, room_id=f1_rooms[2].id, needs_help=False,
        ),
        Person(
            id=new_id("per"), name="Lee W.", role="Warden",
            building_id=b1.id, floor_id=f2.id, room_id=f2_rooms[0].id, needs_help=False,
        ),
        Person(
            id=new_id("per"), name="Priya N.", role="Visitor",
            building_id=b1.id, floor_id=f2.id, room_id=f2_rooms[1].id, needs_help=True,
        ),
        Person(
            id=new_id("per"), name="Jordan M.", role="Occupant",
            building_id=b2.id, floor_id=b2f1.id, room_id=b2f1_rooms[0].id, needs_help=True,
        ),
        Person(
            id=new_id("per"), name="Omar T.", role="Warden",
            building_id=b2.id, floor_id=b2f1.id, room_id=b2f1_rooms[1].id, needs_help=False,
        ),
    ]
    session.add_all(people)

    # General instructions
    existing_instr = session.scalar(
        select(Instruction).where(Instruction.building_id.is_(None))
    )
    if not existing_instr:
        session.add(Instruction(id=new_id("ins"), building_id=None, content=DEFAULT_INSTRUCTIONS))

    # Default role setting
    existing_role = session.get(AppSetting, "active_role")
    if not existing_role:
        session.add(AppSetting(key="active_role", value="admin"))

    session.add(
        EventLog(
            id=new_id("evt"),
            event_type="system",
            message="Database initialized with fictional training data (Tower A & Tower B).",
        )
    )
    session.flush()
    return True
