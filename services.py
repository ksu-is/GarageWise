"""Maintenance records: create, edit, delete and view per vehicle."""
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database import get_db
from helpers import clean_text, dollars_to_cents, iso_date, require_service, require_vehicle, whole_number

bp = Blueprint("services", __name__, url_prefix="/services")


def parse_service(form):
    parts = dollars_to_cents(form.get("parts_cost", "0"), "Parts cost")
    labor = dollars_to_cents(form.get("labor_cost", "0"), "Labor cost")
    return {
        "service_type": clean_text(form.get("service_type"), "Service type", maximum=100),
        "service_date": iso_date(form.get("service_date"), "Service date"),
        "mileage": whole_number(form.get("mileage"), "Service mileage", maximum=5_000_000),
        "parts_cost_cents": parts, "labor_cost_cents": labor,
        "cost_cents": parts + labor,
        "notes": clean_text(form.get("notes"), "Notes", maximum=1000, required=False),
    }


@bp.route("/new/<int:vehicle_id>", methods=["GET", "POST"])
def new_service(vehicle_id):
    db = get_db()
    vehicle = require_vehicle(db, vehicle_id)
    if request.method == "POST":
        try:
            values = parse_service(request.form)
        except ValueError as error:
            flash(str(error), "error")
            return render_template("service_form.html", editing=False, vehicle=vehicle,
                                   service=request.form, today=date.today().isoformat()), 400
        db.execute("""INSERT INTO maintenance_records
            (vehicle_id, service_type, service_date, mileage, parts_cost_cents, labor_cost_cents, cost_cents, notes)
            VALUES (?, :service_type, :service_date, :mileage, :parts_cost_cents, :labor_cost_cents, :cost_cents, :notes)""".replace("?", ":vehicle_id"),
                   {**values, "vehicle_id": vehicle_id})
        if values["mileage"] > vehicle["mileage"]:
            db.execute("UPDATE vehicles SET mileage = ? WHERE id = ?", (values["mileage"], vehicle_id))
        db.commit()
        flash("Maintenance record saved.", "success")
        return redirect(url_for("vehicles.vehicle_detail", vehicle_id=vehicle_id))
    initial = {"service_date": date.today().isoformat(), "mileage": vehicle["mileage"], "parts_cost": "0.00", "labor_cost": "0.00"}
    return render_template("service_form.html", editing=False, vehicle=vehicle, service=initial,
                           today=date.today().isoformat())


@bp.route("/<int:service_id>/edit", methods=["GET", "POST"])
def edit_service(service_id):
    db = get_db()
    existing = require_service(db, service_id)
    vehicle = require_vehicle(db, existing["vehicle_id"])
    if request.method == "POST":
        try:
            values = parse_service(request.form)
        except ValueError as error:
            flash(str(error), "error")
            return render_template("service_form.html", editing=True, vehicle=vehicle,
                                   service=request.form, service_id=service_id,
                                   today=date.today().isoformat()), 400
        db.execute("""UPDATE maintenance_records SET
            service_type=:service_type, service_date=:service_date, mileage=:mileage,
            parts_cost_cents=:parts_cost_cents, labor_cost_cents=:labor_cost_cents,
            cost_cents=:cost_cents, notes=:notes WHERE id=:id""", {**values, "id": service_id})
        if values["mileage"] > vehicle["mileage"]:
            db.execute("UPDATE vehicles SET mileage = ? WHERE id = ?", (values["mileage"], vehicle["id"]))
        db.commit()
        flash("Maintenance record updated.", "success")
        return redirect(url_for("vehicles.vehicle_detail", vehicle_id=vehicle["id"]))
    values = dict(existing)
    values["parts_cost"] = f'{existing["parts_cost_cents"] / 100:.2f}'
    values["labor_cost"] = f'{existing["labor_cost_cents"] / 100:.2f}'
    return render_template("service_form.html", editing=True, vehicle=vehicle,
                           service=values, service_id=service_id, today=date.today().isoformat())


@bp.post("/<int:service_id>/delete")
def delete_service(service_id):
    db = get_db()
    record = require_service(db, service_id)
    db.execute("DELETE FROM maintenance_records WHERE id = ?", (service_id,))
    db.commit()
    flash("Maintenance record removed.", "success")
    return redirect(url_for("vehicles.vehicle_detail", vehicle_id=record["vehicle_id"]))
