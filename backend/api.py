"""Optional FastAPI REST backend exposing Evacuation Drill Manager services.

Run with:
    uvicorn backend.api:app --host 127.0.0.1 --port 8000 --reload
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend import repository as repo
from backend.database import get_db_info
from backend.simulator import compute_simulation

app = FastAPI(
    title="Evacuation Drill Manager API",
    version="2.0.0",
    description="Python + PostgreSQL backend for Evacuation Drill Manager (training use only).",
)


class BuildingIn(BaseModel):
    name: str
    description: str = ""


class PersonIn(BaseModel):
    name: str
    role: str = "Occupant"
    building_id: str | None = None
    floor_id: str | None = None
    room_id: str | None = None
    needs_help: bool = False


class DrillStartIn(BaseModel):
    name: str
    drill_type: str = "Evacuation"
    building_id: str | None = None
    notes: str = ""


class RollCallIn(BaseModel):
    person_id: str
    status: str


class InstructionIn(BaseModel):
    content: str
    building_id: str | None = None


class SimulationIn(BaseModel):
    building_id: str
    scenario: str = "normal"
    people_count: int = 20
    blocked_exit_id: str | None = None
    save_run: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "database": get_db_info()}


@app.get("/dashboard")
def dashboard():
    return repo.get_dashboard_snapshot()


@app.get("/buildings")
def list_buildings():
    return repo.list_buildings()


@app.post("/buildings")
def create_building(payload: BuildingIn):
    try:
        return repo.create_building(payload.name, payload.description)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/buildings/{building_id}")
def delete_building(building_id: str):
    repo.delete_building(building_id)
    return {"deleted": building_id}


@app.get("/people")
def list_people():
    return repo.list_people()


@app.post("/people")
def create_person(payload: PersonIn):
    try:
        return repo.create_person(
            name=payload.name,
            role=payload.role,
            building_id=payload.building_id,
            floor_id=payload.floor_id,
            room_id=payload.room_id,
            needs_help=payload.needs_help,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/people/{person_id}")
def delete_person(person_id: str):
    repo.delete_person(person_id)
    return {"deleted": person_id}


@app.get("/drills")
def list_drills():
    return repo.list_drills()


@app.post("/drills/start")
def start_drill(payload: DrillStartIn):
    try:
        return repo.start_drill(payload.name, payload.drill_type, payload.building_id, payload.notes)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/drills/end")
def end_drill():
    result = repo.end_drill()
    if not result:
        raise HTTPException(status_code=404, detail="No active drill.")
    return result


@app.get("/drills/{drill_id}/rollcall")
def get_rollcall(drill_id: str):
    return {"map": repo.get_rollcall_map(drill_id), "counts": repo.get_rollcall_counts(drill_id)}


@app.post("/drills/{drill_id}/rollcall")
def update_rollcall(drill_id: str, payload: RollCallIn):
    try:
        repo.set_rollcall_status(drill_id, payload.person_id, payload.status)
        return {"ok": True}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/instructions")
def get_instruction(building_id: str | None = None):
    return {"building_id": building_id, "content": repo.get_instruction(building_id)}


@app.post("/instructions")
def save_instruction(payload: InstructionIn):
    repo.save_instruction(payload.content, payload.building_id)
    return {"ok": True}


@app.get("/events")
def list_events(limit: int = 100):
    return repo.list_events(limit=limit)


@app.post("/simulate")
def simulate(payload: SimulationIn):
    building = repo.get_building(payload.building_id)
    if not building:
        raise HTTPException(status_code=404, detail="Building not found.")
    result = compute_simulation(
        building=building,
        people_records=repo.list_people(),
        scenario=payload.scenario,
        people_count=payload.people_count,
        blocked_exit_id=payload.blocked_exit_id,
    )
    if payload.save_run:
        m = result["metrics"]
        repo.save_simulation_run(
            building_id=building["id"],
            building_name=building["name"],
            scenario=payload.scenario,
            blocked_exit_name=result["blockedExitName"],
            people_count=m["peopleCount"],
            total_time_sec=m["totalTimeSec"],
            evacuated_count=m["evacuatedCount"],
            stuck_count=m["stuckCount"],
            busiest_exit=m["busiestExit"],
        )
    return result


@app.get("/data/export")
def export_data():
    return repo.export_all_data()
