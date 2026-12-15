"""Expense analytics and CSV export of service records."""
import csv
from datetime import date
from io import StringIO

from flask import Blueprint, Response, render_template

from database import get_db

bp = Blueprint("reports", __name__)


@bp.get("/expenses")
def expenses():
    db = get_db()
    totals = db.execute("""SELECT COALESCE(SUM(cost_cents),0) total,
      COALESCE(SUM(parts_cost_cents),0) parts,
      COALESCE(SUM(labor_cost_cents),0) labor,
      COUNT(*) records FROM maintenance_records""").fetchone()
    vehicles = db.execute("""SELECT v.*, COUNT(m.id) AS records,
      COALESCE(SUM(m.cost_cents), 0) total,
      COALESCE(SUM(m.parts_cost_cents),0) parts,
      COALESCE(SUM(m.labor_cost_cents),0) labor
      FROM vehicles v LEFT JOIN maintenance_records m ON m.vehicle_id=v.id
      GROUP BY v.id ORDER BY total DESC""").fetchall()
    categories = db.execute("""SELECT service_type, COUNT(*) AS records,
      SUM(cost_cents) AS total FROM maintenance_records
      GROUP BY LOWER(service_type) ORDER BY total DESC LIMIT 8""").fetchall()
    months = db.execute("""SELECT substr(service_date,1,7) AS month,
      SUM(cost_cents) AS total FROM maintenance_records
      WHERE service_date >= date('now','start of month','-5 months')
      GROUP BY substr(service_date,1,7) ORDER BY month""").fetchall()
    by_month = {row["month"]: row["total"] for row in months}
    year, month = date.today().year, date.today().month
    chart = []
    for delta in range(5, -1, -1):
        absolute = year * 12 + (month - 1) - delta
        y, m = divmod(absolute, 12)
        month_key = f"{y:04d}-{m + 1:02d}"
        chart.append({"label": date(y, m + 1, 1).strftime("%b"), "total": by_month.get(month_key, 0)})
    top = max([item["total"] for item in chart] + [1])
    for item in chart:
        item["height"] = max(3, round(item["total"] / top * 100)) if item["total"] else 3
    return render_template("expenses.html", totals=totals, vehicles=vehicles,
                           categories=categories, chart=chart)


@bp.get("/export/maintenance.csv")
def export_services():
    db = get_db()
    records = db.execute("""SELECT v.year, v.make, v.model, m.service_date, m.mileage,
        m.service_type, m.parts_cost_cents, m.labor_cost_cents, m.cost_cents, m.notes
      FROM maintenance_records m JOIN vehicles v ON m.vehicle_id=v.id
      ORDER BY m.service_date DESC, m.id DESC""").fetchall()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Year", "Make", "Model", "Service date", "Mileage", "Service",
                     "Parts cost (USD)", "Labor cost (USD)", "Total cost (USD)", "Notes"])
    for r in records:
        writer.writerow([r["year"], r["make"], r["model"], r["service_date"], r["mileage"],
                         r["service_type"], f'{r["parts_cost_cents"]/100:.2f}',
                         f'{r["labor_cost_cents"]/100:.2f}', f'{r["cost_cents"]/100:.2f}', r["notes"]])
    return Response(output.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=garagewise_maintenance.csv"})
