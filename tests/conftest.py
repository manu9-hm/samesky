import csv
from pathlib import Path

import pytest

from samesky.pipeline import COLUMNS, build

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data" / "raw" / "flights.csv"


@pytest.fixture(scope="session")
def real():
    """The real file, with no decisions applied."""
    db = build(DATA, Path("no-decisions.csv"))
    yield db
    db.close()


@pytest.fixture
def make_csv(tmp_path):
    def make(*rows, header=COLUMNS, name="in.csv"):
        path = tmp_path / name
        with path.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerows([header, *rows])
        return path
    return make
