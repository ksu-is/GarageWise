"""Database checks using Python's built-in unittest and sqlite3 modules."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "test.sqlite"
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA.read_text(encoding="utf-8"))

    def tearDown(self):
        self.conn.close()
        self.temp_dir.cleanup()

    def add_vehicle(self):
        cursor = self.conn.execute(
            "INSERT INTO vehicles (year, make, model, mileage) VALUES (?, ?, ?, ?)",
            (1987, "Porsche", "944", 120000),
        )
        self.conn.commit()
        return cursor.lastrowid

    def test_tables_exist(self):
        rows = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        names = {row[0] for row in rows}
        self.assertTrue({"vehicles", "maintenance_records"}.issubset(names))

    def test_vehicle_can_be_saved_and_read_back(self):
        vehicle_id = self.add_vehicle()
        result = self.conn.execute(
            "SELECT year, make, model, mileage FROM vehicles WHERE id = ?",
            (vehicle_id,),
        ).fetchone()
        self.assertEqual(result, (1987, "Porsche", "944", 120000))

    def test_maintenance_must_reference_existing_vehicle(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO maintenance_records "
                "(vehicle_id, service_type, service_date, mileage, cost_cents) "
                "VALUES (?, ?, ?, ?, ?)",
                (999, "Oil change", "2026-12-02", 120000, 4500),
            )

    def test_maintenance_record_cost_and_relationship(self):
        vehicle_id = self.add_vehicle()
        self.conn.execute(
            "INSERT INTO maintenance_records "
            "(vehicle_id, service_type, service_date, mileage, cost_cents) "
            "VALUES (?, ?, ?, ?, ?)",
            (vehicle_id, "Oil change", "2026-12-02", 120000, 4500),
        )
        result = self.conn.execute(
            "SELECT COUNT(*), SUM(cost_cents) FROM maintenance_records "
            "WHERE vehicle_id = ?",
            (vehicle_id,),
        ).fetchone()
        self.assertEqual(result, (1, 4500))

    def test_rejects_negative_mileage(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO vehicles (year, make, model, mileage) VALUES (?, ?, ?, ?)",
                (2006, "Lexus", "IS350", -10),
            )

    def test_reinitializing_schema_keeps_existing_records(self):
        self.add_vehicle()
        self.conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        count = self.conn.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
