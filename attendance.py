"""Shared by Streamlit sessions and WebRTC worker threads in one process."""
import csv
import os
from datetime import datetime
from pathlib import Path
from threading import RLock
from zoneinfo import ZoneInfo

LOG = Path(__file__).resolve().with_name("attendance_log.csv")
FIELDS = ["Student ID", "Name", "Subject", "Time", "Date"]
LOCK = RLock()


def now():
    zone = os.getenv("ATTENDANCE_TZ")
    return datetime.now(ZoneInfo(zone)) if zone else datetime.now()


def records():
    with LOCK:
        if not LOG.exists() or not LOG.stat().st_size:
            return []
        with LOG.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != FIELDS:
                raise ValueError("Unexpected attendance_log.csv header")
            return list(reader)


def mark_attendance(student_id, name, subject):
    with LOCK:
        stamp = now()
        day = stamp.date().isoformat()
        student_id = str(student_id)
        if any((r["Student ID"], r["Date"], r["Subject"]) == (student_id, day, subject)
               for r in records()):
            return False
        with LOG.open("a", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            if not stream.tell():
                writer.writerow(FIELDS)
            writer.writerow([student_id, name, subject, stamp.strftime("%H:%M:%S"), day])
        return True
