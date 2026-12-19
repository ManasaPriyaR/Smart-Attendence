import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch, Mock

import attendance
from streamlit.testing.v1 import AppTest


class Portal(unittest.TestCase):
    def setUp(self):
        import subjects
        folder = tempfile.TemporaryDirectory()
        isolated = patch.object(subjects, "CATALOG", Path(folder.name) / "subjects.json")
        isolated.start()
        self.addCleanup(isolated.stop)
        self.addCleanup(folder.cleanup)
        log = patch.object(attendance, "LOG", Path(folder.name) / "log.csv")
        log.start()
        self.addCleanup(log.stop)

    def test_concurrent(self):
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda _: attendance.mark_attendance("001", "Ada", "CS"), range(20)))
        self.assertEqual(sum(results), 1)
        self.assertTrue(attendance.mark_attendance("001", "Ada", "Math"))
        self.assertEqual(len(attendance.records()), 2)

    def test_pages(self):
        app = AppTest.from_file("app.py", default_timeout=30).run()
        self.assertFalse(app.exception)
        attendance.mark_attendance("001", "Ada", "CS")
        attendance.mark_attendance("002", "Lee", "Math")
        app.run()
        app.text_input[0].set_value("001").run()
        self.assertEqual(list(app.dataframe[0].value.Name), ["Ada"])
        for page in ["Register Student", "Live Attendance"]:
            # AppTest has no browser session manager.
            with patch("streamlit_webrtc.component.get_this_session_info", return_value=None):
                app.radio[0].set_value(page).run()
            self.assertFalse(app.exception)

    def test_shortcut_and_camera(self):
        app = AppTest.from_file("app.py", default_timeout=30).run()
        app.button[0].click().run()
        self.assertEqual(app.radio[0].value, "Live Attendance")
        self.assertEqual([t.label for t in app.text_input], ["Subject code"])
        mock_db = Mock()
        mock_db.students.return_value = {"001": ("Ada", [])}
        with patch("streamlit_webrtc.component.get_this_session_info", return_value=None), patch.dict(sys.modules, db_utils=mock_db):
            app.text_input[0].set_value("CS-101").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["processor"].subject, "CS-101")

    def test_frame(self):
        import av
        import numpy as np
        from camera import Camera
        face = Mock()
        face.get_face_embeddings.return_value = [(1, [5, 5, 30, 30]), (2, [40, 5, 60, 30])]
        db = Mock()
        db.search_student.side_effect = [("Ada", "001", .9), (None, None, 0)]
        frame = av.VideoFrame.from_ndarray(np.zeros((80, 80, 3), dtype=np.uint8), format="bgr24")
        with patch.dict(sys.modules, face_utils=face, db_utils=db):
            result = Camera("CS", 2, 100, -100)(frame)
        self.assertEqual(result.width, 80)
        self.assertEqual([r["Student ID"] for r in attendance.records()], ["001"])
