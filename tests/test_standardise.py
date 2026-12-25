import pytest

from samesky.standardise import read_time, show_time


@pytest.mark.parametrize("raw, shown, status, note", [
    # Every layout found in the real file.
    ("7:10 a.m.", "07:10", "standard", None),
    ("12:15 p.m.", "12:15", "standard", None),
    ("12:21 a.m.", "00:21", "standard", None),
    ("7:10aDec 1", "07:10", "reformatted", None),
    ("6:55 a.m. Dec 02", "06:55", "reformatted", None),
    ("5:50 a.m.Dec 02", "05:50", "reformatted", None),
    ("11/30 8:00 p.m.", "20:00", "reformatted", None),
    ("12/2/11 12:21 a.m.", "00:21", "reformatted", None),
    ("12/02/2011 6:55 a.m.", "06:55", "reformatted", None),
    ("6:55 a.m.  Fri 02-Dec-2011", "06:55", "reformatted", None),
    ("Thu  20:00", "20:00", "reformatted", None),
    ("12:30", "12:30", "reformatted", None),
    ("12:00noon", "12:00", "reformatted", None),
    ("10:34A 12-01-11", "10:34", "reformatted", None),
    ("2:46P", "14:46", "reformatted", None),
    ("10:30 p.m.*", "22:30", "reformatted", None),
    ("9:05 a.m. (-00:00)", "09:05", "reformatted", None),
    ("1:50 p.m. (+8:00)", "13:50", "reformatted", None),
    ("12:35 p.m.            Delayed", "12:35", "reformatted", None),
    ("6:47 p.m. (Estimated runway)", "18:47", "reformatted", "runway"),
    ("3:20 p.m. (Runway)", "15:20", "reformatted", "runway"),
    ("10:39 p.m.&nbsp(Estimated)", "22:39", "reformatted", "estimated"),
    ("", None, "blank", None),
    (None, None, "blank", None),
    ("Not Available", None, "placeholder", None),
    ("Dec 02 Contact Airline", None, "placeholder", None),
    # Values that must not be guessed at.
    ("25:10", None, "unreadable", None),
    ("9:75 a.m.", None, "unreadable", None),
    ("13:05 p.m.", None, "unreadable", None),
    ("0:30 a.m.", None, "unreadable", None),
    ("soon", None, "unreadable", None),
])
def test_read_time(raw, shown, status, note):
    reading = read_time(raw)
    assert (show_time(reading.minutes), reading.status, reading.note) == (shown, status, note)
