# Rollcall | Smart Campus attendance

**[Open the live demo ↗](https://rollcall-manasapriyar.streamlit.app/)** · [View the deployed source](https://github.com/ManasaPriyaR/Smart-Attendence/tree/feature/browser-attendance)

Explore the dashboard, manage sample students and subjects, and download attendance reports. No sign-in is required. Each visitor gets a separate demo session.

## Linux and GitHub Codespaces

The setup instructions below apply to the [deployed branch](https://github.com/ManasaPriyaR/Smart-Attendence/tree/feature/browser-attendance). Select `feature/browser-attendance` before creating a Codespace. Back up any existing student_db/ and attendance_log.csv before switching versions.

From the repository root in a Debian/Ubuntu Codespace with Python 3.11 (use `pyenv install -s 3.11.11 && pyenv local 3.11.11` if needed):

```bash
sudo apt-get update
sudo apt-get install -y build-essential python3-dev libglib2.0-0 libgomp1 libgl1
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
python -m unittest test_portal test_roster
export ATTENDANCE_TZ=Asia/Kolkata
python -m streamlit run app.py --server.address=0.0.0.0 --server.port=8501
```

The bundled Windows wheel is unused. The supported setup uses the InsightFace 1.0.1 Python package. The first registration or live scan needs outbound internet and disk space to download buffalo_l under ~/.insightface/models. Allow time for CPU initialization. Use a timezone appropriate to the campus. Without ATTENDANCE_TZ the server clock determines the day.

## Camera walkthrough

1. In Ports, forward 8501 privately and open the HTTPS address in a separate browser tab. Local users can open http://localhost:8501. Allow camera access in both browser and OS settings. Close other applications using the camera.
2. Register Student saves one portrait's embedding with a name and ID. Reusing an ID updates that registration.
3. In Live Attendance, select a subject. Without a catalog, enter a code and press Enter. Check the camera heading, then select Start. Stop before changing classes. Video is sent to the Streamlit server for processing, with audio disabled. No camera URL is needed.
4. Verify the student appears once, even after restarting the stream for the same subject and day. Check that another subject gets a separate row. Review matches manually and export filtered records from Dashboard.

If Start hangs, HTTPS forwarding only carries the app connection. WebRTC also needs a media path. The default Google STUN server helps discover network addresses but cannot relay traffic. Codespaces, restrictive NAT or blocked UDP may require TURN. Set TURN_URL (for example `turns:relay.example.org:443?transport=tcp`), TURN_USERNAME and TURN_PASSWORD through Codespaces secrets or environment variables, then restart Streamlit. Use your provider's real endpoint and short-lived credentials. The browser receives these credentials. Never commit them. If the network blocks the relay too, try running locally.

## Storage and privacy

Run one app process from the repo root. The existing local Qdrant faces collection in student_db/ stores 512-dimensional embeddings and identity details. Cosine scores above 0.5 count as matches. The app appends to attendance_log.csv, creating it on the first match. Both paths are ignored by Git. A fresh clone has no registrations. Back up both privately before deleting a Codespace. Do not run the legacy test_db.py against real records.

Use only with consent and appropriate access controls. The app has no built-in authentication or liveness check. Keep the port private, protect backups and review recognition errors. The app does not save raw video. Check model usage terms before deployment.


## Student and subject management

1. Open Subject Management and create a code and display name. Match historical codes exactly. Rename or archive under Edit subject. The code stays fixed so it continues to link to check-ins.
2. In Registered Students, search by name or ID and select a registration. Edit the name or select multiple subjects and save. Older registrations appear as unassigned until enrolled. To update a portrait, use Register Student with the same ID. Leaving the subject list blank there preserves previous assignments.
3. Select a subject and date to review the current roster against that day's attendance. Absent means no check-in recorded, including before class or on days without a session. The full CSV includes all enrolled students even when a status filter is active. Historical enrollment snapshots are not stored. Live recognition still records registered visitors separately from enrollment, so the dashboard can include extra check-ins.
4. Deleting a registration removes its face and assignments after confirmation. Historical CSV entries remain. Never reuse a student ID for a different person.

Back up subjects.json, student_db/ and attendance_log.csv together. They stay local on each server. A Codespace and a local copy do not synchronize. If recognition fails, check Registered Students on the same server, verify that the registration confirmation appeared, and try a new well-lit portrait. Check that the running interpreter imports insightface and onnxruntime. ROLLCALL_MODELS may point to a directory containing models/buffalo_l with det_10g.onnx and w600k_r50.onnx.

## Hosted deployment

Run cloud.py with Python 3.11 and Streamlit 1.50 or newer for the public demo. Visitors see fictional students and a separate in-memory workspace per browser session. Reset demo clears that workspace. No staff password is required. Use only test data. Camera frames are processed on the server. The sample students have no face templates.

Keep app.py local or behind private authentication. It uses the persistent student database and attendance log and must not be published directly.
