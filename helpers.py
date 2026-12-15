"""Shared input validation, formatting, and reminder computations."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from flask import abort

SERVICE_TYPES = [
    "Oil change", "Tire rotation", "Brake service", "Coolant flush",
    "Transmission service", "Timing belt", "Spark plugs", "Air filter",
    "Battery", "Inspection", "Other",
]


def clean_text(value, label, *, maximum=120, required=True):
    text = (value or "").strip()
    if required and not text:
        raise ValueError(f"{label} is required.")
    if len(text) > maximum:
        raise ValueError(f"{label} must be {maximum} characters or fewer.")
    return text


def whole_number(value, label, *, minimum=0, maximum=10_000_000, required=True):
    value = (value or "").strip()
    if not value and not required:
        return None
    try:
        number = int(value)
    except (ValueError, TypeError):
        raise ValueError(f"{label} must be a whole number.") from None
    if number < minimum or number > maximum:
        raise ValueError(f"{label} must be between {minimum:,} and {maximum:,}.")
    return number


def dollars_to_cents(value, label):
    value = (value or "0").strip()
    try:
        amount = Decimal(value).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a valid dollar amount.") from None
    if amount < 0 or amount > 1_000_000:
        raise ValueError(f"{label} must be between $0 and $1,000,000.")
    return int(amount * 100)


def iso_date(value, label, *, required=True, allow_future=False):
    value = (value or "").strip()
    if not value and not required:
        return None
    try:
        result = date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{label} must be a valid date.") from None
    if not allow_future and result > date.today():
        raise ValueError(f"{label} cannot be in the future.")
    return result.isoformat()


def require_vehicle(db, vehicle_id):
    row = db.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def require_service(db, service_id):
    row = db.execute("SELECT * FROM maintenance_records WHERE id = ?", (service_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def require_schedule(db, schedule_id):
    row = db.execute("SELECT * FROM service_schedules WHERE id = ?", (schedule_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def calculate_reminder(schedule, vehicle, latest_service=None, today=None):
    """Calculate due date/odometer. Use the newest relevant service as baseline.

    Mileage and date are independent triggers; whichever comes due first wins.
    The user must provide a baseline or log service before due can be calculated.
    """
    today = today or date.today()
    baseline_mileage = schedule["baseline_mileage"]
    baseline_date = schedule["baseline_date"]
    if latest_service is not None:
        # A newer logged service advances the applicable baseline. Don't let an
        # older historical entry overwrite a newer manually entered baseline.
        if baseline_mileage is None or latest_service["mileage"] >= baseline_mileage:
            baseline_mileage = latest_service["mileage"]
        if baseline_date is None or latest_service["service_date"] >= baseline_date:
            baseline_date = latest_service["service_date"]

    due_mileage = baseline_mileage + schedule["interval_miles"] if (baseline_mileage is not None and schedule["interval_miles"] is not None) else None
    due_date = (date.fromisoformat(baseline_date) + timedelta(days=schedule["interval_days"])) if (baseline_date and schedule["interval_days"] is not None) else None

    miles_left = due_mileage - vehicle["mileage"] if due_mileage is not None else None
    days_left = (due_date - today).days if due_date is not None else None

    if miles_left is None and days_left is None:
        status, label = "unknown", "Needs baseline"
    elif (miles_left is not None and miles_left <= 0) or (days_left is not None and days_left <= 0):
        status, label = "overdue", "Due now"
    elif (miles_left is not None and miles_left <= 500) or (days_left is not None and days_left <= 14):
        status, label = "soon", "Due soon"
    else:
        status, label = "good", "On track"
    return {
        "id": schedule["id"], "vehicle_id": vehicle["id"],
        "vehicle_name": f'{vehicle["year"]} {vehicle["make"]} {vehicle["model"]}',
        "service_type": schedule["service_type"],
        "due_mileage": due_mileage, "due_date": due_date,
        "miles_left": miles_left, "days_left": days_left,
        "status": status, "status_label": label,
        "interval_miles": schedule["interval_miles"], "interval_days": schedule["interval_days"],
    }


def get_reminders(db, vehicle_id=None):
    if vehicle_id is None:
        schedules = db.execute("SELECT * FROM service_schedules ORDER BY id DESC").fetchall()
    else:
        schedules = db.execute("SELECT * FROM service_schedules WHERE vehicle_id = ? ORDER BY id DESC", (vehicle_id,)).fetchall()
    result = []
    for schedule in schedules:
        vehicle = require_vehicle(db, schedule["vehicle_id"])
        latest = db.execute(
            """SELECT mileage, service_date FROM maintenance_records
               WHERE vehicle_id = ? AND LOWER(TRIM(service_type)) = LOWER(TRIM(?))
               ORDER BY service_date DESC, mileage DESC, id DESC LIMIT 1""",
            (schedule["vehicle_id"], schedule["service_type"]),
        ).fetchone()
        result.append(calculate_reminder(schedule, vehicle, latest))
    order = {"overdue": 0, "soon": 1, "unknown": 2, "good": 3}
    result.sort(key=lambda r: (order[r["status"]], r["service_type"].lower()))
    return result
