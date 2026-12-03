"""GarageWise"""

from pathlib import Path

from flask import Flask, jsonify, render_template

import database

app = Flask(__name__)

Path(app.instance_path).mkdir(parents=True, exist_ok=True)
app.config["DATABASE"] = str(Path(app.instance_path) / "garagewise.sqlite")
database.init_app(app)


@app.get("/")
def dashboard():
    """starter dashboard"""
    """Display real totals from the SQLite database."""
    db = database.get_db()
    vehicle_count = db.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
    maintenance_count = db.execute("SELECT COUNT(*) FROM maintenance_records").fetchone()[0]
    total_cents = db.execute(
        "SELECT COALESCE(SUM(cost_cents), 0) FROM maintenance_records"
    ).fetchone()[0]

    return render_template(
        "index.html",
        vehicle_count=vehicle_count,
        maintenance_count=maintenance_count,
        total_expenses=total_cents / 100,
    )


@app.get("/about")
def about():
    return render_template("about.html")


@app.get("/health")
def health():
    """status check"""
    return jsonify(status="ok", application="GarageWise")


if __name__ == "__main__":
    app.run(debug=True)
