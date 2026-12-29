"""SQLAlchemy ORM models for Evacuation Drill Manager (PostgreSQL-first)."""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class Building(Base):
    __tablename__ = "buildings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    floors: Mapped[list["Floor"]] = relationship(
        back_populates="building",
        cascade="all, delete-orphan",
        order_by="Floor.number",
    )
    people: Mapped[list["Person"]] = relationship(back_populates="building")
    drills: Mapped[list["Drill"]] = relationship(back_populates="building")


class Floor(Base):
    __tablename__ = "floors"
    __table_args__ = (UniqueConstraint("building_id", "number", name="uq_floor_num"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    building_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    building: Mapped["Building"] = relationship(back_populates="floors")
    rooms: Mapped[list["Room"]] = relationship(
        back_populates="floor", cascade="all, delete-orphan", order_by="Room.name"
    )
    exits: Mapped[list["ExitPoint"]] = relationship(
        back_populates="floor", cascade="all, delete-orphan", order_by="ExitPoint.name"
    )
    assembly_points: Mapped[list["AssemblyPoint"]] = relationship(
        back_populates="floor", cascade="all, delete-orphan", order_by="AssemblyPoint.name"
    )


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    floor_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    floor: Mapped["Floor"] = relationship(back_populates="rooms")


class ExitPoint(Base):
    __tablename__ = "exit_points"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    floor_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    floor: Mapped["Floor"] = relationship(back_populates="exits")


class AssemblyPoint(Base):
    __tablename__ = "assembly_points"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    floor_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    floor: Mapped["Floor"] = relationship(back_populates="assembly_points")


class Person(Base):
    __tablename__ = "people"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="Occupant")
    building_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("buildings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    floor_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("floors.id", ondelete="SET NULL"), nullable=True, index=True
    )
    room_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True
    )
    needs_help: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    building: Mapped["Building | None"] = relationship(back_populates="people")


class Drill(Base):
    __tablename__ = "drills"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    drill_type: Mapped[str] = mapped_column(String(40), nullable=False, default="Evacuation")
    building_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("buildings.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    building: Mapped["Building | None"] = relationship(back_populates="drills")
    rollcall_entries: Mapped[list["RollCallEntry"]] = relationship(
        back_populates="drill", cascade="all, delete-orphan"
    )


class RollCallEntry(Base):
    __tablename__ = "rollcall_entries"
    __table_args__ = (UniqueConstraint("drill_id", "person_id", name="uq_rollcall_drill_person"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    drill_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("drills.id", ondelete="CASCADE"), nullable=False, index=True
    )
    person_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("people.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    drill: Mapped["Drill"] = relationship(back_populates="rollcall_entries")


class Instruction(Base):
    __tablename__ = "instructions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    # NULL building_id represents "General (all buildings)"
    building_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=True, unique=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class EventLog(Base):
    __tablename__ = "event_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    building_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("buildings.id", ondelete="SET NULL"), nullable=True
    )
    building_name: Mapped[str] = mapped_column(String(200), nullable=False)
    scenario: Mapped[str] = mapped_column(String(60), nullable=False)
    blocked_exit_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    people_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_time_sec: Mapped[float] = mapped_column(Float, nullable=False)
    evacuated_count: Mapped[int] = mapped_column(Integer, nullable=False)
    stuck_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    busiest_exit: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
