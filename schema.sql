-- GarageWise database tables. CREATE IF NOT EXISTS protects existing records.
CREATE TABLE IF NOT EXISTS vehicles (
    id INTEGER PRIMARY KEY,
    year INTEGER NOT NULL CHECK (year BETWEEN 1886 AND 2100),
    make TEXT NOT NULL CHECK (length(trim(make)) > 0),
    model TEXT NOT NULL CHECK (length(trim(model)) > 0),
    mileage INTEGER NOT NULL DEFAULT 0 CHECK (mileage >= 0),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Each maintenance entry belongs to one registered vehicle.
-- Costs are stored as integer cents to avoid floating-point money errors.
CREATE TABLE IF NOT EXISTS maintenance_records (
    id INTEGER PRIMARY KEY,
    vehicle_id INTEGER NOT NULL,
    service_type TEXT NOT NULL CHECK (length(trim(service_type)) > 0),
    service_date TEXT NOT NULL,
    mileage INTEGER NOT NULL CHECK (mileage >= 0),
    cost_cents INTEGER NOT NULL DEFAULT 0 CHECK (cost_cents >= 0),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_maintenance_vehicle_date
    ON maintenance_records(vehicle_id, service_date);
