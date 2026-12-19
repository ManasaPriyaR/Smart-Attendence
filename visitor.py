"""Session-only example data. No access to the local directory or attendance files."""
import re

import numpy as np

from attendance import LOCK, now


class Visitor:
    def __init__(self):
        self.items = {
            "CS-101": {"title": "Computer Networks", "archived": False},
            "CS-204": {"title": "Database Systems", "archived": False},
        }
        self.people = {
            "DEMO01": ("Demo Student A", ["CS-101", "CS-204"]),
            "DEMO02": ("Demo Student B", ["CS-101"]),
            "DEMO03": ("Demo Student C", ["CS-204"]),
        }
        self.faces = {}
        self.logs = []
        for sid, code in [("DEMO01", "CS-101"), ("DEMO03", "CS-204")]:
            self.mark(sid, self.people[sid][0], code)

    def records(self):
        with LOCK:
            return self.logs.copy()

    def students(self):
        with LOCK:
            return self.people.copy()

    def catalog(self):
        return self.items.copy()

    def save_subject(self, code, title, archived=False, *, create=False):
        code, title = code.strip(), title.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,49}", code) or not title:
            raise ValueError("Enter a valid subject code and name.")
        if create and code.casefold() in {k.casefold() for k in self.items}:
            raise ValueError("This subject code already exists.")
        self.items[code] = {"title": title, "archived": archived}

    def change_registration(self, sid, name, subjects, expected, delete=False):
        with LOCK:
            if self.people.get(sid) != expected:
                raise ValueError("Refresh the directory and try again.")
            if delete:
                self.people.pop(sid)
                self.faces.pop(sid, None)
            elif name.strip():
                self.people[sid] = (name.strip(), sorted(set(subjects)))
            else:
                raise ValueError("Enter a name.")

    def add_face(self, sid, name, vector, subjects):
        with LOCK:
            prior = self.people.get(sid, ("", []))[1]
            self.faces[sid] = vector / np.linalg.norm(vector)
            self.people[sid] = (name, sorted(set(prior if subjects is None else subjects)))

    def search(self, vector):
        with LOCK:
            if not self.faces:
                return None, None, 0.0
            query = vector / np.linalg.norm(vector)
            score, sid = max((float(np.dot(query, v)), k) for k, v in self.faces.items())
            return self.people[sid][0], sid, score

    def mark(self, sid, name, subject):
        with LOCK:
            stamp = now()
            day = stamp.date().isoformat()
            if any((r["Student ID"], r["Date"], r["Subject"]) == (sid, day, subject)
                   for r in self.logs):
                return False
            self.logs.append({"Student ID": sid, "Name": name, "Subject": subject,
                              "Time": stamp.strftime("%H:%M:%S"), "Date": day})
            return True
