import csv

import pytest
from openpyxl import Workbook

from samesky.pipeline import COLUMNS, BadInput, build, check

NONE = "no-decisions.csv"
FLIGHT = "AA-1-JFK-LAX"
GOOD = ("aa", FLIGHT, "7:00 a.m.", "7:05 a.m.", "9:00 a.m.", "9:10 a.m.")


def failures(db):
    return {r["id"]: r["failures"] for r in check(db)}


def test_no_rule_stops_the_real_file(real):
    assert not [r for r in check(real) if r["level"] == "stop" and r["failures"]]


def test_every_value_is_accounted_for(real):
    counts = dict(real.execute("SELECT action, count(*) FROM change_log GROUP BY action"))
    assert counts == {"corrected": 2104, "filled": 2402, "reformatted": 378, "unchanged": 4620}
    assert sum(counts.values()) == 2376 * 4


def test_one_trusted_value_per_flight_and_field(real):
    assert real.execute("SELECT count(*) FROM trusted").fetchone()[0] == 400
    assert real.execute("SELECT count(*) FROM trusted WHERE needs_review").fetchone()[0] == 14


def test_backtest_beats_a_majority_vote(real):
    right = dict(real.execute("SELECT method, sum(is_right) FROM backtest GROUP BY method"))
    assert right == {"majority vote": 306, "one vote per feed": 272, "best site first": 372}


def test_backtest_never_uses_the_airline(real):
    assert real.execute("SELECT count(*) FROM compared JOIN airline_sites USING (source)"
                        ).fetchone()[0] == 0


def test_airline_wins_over_the_crowd(make_csv):
    crowd = [(f"site{i}", FLIGHT, "7:00 a.m.", "7:30 a.m.", "9:00 a.m.", "") for i in range(5)]
    db = build(make_csv(GOOD, *crowd), make_csv(name="d.csv", header=["flight"]))
    assert db.execute("SELECT minutes, basis FROM trusted WHERE field = 'act_dep'"
                      ).fetchone() == (425, "airline")


def test_minutes_off_goes_the_short_way_round_midnight(make_csv, tmp_path):
    late = ("aa", FLIGHT, "11:00 p.m.", "11:58 p.m.", "1:00 a.m.", "1:00 a.m.")
    site = ("site", FLIGHT, "11:00 p.m.", "12:03 a.m.", "1:00 a.m.", "1:00 a.m.")
    db = build(make_csv(late, site), tmp_path / NONE)
    assert db.execute("SELECT minutes_off FROM compared WHERE field = 'act_dep'"
                      ).fetchone() == (5,)


def test_a_value_nobody_has_stays_missing_and_goes_to_review(make_csv, tmp_path):
    db = build(make_csv((*GOOD[:5], "Not Available")), tmp_path / NONE)
    assert db.execute("SELECT minutes, basis, needs_review FROM trusted WHERE field = 'act_arr'"
                      ).fetchone() == (None, "missing", 1)


@pytest.mark.parametrize("rule, rows", [
    ("R01", [GOOD, GOOD]),
    ("R02", [("aa", "AA 1 JFK", *GOOD[2:])]),
    ("R02", [("", *GOOD[1:])]),
    ("R04", [(*GOOD[:5], "around nine")]),
    ("R05", [GOOD, ("ua", FLIGHT, "7:00 a.m.", "7:06 a.m.", "9:00 a.m.", "9:10 a.m.")]),
    ("R10", [("aa", FLIGHT, "7:00 a.m.", "6:00 a.m.", "9:00 a.m.", "9:10 a.m.")]),
])
def test_each_rule_catches_its_fault(make_csv, tmp_path, rule, rows):
    assert failures(build(make_csv(GOOD), tmp_path / NONE))[rule] == 0
    assert failures(build(make_csv(*rows), tmp_path / NONE))[rule] > 0


def test_excel_input_gives_the_same_result(make_csv, tmp_path):
    book = Workbook()
    for row in (COLUMNS, GOOD):
        book.active.append(row)
    book.save(tmp_path / "in.xlsx")
    query = "SELECT * FROM trusted ORDER BY flight, field"
    from_excel = build(tmp_path / "in.xlsx", tmp_path / NONE).execute(query).fetchall()
    assert from_excel == build(make_csv(GOOD), tmp_path / NONE).execute(query).fetchall()


def test_missing_column_is_named(make_csv, tmp_path):
    with pytest.raises(BadInput, match="act_arr_time"):
        build(make_csv(GOOD[:5], header=COLUMNS[:5]), tmp_path / NONE)


def test_unusable_decision_is_refused(make_csv, tmp_path):
    path = tmp_path / "decisions.csv"
    with path.open("w", newline="") as handle:
        csv.writer(handle).writerows([["flight", "field", "value", "decided_by", "reason"],
                                      [FLIGHT, "act_arr", "later", "Asha", "Called"]])
    with pytest.raises(BadInput, match="later"):
        build(make_csv(GOOD), path)
