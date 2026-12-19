from pathlib import Path
import qdrant_client
from qdrant_client.http import models
import os
import numpy as np
from attendance import LOCK
import uuid

# 1. Initialize Database
client = qdrant_client.QdrantClient(path=os.getenv("ROLLCALL_DB", str(Path(__file__).resolve().parent / "student_db")))
collection_name = "faces"

def init_db():
    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=512,
                distance=models.Distance.COSINE
            )
        )

def add_student(real_id, name, vector, subjects=None):
    """
    Saves a student.
    - real_id: The text ID (e.g., 'ENG23DS0099')
    - We generate a UUID from this text because Qdrant requires UUID/Int IDs.
    """
    # Generate a unique UUID based on the text ID
    qdrant_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, real_id))

    with LOCK:
        existing = client.retrieve(collection_name, [qdrant_id], with_vectors=False)
        payload = dict(existing[0].payload) if existing else {}
        payload.update(name=name, real_id=real_id)
        if subjects is not None:
            payload["subjects"] = sorted(set(subjects))
        client.upsert(
            collection_name=collection_name,
            points=[
                models.PointStruct(
                    id=qdrant_id,
                    vector=vector.tolist(),
                    # We store the "Real ID" in the payload to retrieve it later
                    payload=payload
                )
            ]
        )

def search_student(vector):
    results = client.query_points(
        collection_name=collection_name,
        query=vector.tolist(),
        limit=1
    ).points

    if results:
        best_match = results[0]
        if best_match.score > 0.5:
            # Return Name, Real ID, and Score
            info = best_match.payload
            return info["name"], info["real_id"], best_match.score

    return None, None, 0.0

init_db()

def students():
    """Read all registration payloads without loading biometric vectors."""
    result = {}
    offset = None
    with LOCK:
        while True:
            points, offset = client.scroll(collection_name, offset=offset, limit=100,
                                           with_payload=True, with_vectors=False)
            for point in points:
                info = point.payload
                sid = str(info["real_id"])
                result[sid] = (info["name"], info.get("subjects", []))
            if offset is None:
                return dict(sorted(result.items()))


def change_registration(sid, name, subjects, expected, delete=False):
    point = str(uuid.uuid5(uuid.NAMESPACE_DNS, sid))
    with LOCK:
        rows = client.retrieve(collection_name, [point], with_vectors=False)
        if not rows or (rows[0].payload["name"], rows[0].payload.get("subjects", [])) != expected:
            raise ValueError("Registration changed. Refresh the directory and try again.")
        if delete:
            client.delete(collection_name, points_selector=models.PointIdsList(points=[point]))
            return
        if not name.strip():
            raise ValueError("Enter a full name.")
        client.set_payload(collection_name, payload={"name": name.strip(),
                           "subjects": sorted(set(subjects))}, points=[point])


def verify_saved(sid, vector):
    point = str(uuid.uuid5(uuid.NAMESPACE_DNS, sid))
    rows = client.retrieve(collection_name, [point], with_vectors=True)
    if not rows or rows[0].payload.get("real_id") != sid:
        raise RuntimeError("Registration was not persisted.")
    stored = np.asarray(rows[0].vector)
    if not np.isclose(np.dot(stored, vector) / np.linalg.norm(vector), 1, atol=1e-4):
        raise RuntimeError("Saved embedding verification failed.")
