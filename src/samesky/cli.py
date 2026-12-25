"""Command line: run, review, ask."""

import argparse
import csv
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from . import workbook
from .pipeline import BadInput, add_history, build, check


def run(args) -> int:
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    draft = out / "samesky.db.tmp"
    draft.unlink(missing_ok=True)
    try:
        with closing(build(args.input, args.decisions, draft)) as db:
            results = check(db)
            add_history(out / "history.csv", args.input, results)
            for r in results:
                print(f"{r['id']}  {r['failures']:>6,}  {r['title']}")
            stopped = [r["id"] for r in results if r["level"] == "stop" and r["failures"]]
            if stopped:
                print(f"\nStopped by {', '.join(stopped)}. Earlier results were left as they are.")
                return 1
            workbook.write(db, results, out / "review.xlsx")
            print("\nWith the airline's website hidden:")
            for method, right, total in db.execute(
                    "SELECT method, sum(is_right), count(*) FROM backtest GROUP BY method "
                    "ORDER BY avg(is_right)"):
                print(f"  {method:<18} {right} of {total} right ({right / total:.1%})")
        os.replace(draft, out / "samesky.db")
    finally:
        draft.unlink(missing_ok=True)
    print(f"\nWrote {out / 'review.xlsx'} and {out / 'samesky.db'}")
    return 0


def review(args) -> int:
    count = workbook.collect_decisions(args.workbook, args.decisions)
    print(f"Saved {count} answer(s) to {args.decisions}. Run `samesky run` to apply them.")
    return 0


def ask(args) -> int:
    requests = {p.stem: p for p in sorted(args.requests.glob("*.sql"))}
    if not args.name:
        for name, path in requests.items():
            print(f"{name:<22} {path.read_text(encoding='utf-8').splitlines()[0].lstrip('- ')}")
        return 0
    if args.name not in requests:
        raise BadInput(f"No request named {args.name!r}. Run `samesky ask` to list them.")
    database = args.out / "samesky.db"
    if not database.exists():
        raise BadInput("Run `samesky run` first.")
    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
        cursor = db.execute(requests[args.name].read_text(encoding="utf-8"))
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow([c[0] for c in cursor.description])
        writer.writerows(cursor)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="samesky", description=__doc__)
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("run", help="clean, reconcile, check, and write the workbook")
    p.add_argument("input", type=Path, nargs="?", default=Path("data/raw/flights.csv"),
                   help="a .csv or .xlsx file")
    p.add_argument("--decisions", type=Path, default=Path("decisions/decisions.csv"))
    p.add_argument("--out", type=Path, default=Path("out"))
    p.set_defaults(action=run)

    p = commands.add_parser("review", help="save the answers from a returned workbook")
    p.add_argument("workbook", type=Path)
    p.add_argument("--decisions", type=Path, default=Path("decisions/decisions.csv"))
    p.set_defaults(action=review)

    p = commands.add_parser("ask", help="answer a saved question, or list them")
    p.add_argument("name", nargs="?")
    p.add_argument("--requests", type=Path, default=Path("requests"))
    p.add_argument("--out", type=Path, default=Path("out"))
    p.set_defaults(action=ask)

    args = parser.parse_args(argv)
    try:
        return args.action(args)
    except (BadInput, FileNotFoundError) as problem:
        print(f"Error: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
