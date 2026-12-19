import logging
import os
import time
from threading import Lock

import av
import cv2

from attendance import LOCK, mark_attendance, now

INFERENCE = Lock()


def ice_config():
    servers = [{"urls": ["stun:stun.l.google.com:19302"]}]
    if os.getenv("TURN_URL"):
        servers.append(dict(urls=[os.environ["TURN_URL"]],
                            username=os.environ["TURN_USERNAME"],
                            credential=os.environ["TURN_PASSWORD"]))
    return {"iceServers": servers}


def register(image, student_id, name, subjects=None, visitor=None):
    from face_utils import get_face_embeddings
    with INFERENCE:
        faces = get_face_embeddings(image)
        if len(faces) != 1:
            return False
        if visitor is not None:
            visitor.add_face(student_id, name, faces[0][0], subjects)
            return True
        from db_utils import add_student, verify_saved
        with LOCK:
            add_student(student_id, name, faces[0][0], subjects)
            verify_saved(student_id, faces[0][0])
        return True


class Camera:
    def __init__(self, subject, zoom, pan_x, pan_y, visitor=None):
        self.visitor = visitor
        self.subject = subject
        self.zoom, self.x, self.y = zoom, pan_x, pan_y
        self.last = 0
        self.boxes = []
        self.seen = set()
        self.error = None
        self.status = "Waiting for video frames…"

    def scan(self, image):
        self.status = "Loading face recognition…"
        if self.visitor is None:
            from db_utils import search_student
            record = mark_attendance
        else:
            search_student = self.visitor.search
            record = self.visitor.mark
        from face_utils import get_face_embeddings
        boxes = []
        with INFERENCE:
            faces = get_face_embeddings(image)
        with LOCK:
            for vector, bbox in faces:
                name, sid, score = search_student(vector)
                known = bool(name and score > 0.5)
                if known:
                    key = (sid, now().date())
                    if key not in self.seen:
                        record(sid, name, self.subject)
                        self.seen.add(key)
                boxes.append((tuple(map(int, bbox)), name if known else None))
        if not boxes:
            self.status = "No face detected. Move closer and face the camera."
        elif not any(label for _, label in boxes):
            self.status = "No match. Check Registered Students or retake the portrait in even light."
        else:
            self.status = "Match found. Repeat check-ins are counted only once."
        return boxes

    def __call__(self, frame):
        image = frame.to_ndarray(format="bgr24")
        h, w = image.shape[:2]
        if self.zoom > 1:
            cw, ch = int(w / self.zoom), int(h / self.zoom)
            x = (w - cw) * (100 + self.x) // 200
            y = (h - ch) * (100 + self.y) // 200
            image = cv2.resize(image[y:y+ch, x:x+cw], (w, h))
        if time.monotonic() - self.last >= 0.35 and not self.error:
            self.last = time.monotonic()
            try:
                self.boxes = self.scan(image)
            except ImportError as exc:
                self.boxes = []
                self.error = f"Face recognition unavailable. {exc}"
            except Exception:
                logging.exception("Attendance scan failed")
                self.boxes = []
                self.error = "Scanning paused. Stop the camera and check the server logs."
        for (x, y, right, bottom), name in self.boxes:
            color = (148, 220, 45) if name else (70, 140, 255)
            cv2.rectangle(image, (x, y), (right, bottom), color, 2)
            cv2.putText(image, name or "Unknown", (x, max(20, y-8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        return av.VideoFrame.from_ndarray(image, format="bgr24")
