"""Configurable service schedules and due mileage/date calculations."""
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database import get_db
from helpers import clean_text, get_reminders, iso_date, require_schedule, require_vehicle, whole_number

bp = Blueprint("reminders", __name__, url_prefix="/reminders")


def parse_schedule(form):
    interval_miles = whole_number(form.get("interval_miles"), "Mileage interval", minimum=1, maximum=1_000_000, required=False)
    interval_days = whole_number(form.get("interval_days"), "Days interval", minimum=1, maximum=36_500, required=False)
    if interval_miles is None and interval_days is None:
        raise ValueError("Set a mileage interval, a time interval, or both.")
    baseline_mileage = whole_number(form.get("baseline_mileage"), "Last service mileage", maximum=5_000_000, required=False)
    baseline_date = iso_date(form.get("baseline_date"), "Last service date", required=False)
    return {
        "service_type": clean_text(form.get("service_type"), "Service type", maximum=100),
        "interval_miles": interval_miles, "interval_days": interval_days,
        "baseline_mileage": baseline_mileage, "baseline_date": baseline_date,
    }


@bp.get("/")
def list_reminders():
    db = get_db()
    return render_template("reminders.html", reminders=get_reminders(db),
                           vehicles=db.execute("SELECT * FROM vehicles ORDER BY year DESC, id DESC").fetchall())


@bp.route("/new/<int:vehicle_id>", methods=["GET", "POST"])
def new_schedule(vehicle_id):
    db = get_db()
    vehicle = require_vehicle(db, vehicle_id)
    if request.method == "POST":
        try:
            values = parse_schedule(request.form)
        except ValueError as error:
            flash(str(error), "error")
            return render_template("reminder_form.html", vehicle=vehicle, schedule=request.form,
                                   editing=False, today=date.today().isoformat()), 400
        db.execute("""INSERT INTO service_schedules
            (vehicle_id, service_type, interval_miles, interval_days, baseline_mileage, baseline_date)
            VALUES (:vehicle_id, :service_type, :interval_miles, :interval_days, :baseline_mileage, :baseline_date)""",
                   {**values, "vehicle_id": vehicle_id})
        db.commit()
        flash("Service reminder created.", "success")
        return redirect(url_for("reminders.list_reminders"))
    return render_template("reminder_form.html", vehicle=vehicle, schedule={},
                           editing=False, today=date.today().isoformat())


@bp.route("/<int:schedule_id>/edit", methods=["GET", "POST"])
def edit_schedule(schedule_id):
    db = get_db()
    existing = require_schedule(db, schedule_id)
    vehicle = require_vehicle(db, existing["vehicle_id"])
    if request.method == "POST":
        try:
            values = parse_schedule(request.form)
        except ValueError as error:
            flash(str(error), "error")
            return render_template("reminder_form.html", vehicle=vehicle, schedule=request.form,
                                   editing=True, schedule_id=schedule_id,
                                   today=date.today().isoformat()), 400
        db.execute("""UPDATE service_schedules SET service_type=:service_type,
            interval_miles=:interval_miles, interval_days=:interval_days,
            baseline_mileage=:baseline_mileage, baseline_date=:baseline_date
            WHERE id=:id""", {**values, "id": schedule_id})
        db.commit()
        flash("Service reminder updated.", "success")
        return redirect(url_for("reminders.list_reminders"))
    return render_template("reminder_form.html", vehicle=vehicle, schedule=existing,
                           editing=True, schedule_id=schedule_id, today=date.today().isoformat())


@bp.post("/<int:schedule_id>/delete")
def delete_schedule(schedule_id):
    db = get_db()
    require_schedule(db, schedule_id)
    db.execute("DELETE FROM service_schedules WHERE id = ?", (schedule_id,))
    db.commit()
    flash("Service reminder removed.", "success")
    return redirect(url_for("reminders.list_reminders"))
