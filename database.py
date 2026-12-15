"""SQLite connection and safe, additive schema migration for GarageWise."""
import sqlite3
from pathlib import Path

import click
from flask import current_app, g
from flask.cli import with_appcontext


def get_db():
    """One DB connection per request; parameterized SQL protects user input."""
    if "db" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"])
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 3000")
        g.db = connection
    return g.db


def close_db(error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    """Create missing tables and upgrade the original Sprint 2 database in place."""
    Path(current_app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    db = get_db()
    with current_app.open_resource("schema.sql") as schema_file:
        db.executescript(schema_file.read().decode("utf-8"))

    # The Sprint 2 schema had one cost column. Retain old records/costs.
    columns = {row["name"] for row in db.execute("PRAGMA table_info(maintenance_records)")}
    if "parts_cost_cents" not in columns:
        db.execute("ALTER TABLE maintenance_records ADD COLUMN parts_cost_cents INTEGER NOT NULL DEFAULT 0")
        db.execute("UPDATE maintenance_records SET parts_cost_cents = cost_cents")
    if "labor_cost_cents" not in columns:
        db.execute("ALTER TABLE maintenance_records ADD COLUMN labor_cost_cents INTEGER NOT NULL DEFAULT 0")
    db.commit()


@click.command("init-db")
@with_appcontext
def init_db_command():
    init_db()
    click.echo("GarageWise database initialized successfully. Existing records were preserved.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
