"""A field-name store. No prompt storage or public mutation endpoints."""
import argparse
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

NAME = re.compile(r"[A-Za-z_][a-zA-Z0-9_.-]{0,63}")
LIMIT = 50


@contextmanager
def database():
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg
        db = psycopg.connect(url, connect_timeout=5)
    else:
        path = Path(os.getenv("POLICY_DB", "policy.sqlite3"))
        db = sqlite3.connect(path, timeout=5)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS fields (name VARCHAR(64) PRIMARY KEY)")
        yield db, "%s" if url else "?"
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def fields():
    with database() as (db, _):
        rows = [row[0] for row in db.execute("SELECT name FROM fields ORDER BY name")]
    if len(rows) > LIMIT or any(not NAME.fullmatch(s) for s in rows):
        raise ValueError("Invalid field policy.")
    return rows


def change(action, field):
    if not NAME.fullmatch(field):
        raise ValueError("Supply a field name only. Letters, digits, underscores, dots and dashes are allowed.")
    if action not in ("add", "remove"):
        raise ValueError("Unknown action.")
    with database() as (db, placeholder):
        if os.getenv("DATABASE_URL"):
            db.execute("LOCK TABLE fields IN EXCLUSIVE MODE")
        else:
            db.execute("BEGIN IMMEDIATE")
        if action == "add":
            db.execute(f"INSERT INTO fields(name) VALUES ({placeholder}) ON CONFLICT(name) DO NOTHING", (field.lower(),))
            if db.execute("SELECT count(*) FROM fields").fetchone()[0] > LIMIT:
                raise ValueError("At most 50 managed fields are allowed.")
        else:
            db.execute(f"DELETE FROM fields WHERE name={placeholder}", (field.lower(),))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Manage field names for the self-hosted scanner.")
    parser.add_argument("action", choices=["list","add","remove"])
    parser.add_argument("field", nargs="?")
    args = parser.parse_args()
    if args.action != "list":
        if not args.field:
            parser.error("A field name is required.")
        try:
            change(args.action, args.field)
        except ValueError as exc:
            parser.error(str(exc))
    print(json.dumps(fields()))
