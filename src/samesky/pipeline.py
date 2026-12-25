"""Load a file, clean it, reconcile it and check it."""

import csv
import sqlite3
import tomllib
from contextlib import closing
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

from openpyxl import load_workbook

from .standardise import read_time

FIELDS = {
    "sched_dep": "sched_dep_time",
    "act_dep": "act_dep_time",
    "sched_arr": "sched_arr_time",
    "act_arr": "act_arr_time",
}
COLUMNS = ["src", "flight", *FIELDS.values()]
AIRLINE_SITES = ["aa", "ua", "CO"]


class BadInput(Exception):
    """The file cannot be used. The message is meant for the person who sent it."""


def read_rows(path: Path) -> list[dict]:
    if path.suffix.lower() == ".xlsx":
        with closing(load_workbook(path, read_only=True, data_only=True)) as book:
            lines = [["" if c is None else str(c) for c in row]
                     for row in book.worksheets[0].iter_rows(values_only=True)]
    else:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            lines = list(csv.reader(handle))
    if not lines:
        raise BadInput(f"{path.name} is empty")
    header, *body = lines
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise BadInput(f"{path.name} has no column named: {', '.join(missing)}")
    return [dict(zip(header, line)) for line in body if any(line)]


def read_decisions(path: Path) -> list[tuple]:
    if not path.exists():
        return []
    rows = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            minutes = read_time(row["value"]).minutes
            if row["field"] not in FIELDS or minutes is None:
                raise BadInput(f"{path.name}: cannot use {row}")
            rows.append((row["flight"], row["field"], minutes, row["decided_by"], row["reason"]))
    return rows


def _script(name: str) -> str:
    return files("samesky").joinpath("sql", name).read_text(encoding="utf-8")


def build(source: Path, decisions: Path, database: str | Path = ":memory:") -> sqlite3.Connection:
    """Run every step into a new database and return the open connection."""
    rows = read_rows(source)
    db = sqlite3.connect(database)
    db.executescript(_script("01_schema.sql"))
    db.executemany("INSERT INTO airline_sites VALUES (?)", [(s,) for s in AIRLINE_SITES])
    db.executemany("INSERT INTO decisions VALUES (?,?,?,?,?)", read_decisions(decisions))
    for row_id, row in enumerate(rows, 1):
        db.execute("INSERT INTO raw_reports VALUES (?,?,?,?,?,?,?)",
                   (row_id, *(row.get(c) for c in COLUMNS)))
        for field, column in FIELDS.items():
            raw = row.get(column)
            db.execute("INSERT INTO readings VALUES (?,?,?,?,?,?,?,?)",
                       (row_id, row["src"], row["flight"], field, raw, *read_time(raw)))
    for name in ("02_scorecard", "03_shared_feeds", "04_reconcile", "05_backtest"):
        db.executescript(_script(f"{name}.sql"))
    db.commit()
    return db


def check(db: sqlite3.Connection) -> list[dict]:
    """Run the rules. Each result has the rule's id, level, title and number of failures."""
    rules = tomllib.loads(files("samesky").joinpath("rules.toml").read_text(encoding="utf-8"))
    return [
        {"id": r["id"], "level": r["level"], "title": r["title"],
         "failures": len(db.execute(r["sql"]).fetchall())}
        for r in rules["rule"]
    ]


def add_history(path: Path, source: Path, results: list[dict]) -> None:
    """Append this run to a CSV, so quality can be followed from load to load."""
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle)
        if is_new:
            out.writerow(["run_at", "file", *(r["id"] for r in results)])
        now = datetime.now(UTC).isoformat(timespec="seconds")
        out.writerow([now, source.name, *(r["failures"] for r in results)])
