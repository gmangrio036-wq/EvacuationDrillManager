-- ============================================================
-- Evacuation Drill Manager — PostgreSQL Schema (DDL)
-- For training and drill use only — fictional data.
-- ============================================================

CREATE TABLE IF NOT EXISTS app_settings (
    key         VARCHAR(100) PRIMARY KEY,
    value       TEXT NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS buildings (
    id          VARCHAR(64) PRIMARY KEY,
    name        VARCHAR(200) NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS floors (
    id          VARCHAR(64) PRIMARY KEY,
    building_id VARCHAR(64) NOT NULL REFERENCES buildings(id) ON DELETE CASCADE,
    number      INTEGER NOT NULL,
    label       VARCHAR(120) NOT NULL DEFAULT '',
    UNIQUE (building_id, number)
);
CREATE INDEX IF NOT EXISTS idx_floors_building ON floors(building_id);

CREATE TABLE IF NOT EXISTS rooms (
    id          VARCHAR(64) PRIMARY KEY,
    floor_id    VARCHAR(64) NOT NULL REFERENCES floors(id) ON DELETE CASCADE,
    name        VARCHAR(200) NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rooms_floor ON rooms(floor_id);

CREATE TABLE IF NOT EXISTS exit_points (
    id          VARCHAR(64) PRIMARY KEY,
    floor_id    VARCHAR(64) NOT NULL REFERENCES floors(id) ON DELETE CASCADE,
    name        VARCHAR(200) NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_exits_floor ON exit_points(floor_id);

CREATE TABLE IF NOT EXISTS assembly_points (
    id          VARCHAR(64) PRIMARY KEY,
    floor_id    VARCHAR(64) NOT NULL REFERENCES floors(id) ON DELETE CASCADE,
    name        VARCHAR(200) NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assembly_floor ON assembly_points(floor_id);

CREATE TABLE IF NOT EXISTS people (
    id          VARCHAR(64) PRIMARY KEY,
    name        VARCHAR(200) NOT NULL,
    role        VARCHAR(40) NOT NULL DEFAULT 'Occupant',
    building_id VARCHAR(64) REFERENCES buildings(id) ON DELETE SET NULL,
    floor_id    VARCHAR(64) REFERENCES floors(id) ON DELETE SET NULL,
    room_id     VARCHAR(64) REFERENCES rooms(id) ON DELETE SET NULL,
    needs_help  BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_people_building ON people(building_id);
CREATE INDEX IF NOT EXISTS idx_people_floor ON people(floor_id);

CREATE TABLE IF NOT EXISTS drills (
    id          VARCHAR(64) PRIMARY KEY,
    name        VARCHAR(200) NOT NULL,
    drill_type  VARCHAR(40) NOT NULL DEFAULT 'Evacuation',
    building_id VARCHAR(64) REFERENCES buildings(id) ON DELETE SET NULL,
    notes       TEXT NOT NULL DEFAULT '',
    started_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at    TIMESTAMPTZ,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE INDEX IF NOT EXISTS idx_drills_active ON drills(is_active);
CREATE INDEX IF NOT EXISTS idx_drills_started ON drills(started_at DESC);

CREATE TABLE IF NOT EXISTS rollcall_entries (
    id          VARCHAR(64) PRIMARY KEY,
    drill_id    VARCHAR(64) NOT NULL REFERENCES drills(id) ON DELETE CASCADE,
    person_id   VARCHAR(64) NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    status      VARCHAR(32) NOT NULL CHECK (status IN ('safe', 'missing', 'needs-help', 'unknown')),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (drill_id, person_id)
);
CREATE INDEX IF NOT EXISTS idx_rollcall_drill ON rollcall_entries(drill_id);

CREATE TABLE IF NOT EXISTS instructions (
    id          VARCHAR(64) PRIMARY KEY,
    building_id VARCHAR(64) UNIQUE REFERENCES buildings(id) ON DELETE CASCADE,
    content     TEXT NOT NULL DEFAULT '',
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS event_logs (
    id          VARCHAR(64) PRIMARY KEY,
    event_type  VARCHAR(60) NOT NULL,
    message     TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_events_created ON event_logs(created_at DESC);

CREATE TABLE IF NOT EXISTS simulation_runs (
    id                  VARCHAR(64) PRIMARY KEY,
    building_id         VARCHAR(64) REFERENCES buildings(id) ON DELETE SET NULL,
    building_name       VARCHAR(200) NOT NULL,
    scenario            VARCHAR(60) NOT NULL,
    blocked_exit_name   VARCHAR(200) NOT NULL DEFAULT '',
    people_count        INTEGER NOT NULL,
    total_time_sec      DOUBLE PRECISION NOT NULL,
    evacuated_count     INTEGER NOT NULL,
    stuck_count         INTEGER NOT NULL DEFAULT 0,
    busiest_exit        VARCHAR(200) NOT NULL DEFAULT '',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_sim_runs_created ON simulation_runs(created_at DESC);
