"""SQLite connection and initialization helpers for GarageWise.

Every Flask request gets its own connection, which is closed automatically.
The database lives in instance/ so local records won't be committed to Git.
"""

import sqlite3
from pathlib import Path

import click
from flask import current_app, g
from flask.cli import with_appcontext


def get_db():
    """Return the SQLite connection for the current Flask app context."""
    if "db" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"])
        connection.row_factory = sqlite3.Row  # Access columns by name.
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_db(error=None):
    """Close the connection after a request or CLI command is finished."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    """Create missing database tables without deleting existing records."""
    Path(current_app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    with current_app.open_resource("schema.sql") as schema_file:
        get_db().executescript(schema_file.read().decode("utf-8"))
    get_db().commit()


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Initialize the GarageWise database without erasing saved vehicles."""
    init_db()
    click.echo("GarageWise database initialized successfully.")


def init_app(app):
    """Register the connection cleanup and CLI initialization command."""
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
