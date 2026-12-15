"""Vehicle creation, editing, listing, detail and deletion routes."""
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database import get_db
from helpers import clean_text, get_reminders, require_vehicle, whole_number

bp = Blueprint("vehicles", __name__, url_prefix="/vehicles")


def parse_vehicle(data):
    return {
        "year": whole_number(data.get("year"), "Year", minimum=1886, maximum=date.today().year + 1),
        "make": clean_text(data.get("make"), "Make", maximum=70),
        "model": clean_text(data.get("model"), "Model", maximum=70),
        "mileage": whole_number(data.get("mileage"), "Mileage", maximum=5_000_000),
    }


@bp.get("/")
def list_vehicles():
    db = get_db()
    vehicles = db.execute("""SELECT v.*, COUNT(m.id) AS service_count,
        COALESCE(SUM(m.cost_cents), 0) AS total_cost FROM vehicles v
        LEFT JOIN maintenance_records m ON m.vehicle_id = v.id
        GROUP BY v.id ORDER BY v.year DESC, v.id DESC""").fetchall()
    return render_template("vehicle_list.html", vehicles=vehicles)


@bp.route("/new", methods=["GET", "POST"])
def new_vehicle():
    if request.method == "POST":
        try:
            vehicle = parse_vehicle(request.form)
        except ValueError as error:
            flash(str(error), "error")
            return render_template("vehicle_form.html", vehicle=request.form, editing=False), 400
        db = get_db()
        result = db.execute("INSERT INTO vehicles (year, make, model, mileage) VALUES (:year, :make, :model, :mileage)", vehicle)
        db.commit()
        flash("Vehicle added to your garage.", "success")
        return redirect(url_for("vehicles.vehicle_detail", vehicle_id=result.lastrowid))
    return render_template("vehicle_form.html", vehicle={}, editing=False)


@bp.get("/<int:vehicle_id>")
def vehicle_detail(vehicle_id):
    db = get_db()
    vehicle = require_vehicle(db, vehicle_id)
    services = db.execute("SELECT * FROM maintenance_records WHERE vehicle_id = ? ORDER BY service_date DESC, mileage DESC, id DESC LIMIT 15", (vehicle_id,)).fetchall()
    totals = db.execute("SELECT COUNT(*) AS count, COALESCE(SUM(cost_cents), 0) AS cost FROM maintenance_records WHERE vehicle_id = ?", (vehicle_id,)).fetchone()
    return render_template("vehicle_detail.html", vehicle=vehicle, services=services,
                           totals=totals, reminders=get_reminders(db, vehicle_id))


@bp.route("/<int:vehicle_id>/edit", methods=["GET", "POST"])
def edit_vehicle(vehicle_id):
    db = get_db()
    old = require_vehicle(db, vehicle_id)
    if request.method == "POST":
        try:
            vehicle = parse_vehicle(request.form)
            highest_service = db.execute("SELECT MAX(mileage) FROM maintenance_records WHERE vehicle_id = ?", (vehicle_id,)).fetchone()[0]
            if highest_service is not None and vehicle["mileage"] < highest_service:
                raise ValueError(f"Current odometer cannot be below logged service mileage ({highest_service:,}).")
        except ValueError as error:
            flash(str(error), "error")
            return render_template("vehicle_form.html", vehicle=request.form, editing=True, vehicle_id=vehicle_id), 400
        db.execute("UPDATE vehicles SET year=:year, make=:make, model=:model, mileage=:mileage WHERE id=:id", {**vehicle, "id": vehicle_id})
        db.commit()
        flash("Vehicle information updated.", "success")
        return redirect(url_for("vehicles.vehicle_detail", vehicle_id=vehicle_id))
    return render_template("vehicle_form.html", vehicle=old, editing=True, vehicle_id=vehicle_id)


@bp.post("/<int:vehicle_id>/delete")
def delete_vehicle(vehicle_id):
    db = get_db()
    require_vehicle(db, vehicle_id)
    db.execute("DELETE FROM vehicles WHERE id = ?", (vehicle_id,))
    db.commit()
    flash("Vehicle and its maintenance records were deleted.", "success")
    return redirect(url_for("vehicles.list_vehicles"))
