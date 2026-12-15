"""End-to-end Flask client tests; run: python -m unittest discover -s tests -v"""
import csv
import io
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from app import create_app


class GarageWiseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database_path = str(Path(self.temp.name) / "test.sqlite")
        self.app = create_app({"TESTING": True, "DATABASE": self.database_path, "SECRET_KEY": "test-secret"})
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["csrf_token"] = "unit-test-token"

    def tearDown(self):
        self.temp.cleanup()

    def post(self, path, data, **kwargs):
        return self.client.post(path, data={**data, "csrf_token": "unit-test-token"}, **kwargs)

    def db_rows(self, query, args=()):
        with self.app.app_context():
            from database import get_db
            return get_db().execute(query, args).fetchall()

    def create_vehicle(self, **overrides):
        fields = {"year": "1987", "make": "Porsche", "model": "944", "mileage": "120000"}
        fields.update(overrides)
        response = self.post("/vehicles/new", fields, follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        return int(response.headers["Location"].rstrip("/").rsplit("/", 1)[-1])

    def create_service(self, vehicle_id, **overrides):
        fields = {"service_type": "Oil change", "service_date": date.today().isoformat(),
                  "mileage": "120500", "parts_cost": "49.50", "labor_cost": "20.00", "notes": "Synthetic oil"}
        fields.update(overrides)
        return self.post(f"/services/new/{vehicle_id}", fields, follow_redirects=False)

    def create_schedule(self, vehicle_id, **overrides):
        fields = {"service_type": "Oil change", "interval_miles": "5000", "interval_days": "180",
                  "baseline_mileage": "120000", "baseline_date": date.today().isoformat()}
        fields.update(overrides)
        return self.post(f"/reminders/new/{vehicle_id}", fields, follow_redirects=False)

    def test_initial_dashboard_and_health(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertIn(b"Your garage", self.client.get("/").data)
        self.assertEqual(self.client.get("/health").json["status"], "ok")

    def test_vehicle_create_edit_and_list(self):
        vehicle_id = self.create_vehicle()
        self.assertIn(b"Porsche", self.client.get("/vehicles/").data)
        self.assertIn(b"944", self.client.get(f"/vehicles/{vehicle_id}").data)
        response = self.post(f"/vehicles/{vehicle_id}/edit", {"year":"2006", "make":"Lexus", "model":"IS350", "mileage":"208000"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.db_rows("SELECT make FROM vehicles WHERE id=?", (vehicle_id,))[0][0], "Lexus")

    def test_vehicle_validation_rejects_bad_input(self):
        response = self.post("/vehicles/new", {"year":"2020", "make":"", "model":"Civic", "mileage":"-2"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self.db_rows("SELECT id FROM vehicles")), 0)

    def test_service_creates_cost_and_updates_odometer(self):
        vehicle_id = self.create_vehicle()
        result = self.create_service(vehicle_id)
        self.assertEqual(result.status_code, 302)
        row = self.db_rows("SELECT parts_cost_cents, labor_cost_cents, cost_cents FROM maintenance_records")[0]
        self.assertEqual(tuple(row), (4950, 2000, 6950))
        self.assertEqual(self.db_rows("SELECT mileage FROM vehicles WHERE id=?", (vehicle_id,))[0][0], 120500)
        self.assertIn(b"69.50", self.client.get("/expenses").data)

    def test_service_validation_blocks_future_service(self):
        vehicle_id = self.create_vehicle()
        response = self.create_service(vehicle_id, service_date="2099-01-01")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self.db_rows("SELECT id FROM maintenance_records")), 0)

    def test_service_can_be_edited_and_deleted(self):
        vehicle_id = self.create_vehicle()
        self.create_service(vehicle_id)
        record_id = self.db_rows("SELECT id FROM maintenance_records")[0][0]
        result = self.post(f"/services/{record_id}/edit", {"service_type":"Brake service",
                "service_date":date.today().isoformat(), "mileage":"120500", "parts_cost":"125.00", "labor_cost":"60.00", "notes":"Pads"})
        self.assertEqual(result.status_code, 302)
        self.assertEqual(self.db_rows("SELECT cost_cents FROM maintenance_records")[0][0], 18500)
        self.assertEqual(self.post(f"/services/{record_id}/delete", {}).status_code, 302)
        self.assertEqual(len(self.db_rows("SELECT id FROM maintenance_records")), 0)

    def test_reminder_resets_when_matching_service_logged(self):
        vehicle_id = self.create_vehicle()
        self.assertEqual(self.create_schedule(vehicle_id).status_code, 302)
        self.create_service(vehicle_id, mileage="120500")
        with self.app.app_context():
            from database import get_db
            from helpers import get_reminders
            reminder = get_reminders(get_db())[0]
        self.assertEqual(reminder["due_mileage"], 125500)
        self.assertEqual(reminder["miles_left"], 5000)
        self.assertEqual(reminder["status"], "good")

    def test_schedule_without_baseline_needs_baseline(self):
        vehicle_id = self.create_vehicle()
        response = self.create_schedule(vehicle_id, baseline_mileage="", baseline_date="")
        self.assertEqual(response.status_code, 302)
        self.assertIn(b"Needs baseline", self.client.get("/reminders/").data)

    def test_schedule_requires_some_interval(self):
        vehicle_id = self.create_vehicle()
        response = self.create_schedule(vehicle_id, interval_miles="", interval_days="")
        self.assertEqual(response.status_code, 400)

    def test_reminder_edit_delete(self):
        vehicle_id = self.create_vehicle()
        self.create_schedule(vehicle_id)
        schedule_id = self.db_rows("SELECT id FROM service_schedules")[0][0]
        response = self.post(f"/reminders/{schedule_id}/edit", {"service_type":"Brake service", "interval_miles":"10000", "interval_days":"", "baseline_mileage":"120000", "baseline_date":""})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.db_rows("SELECT interval_miles FROM service_schedules")[0][0], 10000)
        self.assertEqual(self.post(f"/reminders/{schedule_id}/delete", {}).status_code, 302)
        self.assertEqual(len(self.db_rows("SELECT id FROM service_schedules")), 0)

    def test_expenses_and_csv_export(self):
        vehicle_id = self.create_vehicle()
        self.create_service(vehicle_id)
        report = self.client.get("/expenses")
        self.assertEqual(report.status_code, 200)
        self.assertIn(b"49.50", report.data)
        csv_response = self.client.get("/export/maintenance.csv")
        self.assertIn("attachment", csv_response.headers["Content-Disposition"])
        records = list(csv.reader(io.StringIO(csv_response.data.decode("utf-8"))))
        self.assertEqual(records[1][2], "944")
        self.assertEqual(records[1][8], "69.50")

    def test_vehicle_deletion_cascades_services_and_reminders(self):
        vehicle_id = self.create_vehicle()
        self.create_service(vehicle_id)
        self.create_schedule(vehicle_id)
        self.assertEqual(self.post(f"/vehicles/{vehicle_id}/delete", {}).status_code, 302)
        self.assertEqual(len(self.db_rows("SELECT id FROM maintenance_records")), 0)
        self.assertEqual(len(self.db_rows("SELECT id FROM service_schedules")), 0)

    def test_csrf_rejects_missing_token(self):
        response = self.client.post("/vehicles/new", data={"year":"1987", "make":"Porsche", "model":"944", "mileage":"1000"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self.db_rows("SELECT id FROM vehicles")), 0)

    def test_user_input_is_escaped_in_html(self):
        vehicle_id = self.create_vehicle(make="<script>alert(1)</script>")
        response = self.client.get(f"/vehicles/{vehicle_id}")
        self.assertNotIn(b"<script>alert(1)</script>", response.data)
        self.assertIn(b"&lt;script&gt;", response.data)

    def test_invalid_vehicle_id_returns_404(self):
        self.assertEqual(self.client.get("/vehicles/999999").status_code, 404)


class LegacyDatabaseMigrationTest(unittest.TestCase):
    def test_legacy_database_preserves_rows_and_money(self):
        """An original Sprint 2 DB must upgrade without losing cost history."""
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "old.sqlite")
            conn = sqlite3.connect(path)
            conn.executescript("""
                CREATE TABLE vehicles (id INTEGER PRIMARY KEY, year INTEGER NOT NULL, make TEXT NOT NULL, model TEXT NOT NULL, mileage INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now')));
                CREATE TABLE maintenance_records (id INTEGER PRIMARY KEY, vehicle_id INTEGER NOT NULL, service_type TEXT NOT NULL, service_date TEXT NOT NULL, mileage INTEGER NOT NULL, cost_cents INTEGER NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT (datetime('now')), FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE);
                INSERT INTO vehicles (id,year,make,model,mileage) VALUES (1,1987,'Porsche','944',130000);
                INSERT INTO maintenance_records (id,vehicle_id,service_type,service_date,mileage,cost_cents) VALUES (1,1,'Oil change','2026-12-01',129000,4500);
            """)
            conn.close()
            application = create_app({"TESTING": True, "DATABASE": path, "SECRET_KEY": "test-secret"})
            with application.app_context():
                from database import get_db
                row = get_db().execute("SELECT cost_cents,parts_cost_cents,labor_cost_cents FROM maintenance_records").fetchone()
                self.assertEqual(tuple(row), (4500, 4500, 0))
                self.assertEqual(get_db().execute("SELECT COUNT(*) FROM vehicles").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
