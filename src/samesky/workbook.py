"""The Excel workbook that goes to the people who own the data."""

import csv
import sqlite3
from contextlib import closing
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .pipeline import BadInput
from .standardise import read_time, show_time

HEAD = PatternFill("solid", fgColor="1F3A4D")
INPUT = PatternFill("solid", fgColor="FFF4CC")
NAMES = {
    "sched_dep": "Scheduled departure", "act_dep": "Actual departure",
    "sched_arr": "Scheduled arrival", "act_arr": "Actual arrival",
}
CODES = {name: code for code, name in NAMES.items()}
REVIEW = "To review"
REVIEW_COLUMNS = ["Flight", "Field", "Scheduled", "Suggested", "Suggested by",
                  "That site's match rate", "What the sites said", "Your answer", "Your name",
                  "Reason"]


def _table(sheet, header, rows, widths, top=1):
    for col, title in enumerate(header, 1):
        cell = sheet.cell(top, col, title)
        cell.font, cell.fill = Font(name="Calibri", bold=True, color="FFFFFF"), HEAD
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.column_dimensions[get_column_letter(col)].width = widths[col - 1]
    for line, row in enumerate(rows, top + 1):
        for col, value in enumerate(row, 1):
            cell = sheet.cell(line, col, value)
            if isinstance(value, str):
                cell.data_type = "s"  # text from a website must never run as a formula
    sheet.freeze_panes = sheet.cell(top + 1, 1)
    if rows:
        sheet.auto_filter.ref = f"A{top}:{get_column_letter(len(header))}{top + len(rows)}"


def _review_rows(db):
    rows = db.execute("""
        SELECT t.flight, t.field, s.minutes, t.minutes, t.source, t.trust
        FROM trusted t
        LEFT JOIN trusted s ON s.flight = t.flight AND s.field = replace(t.field, 'act', 'sched')
        WHERE t.needs_review ORDER BY t.flight, t.field""").fetchall()
    for flight, field, sched, value, source, trust in rows:
        said = db.execute("""
            SELECT minutes, count(*) FROM readings
            WHERE flight = ? AND field = ? AND minutes IS NOT NULL
            GROUP BY minutes ORDER BY count(*) DESC, minutes""", (flight, field)).fetchall()
        text = ", ".join(f"{show_time(m)} ({n} site{'s' if n > 1 else ''})" for m, n in said)
        yield (flight, NAMES[field], show_time(sched), show_time(value), source, trust, text)


def write(db: sqlite3.Connection, results: list[dict], path: Path) -> None:
    book = Workbook()
    summary = book.active
    summary.title = "Summary"

    review = book.create_sheet(REVIEW)
    rows = list(_review_rows(db))
    _table(review, REVIEW_COLUMNS, rows, [20, 20, 11, 11, 22, 13, 60, 13, 16, 34])
    for line in range(2, len(rows) + 2):
        review.cell(line, 6).number_format = "0%"
        review.cell(line, 7).alignment = Alignment(wrap_text=True, vertical="top")
        for col in (8, 9, 10):
            review.cell(line, col).fill = INPUT
        review.cell(line, 8).number_format = "@"
    if rows:
        times = DataValidation(type="custom", allow_blank=True, showErrorMessage=True,
                               formula1="ISNUMBER(TIMEVALUE(H2))", errorTitle="Not a time",
                               error="Please type a 24-hour time such as 18:47")
        times.add(f"H2:H{len(rows) + 1}")
        review.add_data_validation(times)

    flights = book.create_sheet("Clean flights")
    wide = {}
    for flight, field, minutes, needs in db.execute(
            "SELECT flight, field, minutes, needs_review FROM trusted ORDER BY flight"):
        entry = wide.setdefault(flight, {"open": 0})
        entry[field] = show_time(minutes)
        entry["open"] += needs
    _table(flights, ["Flight", *NAMES.values(), "Values still to review"],
           [(f, *(v[c] for c in NAMES), v["open"]) for f, v in wide.items()],
           [22, 13, 13, 13, 13, 13])

    changes = book.create_sheet("Change log")
    log = db.execute("""
        SELECT row_id, source, flight, field, raw_value, trusted, action, basis
        FROM change_log WHERE action <> 'unchanged' ORDER BY row_id, field""")
    _table(changes, ["Row", "Website", "Flight", "Field", "Received", "Now", "Action", "Based on"],
           [(r, s, f, NAMES[c], raw, show_time(t), a, b) for r, s, f, c, raw, t, a, b in log],
           [8, 22, 20, 20, 30, 9, 14, 12])

    sites = book.create_sheet("Website scorecard")
    card = db.execute("""
        SELECT source, feed, field, checked, match_rate, median_off
        FROM scorecard JOIN feeds USING (source) ORDER BY field, match_rate DESC, source""")
    _table(sites, ["Website", "Shares a feed with", "Field", "Values checked",
                   "Matches the airline", "Typical minutes off"],
           [(s, "" if s == g else g, NAMES[f], n, r, m) for s, g, f, n, r, m in card],
           [24, 24, 20, 12, 12, 12])
    for row in sites.iter_rows(min_row=2, min_col=5, max_col=5):
        row[0].number_format = "0%"

    checks = book.create_sheet("Checks")
    _table(checks, ["Rule", "If it fails", "What is checked", "Failures"],
           [(r["id"], "Load is stopped" if r["level"] == "stop" else "Counted", r["title"],
             r["failures"]) for r in results], [8, 16, 78, 10])

    _summary(summary, db, len(rows))
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def _summary(sheet, db, open_items):
    websites, flights, received = db.execute(
        "SELECT count(DISTINCT source), count(DISTINCT flight), 4 * count(*) FROM raw_reports"
    ).fetchone()
    sheet["A1"] = "Flight times: data quality summary"
    sheet["A1"].font = Font(name="Calibri", bold=True, size=15)
    sheet["A2"] = f"{websites} websites, {flights} flights, {received:,} values received"
    sheet.column_dimensions["A"].width = 46
    sheet.column_dimensions["B"].width = 12
    sheet.column_dimensions["C"].width = 12

    def block(top, title, rows):
        for col, text in enumerate(title, 1):
            cell = sheet.cell(top, col, text)
            cell.font, cell.fill = Font(name="Calibri", bold=True, color="FFFFFF"), HEAD
        for line, row in enumerate(rows, top + 1):
            for col, value in enumerate(row, 1):
                sheet.cell(line, col, value)
        return top + len(rows) + 2

    actions = [("Reformatted, same time", "reformatted"), ("Filled, was missing", "filled"),
               ("Corrected, was a different time", "corrected"),
               ("Still missing", "still missing")]
    top = block(4, ["What was changed", "Values", "Share"], [
        (label, f"=COUNTIF('Change log'!G:G,\"{code}\")", f"=B{5 + i}/{received}")
        for i, (label, code) in enumerate(actions)])
    top = block(top, ["Waiting for a person", "Values"], [
        ("Values to review", open_items),
        ("Answered in this workbook", f"=COUNTA('{REVIEW}'!H2:H{max(open_items, 1) + 1})")])
    score = db.execute("""
        SELECT method, sum(is_right), avg(is_right) FROM backtest
        GROUP BY method ORDER BY avg(is_right)""").fetchall()
    block(top, ["Right when the airline's site is hidden", "Values", "Share"],
          [(m.capitalize(), n, s) for m, n, s in score])
    for row in sheet.iter_rows(min_row=5, min_col=2, max_col=3):
        row[0].number_format, row[1].number_format = "#,##0", "0.0%"


def collect_decisions(workbook: Path, decisions: Path) -> int:
    """Copy the answers from a returned workbook into the decisions file."""
    with closing(load_workbook(workbook, data_only=True)) as book:
        if REVIEW not in book.sheetnames:
            raise BadInput(f"{workbook.name} has no sheet named {REVIEW!r}")
        lines = list(book[REVIEW].iter_rows(values_only=True))
    if not lines or list(lines[0][:len(REVIEW_COLUMNS)]) != REVIEW_COLUMNS:
        raise BadInput(f"The columns of {REVIEW!r} have been changed")

    answers, problems = {}, []
    for number, line in enumerate(lines[1:], 2):
        row = dict(zip(REVIEW_COLUMNS, line))
        answer = row["Your answer"]
        if answer in (None, ""):
            continue
        # Excel may turn a typed time into a time value.
        text = answer.strftime("%H:%M") if hasattr(answer, "strftime") else str(answer).strip()
        minutes = read_time(text).minutes
        if minutes is None:
            problems.append(f"row {number}: {text!r} is not a time")
        elif not row["Your name"] or not row["Reason"]:
            problems.append(f"row {number}: a name and a reason are needed")
        else:
            answers[row["Flight"], CODES[row["Field"]]] = (
                show_time(minutes), row["Your name"], row["Reason"])
    if problems:
        raise BadInput("Nothing was saved. " + "; ".join(problems))

    saved = {}
    if decisions.exists():
        with decisions.open(newline="", encoding="utf-8") as handle:
            saved = {(r["flight"], r["field"]): (r["value"], r["decided_by"], r["reason"])
                     for r in csv.DictReader(handle)}
    saved.update(answers)
    decisions.parent.mkdir(parents=True, exist_ok=True)
    with decisions.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle)
        out.writerow(["flight", "field", "value", "decided_by", "reason"])
        out.writerows([*key, *value] for key, value in sorted(saved.items()))
    return len(answers)
