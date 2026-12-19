import sys
import unittest
from unittest.mock import patch, Mock

import numpy as np
from streamlit.testing.v1 import AppTest

from visitor import Visitor


class PublicDemo(unittest.TestCase):
    def test_public_pages(self):
        with patch.dict(sys.modules, db_utils=None), patch("attendance.records", side_effect=AssertionError), patch("subjects.catalog", side_effect=AssertionError):
            app = AppTest.from_file("cloud.py", default_timeout=45).run()
            self.assertEqual(app.metric[2].value, "2")
            self.assertFalse(app.exception)
            for name in ["Registered Students", "Subject Management", "Register Student", "Live Attendance"]:
                app = AppTest.from_file("cloud.py", default_timeout=45).run()
                app.radio[0].set_value(name).run()
                self.assertFalse(app.exception)
                self.assertFalse(app.error)
            app.session_state.visitor.save_subject("NEW", "Session only", create=True)
            app.sidebar.button[0].click().run()
            self.assertNotIn("NEW", app.session_state.visitor.catalog())

    def test_private_camera(self):
        from camera import Camera, register
        a, b = Visitor(), Visitor()
        vector = np.ones(512)
        faces = Mock()
        faces.get_face_embeddings.return_value = [(vector, [0, 0, 20, 20])]
        with patch.dict(sys.modules, db_utils=None, face_utils=faces):
            self.assertTrue(register(None, "X", "Visitor", ["CS-101"], a))
            self.assertEqual(Camera("CS-101", 1, 0, 0, a).scan(None)[0][1], "Visitor")
            self.assertIsNone(Camera("CS-101", 1, 0, 0, b).scan(None)[0][1])
            self.assertEqual(len(a.records()), 3)
            self.assertEqual(len(b.records()), 2)
            self.assertNotIn("X", b.students())
