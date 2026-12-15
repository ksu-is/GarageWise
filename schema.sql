-- GarageWise schema. These statements do not delete existing records.
CREATE TABLE IF NOT EXISTS vehicles (
  id INTEGER PRIMARY KEY,
  year INTEGER NOT NULL CHECK(year BETWEEN 1886 AND 2100),
  make TEXT NOT NULL CHECK(length(trim(make)) > 0),
  model TEXT NOT NULL CHECK(length(trim(model)) > 0),
  mileage INTEGER NOT NULL DEFAULT 0 CHECK(mileage >= 0),
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS maintenance_records (
  id INTEGER PRIMARY KEY,
  vehicle_id INTEGER NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
  service_type TEXT NOT NULL CHECK(length(trim(service_type)) > 0),
  service_date TEXT NOT NULL,
  mileage INTEGER NOT NULL CHECK(mileage >= 0),
  cost_cents INTEGER NOT NULL DEFAULT 0 CHECK(cost_cents >= 0),
  notes TEXT NOT NULL DEFAULT '',
  parts_cost_cents INTEGER NOT NULL DEFAULT 0 CHECK(parts_cost_cents >= 0),
  labor_cost_cents INTEGER NOT NULL DEFAULT 0 CHECK(labor_cost_cents >= 0),
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS service_schedules (
  id INTEGER PRIMARY KEY,
  vehicle_id INTEGER NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
  service_type TEXT NOT NULL CHECK(length(trim(service_type)) > 0),
  interval_miles INTEGER CHECK(interval_miles IS NULL OR interval_miles > 0),
  interval_days INTEGER CHECK(interval_days IS NULL OR interval_days > 0),
  baseline_mileage INTEGER CHECK(baseline_mileage IS NULL OR baseline_mileage >= 0),
  baseline_date TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  CHECK(interval_miles IS NOT NULL OR interval_days IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS idx_maintenance_vehicle_date ON maintenance_records(vehicle_id, service_date);
CREATE INDEX IF NOT EXISTS idx_maintenance_vehicle_mileage ON maintenance_records(vehicle_id, mileage);
CREATE INDEX IF NOT EXISTS idx_schedule_vehicle ON service_schedules(vehicle_id);
