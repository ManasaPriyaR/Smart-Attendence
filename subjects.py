"""Subject catalog and daily reports for the current enrollment list."""
import json
import os
import re
from pathlib import Path

import pandas as pd

from attendance import LOCK

CATALOG = Path(os.getenv("ROLLCALL_CATALOG", str(Path(__file__).resolve().with_name("subjects.json"))))


def catalog():
    with LOCK:
        return json.loads(CATALOG.read_text(encoding="utf-8")) if CATALOG.exists() else {}


def save_subject(code, title, archived=False, *, create=False):
    code, title = code.strip(), title.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,49}", code) or not title:
        raise ValueError("Enter a subject name and a code starting with a letter or number.")
    with LOCK:
        items = catalog()
        if create and any(k.casefold() == code.casefold() for k in items):
            raise ValueError("That subject code already exists. Check archived subjects too.")
        if not create and code not in items:
            raise ValueError("Select an existing subject.")
        items[code] = {"title": title, "archived": archived}
        temp = CATALOG.with_suffix(".json.tmp")
        temp.write_text(json.dumps(items, indent=2, sort_keys=True), encoding="utf-8")
        temp.replace(CATALOG)


def daily_report(code, day, people, logs):
    times = {}
    for row in logs:
        if row["Date"] == day and row["Subject"] == code:
            times.setdefault(row["Student ID"], row["Time"])
    rows = [[code, day, sid, name, "Present" if sid in times else "Absent", times.get(sid, "")]
            for sid, (name, subjects) in people.items() if code in subjects]
    return pd.DataFrame(rows, columns=["Subject", "Date", "Student ID", "Name", "Status", "Time"])
