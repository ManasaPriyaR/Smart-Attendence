import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

import attendance
import subjects


class RosterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for module, attr, name in [(attendance, "LOG", "log.csv"), (subjects, "CATALOG", "subjects.json")]:
            task = patch.object(module, attr, Path(folder.name) / name)
            task.start()
            self.addCleanup(task.stop)
        import os
        import sys
        import importlib.util
        spec = importlib.util.spec_from_file_location("db_utils", "db_utils.py")
        db = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, ROLLCALL_DB=str(Path(folder.name) / "test_db")):
            spec.loader.exec_module(db)
        self.db = db
        self.addCleanup(db.client.close)
        modules = patch.dict(sys.modules, db_utils=db)
        modules.start()
        self.addCleanup(modules.stop)

    def test_roster(self):
        db = self.db
        subjects.save_subject("CS", "Computing", create=True)
        subjects.save_subject("MA", "Math", create=True)
        with self.assertRaises(ValueError):
            subjects.save_subject("cs", "Duplicate", create=True)
        v = np.eye(2, 512, dtype=np.float32)
        db.add_student("001", "Ada", v[0])
        db.verify_saved("001", v[0])
        db.change_registration("001", "Ada L", ["CS", "MA"], ("Ada", []))
        db.add_student("002", "Lee", v[1], ["CS"])
        self.assertEqual(db.search_student(v[0])[:2], ("Ada L", "001"))
        attendance.mark_attendance("001", "Ada L", "CS")
        day = attendance.now().date().isoformat()
        rows = subjects.daily_report("CS", day, db.students(), attendance.records())
        self.assertEqual(rows.Status.tolist(), ["Present", "Absent"])
        self.assertEqual(subjects.daily_report("MA", day, db.students(), attendance.records()).Status.tolist(), ["Absent"])
        subjects.save_subject("MA", "Mathematics", True)
        self.assertTrue(subjects.catalog()["MA"]["archived"])
        db.change_registration("001", "", [], db.students()["001"], delete=True)
        self.assertNotIn("001", db.students())
        self.assertIsNone(db.search_student(v[0])[0])
        self.assertEqual(len(attendance.records()), 1)

    def test_navigation(self):
        self.db.add_student("001", "Ada", np.ones(512))
        app = AppTest.from_file("app.py", default_timeout=60).run()
        app.radio[0].set_value("Subject Management").run()
        app.text_input[0].set_value("CS")
        app.text_input[1].set_value("Computing")
        app.button[0].click().run()
        self.assertFalse(app.exception)
        app.radio[0].set_value("Registered Students").run()
        app.text_input[0].set_value("ada").run()
        self.assertEqual(len(app.dataframe[0].value), 1)
        app.selectbox[1].set_value("001").run()
        app.multiselect[0].set_value(["CS"])
        next(b for b in app.button if b.label == "Save changes").click().run()
        self.assertFalse(app.exception)
        app.radio[0].set_value("Subject Management").run()
        self.assertEqual(app.metric[0].value, "1")
        self.assertEqual(app.dataframe[0].value.Status.tolist(), ["Absent"])
