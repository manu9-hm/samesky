"""Turn the many ways a website writes a time into minutes after midnight."""

import re
from typing import NamedTuple

STANDARD = re.compile(r"\d{1,2}:\d{2} [ap]\.m\.")
PLACEHOLDER = re.compile(r"not available|contact airline", re.IGNORECASE)

# The first clock time in the text. A trailing letter counts as a.m./p.m. even when a month
# follows directly, as in "7:10aDec 1". An offset such as "(-00:00)" is not a clock time.
CLOCK = re.compile(
    r"(?<![\d+-])(\d{1,2}):(\d{2})(?!\d)\s*(noon|[ap]\.m\.|[ap](?=[A-Z]|\s|$)|[AP](?=\s|$))?"
)


class Reading(NamedTuple):
    minutes: int | None
    status: str  # standard, reformatted, blank, placeholder or unreadable
    note: str | None  # estimated or runway: the site says this is not a gate time


def read_time(raw: str | None) -> Reading:
    text = (raw or "").replace("&nbsp", " ").strip()
    if not text:
        return Reading(None, "blank", None)

    lowered = text.lower()
    note = "runway" if "runway" in lowered else "estimated" if "estimated" in lowered else None

    match = CLOCK.search(text)
    if not match:
        return Reading(None, "placeholder" if PLACEHOLDER.search(text) else "unreadable", note)

    hour, minute = int(match[1]), int(match[2])
    half = (match[3] or "").lower()[:1]
    if minute > 59 or hour > 23 or (half and not 1 <= hour <= 12):
        return Reading(None, "unreadable", note)
    if half in ("p", "n"):
        hour = hour % 12 + 12
    elif half == "a":
        hour %= 12

    status = "standard" if STANDARD.fullmatch(raw) else "reformatted"
    return Reading(hour * 60 + minute, status, note)


def show_time(minutes: int | None) -> str | None:
    return None if minutes is None else f"{minutes // 60:02d}:{minutes % 60:02d}"
