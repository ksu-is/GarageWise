"""GarageWise: local Flask vehicle maintenance application.

Run with `python app.py` or `flask --app app run`. Database is initialized
without erasing old data, including the original Sprint 2 SQLite database.
"""
import hmac
import os
import secrets
from pathlib import Path

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for

import database
from helpers import SERVICE_TYPES, get_reminders


def create_app(test_config=None):
    app = Flask(__name__)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    secret_file = Path(app.instance_path) / ".secret_key"
    if not secret_file.exists():
        secret_file.write_text(secrets.token_hex(32), encoding="utf-8")
    app.config.update(
        SECRET_KEY=os.environ.get("GARAGEWISE_SECRET_KEY") or secret_file.read_text(encoding="utf-8"),
        DATABASE=os.environ.get("GARAGEWISE_DATABASE") or str(Path(app.instance_path) / "garagewise.sqlite"),
        MAX_CONTENT_LENGTH=1_000_000,
    )
    if test_config:
        app.config.update(test_config)
    database.init_app(app)
    with app.app_context():
        database.init_db()

    @app.context_processor
    def common_template_data():
        def csrf_token():
            if "csrf_token" not in session:
                session["csrf_token"] = secrets.token_hex(24)
            return session["csrf_token"]
        return {"csrf_token": csrf_token, "service_types": SERVICE_TYPES}

    @app.template_filter("money")
    def money(cents):
        return f"${(cents or 0) / 100:,.2f}"

    @app.before_request
    def verify_post_token():
        if request.method == "POST":
            sent = request.form.get("csrf_token", "")
            expected = session.get("csrf_token", "")
            if not expected or not hmac.compare_digest(sent, expected):
                abort(400, "Form expired or invalid. Reload the page and try again.")

    @app.after_request
    def prevent_cache_sensitive_pages(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    from vehicles import bp as vehicles_bp
    from services import bp as services_bp
    from reminders import bp as reminders_bp
    from reports import bp as reports_bp
    app.register_blueprint(vehicles_bp)
    app.register_blueprint(services_bp)
    app.register_blueprint(reminders_bp)
    app.register_blueprint(reports_bp)

    @app.get("/")
    def dashboard():
        db = database.get_db()
        totals = db.execute("""SELECT
            (SELECT COUNT(*) FROM vehicles) AS vehicle_count,
            (SELECT COUNT(*) FROM maintenance_records) AS service_count,
            (SELECT COALESCE(SUM(cost_cents), 0) FROM maintenance_records) AS total_cost
            """).fetchone()
        vehicles = db.execute("""SELECT v.*,
            (SELECT COUNT(*) FROM maintenance_records m WHERE m.vehicle_id = v.id) AS service_count
            FROM vehicles v ORDER BY v.year DESC, v.id DESC LIMIT 4""").fetchall()
        recent = db.execute("""SELECT m.*, v.year, v.make, v.model FROM maintenance_records m
            JOIN vehicles v ON v.id = m.vehicle_id
            ORDER BY m.service_date DESC, m.id DESC LIMIT 5""").fetchall()
        reminders = get_reminders(db)
        due_count = sum(r["status"] in ("overdue", "soon") for r in reminders)
        return render_template("index.html", totals=totals, vehicles=vehicles,
                               recent=recent, reminders=reminders[:5], due_count=due_count)

    @app.get("/about")
    def about():
        return render_template("about.html")

    @app.get("/health")
    def health():
        return jsonify(status="ok", application="GarageWise")

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error.html", title="Page not found",
                               message="That record or page does not exist."), 404

    @app.errorhandler(400)
    def bad_request(error):
        return render_template("error.html", title="Invalid request",
                               message=str(getattr(error, "description", "Please try again."))), 400
    return app


app = create_app()

if __name__ == "__main__":
    # Local development only. Don't deploy the debug server on the internet.
    app.run(debug=True, host="127.0.0.1")
