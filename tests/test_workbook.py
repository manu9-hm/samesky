import datetime
import sqlite3

import pytest
from conftest import DATA, ROOT
from openpyxl import load_workbook

from samesky.cli import main
from samesky.workbook import REVIEW


@pytest.fixture
def ran(tmp_path):
    decisions = tmp_path / "decisions.csv"
    args = ["run", str(DATA), "--decisions", str(decisions), "--out", str(tmp_path)]
    assert main(args) == 0
    return tmp_path, decisions, args


def answer(folder, *cells):
    book = load_workbook(folder / "review.xlsx")
    for col, value in zip("HIJ", cells):
        book[REVIEW][f"{col}2"] = value
    book.save(folder / "back.xlsx")
    return str(folder / "back.xlsx")


def test_an_answer_is_saved_and_applied(ran):
    folder, decisions, args = ran
    back = answer(folder, datetime.time(5, 50), "Asha", "Confirmed with the airline")
    assert main(["review", back, "--decisions", str(decisions)]) == 0
    assert main(args) == 0
    db = sqlite3.connect(folder / "samesky.db")
    assert db.execute("SELECT minutes, source, needs_review FROM trusted "
                      "WHERE basis = 'decision'").fetchall() == [(350, "Asha", 0)]
    assert db.execute("SELECT count(*) FROM trusted WHERE needs_review").fetchone()[0] == 13


@pytest.mark.parametrize("cells", [("soon", "Asha", "Called"), ("05:50", None, None)])
def test_a_bad_answer_saves_nothing(ran, cells, capsys):
    folder, decisions, _ = ran
    assert main(["review", answer(folder, *cells), "--decisions", str(decisions)]) == 2
    assert "Nothing was saved. row 2" in capsys.readouterr().err
    assert not decisions.exists()


def test_a_stopped_load_keeps_the_earlier_results(ran, make_csv):
    folder, _, args = ran
    before = (folder / "samesky.db").read_bytes(), (folder / "review.xlsx").read_bytes()
    bad = make_csv(("aa", "AA-1-JFK-LAX", "soon", "", "", ""))
    assert main(["run", str(bad), *args[2:]]) == 1
    after = (folder / "samesky.db").read_bytes(), (folder / "review.xlsx").read_bytes()
    assert before == after
    assert len((folder / "history.csv").read_text().splitlines()) == 3


def test_website_text_cannot_run_as_a_formula(make_csv, tmp_path):
    bad = make_csv(("aa", "AA-1-JFK-LAX", "7:00 a.m.", "7:00 a.m.", "9:00 a.m.", "9:00 a.m."),
                   ("x", "AA-1-JFK-LAX", "=1+1 7:00 a.m.", "7:00 a.m.", "9:00 a.m.", ""))
    assert main(["run", str(bad), "--decisions", str(tmp_path / "d"), "--out", str(tmp_path)]) == 0
    cell = load_workbook(tmp_path / "review.xlsx")["Change log"]["E3"]
    assert (cell.value, cell.data_type) == ("=1+1 7:00 a.m.", "s")


@pytest.mark.parametrize("path", sorted((ROOT / "requests").glob("*.sql")), ids=lambda p: p.stem)
def test_every_saved_question_runs(real, path):
    text = path.read_text()
    assert text.startswith("-- ")
    assert real.execute(text).fetchall()
