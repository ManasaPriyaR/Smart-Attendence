import logging
import pandas as pd
import streamlit as st

from attendance import FIELDS, now, records
from subjects import catalog

st.set_page_config(page_title="Rollcall · Smart Campus", page_icon="🎓", layout="wide")
st.markdown("""
<style>
.block-container {padding-top:4.5rem;max-width:1320px}
.banner {background:radial-gradient(circle at 90% 145%,#178779 0 17%,transparent 17.2%),
radial-gradient(circle at 90% 145%,#115761 0 29%,transparent 29.2%),#102f46;
color:white;padding:26px 32px;border-radius:18px;margin-bottom:8px}
.banner small {letter-spacing:2px;color:#9debd7;font-weight:700}
.banner h1 {color:white;font-size:clamp(26px,4vw,38px);padding:8px 0}
[data-testid="stMetric"] {background:white;border:1px solid #dce5eb;border-radius:14px;
padding:16px 20px;box-shadow:0 3px 12px #14385906}
[data-testid="stMetricValue"] {color:#087865;font-weight:650}
</style>""", unsafe_allow_html=True)

visitor = st.session_state.get("visitor")
if visitor is not None:
    records = visitor.records
    catalog = visitor.catalog


def navigate(destination):
    st.session_state.workspace = destination


def clear_filters():
    for key in ("student_search", "subject_filter", "day_filter"):
        st.session_state.pop(key, None)


with st.sidebar:
    st.title("Rollcall")
    st.caption("SMART CAMPUS  /  CSE")
    st.divider()
    page = st.radio("Workspace", ["Dashboard", "Live Attendance", "Register Student",
                                    "Registered Students", "Subject Management"], key="workspace")
    st.divider()
    if visitor is not None:
        st.info("Public demo · Sample records and edits are private to this session.")
        st.button("Reset demo", on_click=st.session_state.clear)
    st.write(now().strftime("%A, %d %B %Y"))
    st.caption("Each student is counted once per subject per day.")

today = now().date().isoformat()
titles = {"Dashboard": "Attendance overview", "Live Attendance": "Live attendance",
          "Register Student": "Register a student", "Registered Students": "Registered students",
          "Subject Management": "Subject management"}
st.markdown(f'<div class="banner"><small>COMPUTER SCIENCE & ENGINEERING</small>'
            f'<h1>{titles[page]}</h1></div>', unsafe_allow_html=True)


def report():
    try:
        return pd.DataFrame(records(), columns=FIELDS).sort_values(
            ["Date", "Time"], ascending=False, kind="stable")
    except (OSError, ValueError) as exc:
        st.error(f"Could not read attendance_log.csv. {exc}")
        st.stop()


if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))

if page in ("Registered Students", "Subject Management"):
    try:
        from roster_ui import directory, management
        if page == "Registered Students":
            directory(navigate, visitor)
        else:
            management(navigate, records(), visitor)
    except ValueError as exc:
        st.error(str(exc))
    except Exception:
        logging.exception("Directory unavailable")
        st.error("Cannot open the student database. Check that only one server is using student_db.")
elif page == "Dashboard":
    df = report()
    daily = df[df.Date == today]
    a, b, c = st.columns(3)
    a.metric("Students present today", daily["Student ID"].nunique())
    b.metric("Subjects today", daily.Subject.nunique())
    c.metric("All check-ins", len(df))
    st.write("")
    live, enroll, refresh = st.columns([2, 2, 1])
    live.button("Take attendance", icon=":material/videocam:", type="primary",
                on_click=navigate, args=("Live Attendance",), use_container_width=True)
    enroll.button("Register student", icon=":material/person_add:", on_click=navigate,
                  args=("Register Student",), use_container_width=True)
    refresh.button("Refresh", icon=":material/refresh:", use_container_width=True)
    st.divider()
    st.subheader("Attendance history")
    if df.empty:
        st.info("No check-ins yet. Register your first student, then choose Take attendance.")
    else:
        a, b, c = st.columns([2, 1, 1])
        query = a.text_input("Find a student", placeholder="Name or student ID", key="student_search").strip()
        subject = b.selectbox("Subject", sorted(df.Subject.unique()), index=None,
                              placeholder="All subjects", key="subject_filter")
        date = c.selectbox("Date", df.Date.unique(), index=None, placeholder="All dates", key="day_filter")
        if subject or date or query:
            st.button("Clear filters", on_click=clear_filters)
        if subject:
            df = df[df.Subject == subject]
        if date:
            df = df[df.Date == date]
        if query:
            df = df[df.Name.str.contains(query, case=False, regex=False) |
                    df["Student ID"].str.contains(query, case=False, regex=False)]
        st.caption(f"{len(df)} check-ins · Most recent first")
        if df.empty:
            st.info("No matches. Clear a filter or try another name.")
        else:
            st.dataframe(df, hide_index=True, use_container_width=True)
            st.download_button("Download filtered CSV", df.to_csv(index=False),
                               "attendance.csv", "text/csv", type="primary")

elif page == "Register Student":
    a, b = st.columns(2)
    with a:
        st.subheader("Student details")
        name = st.text_input("Full name").strip()
        sid = st.text_input("Student ID", placeholder="ENG23DS0099").strip()
        items = catalog()
        assigned = st.multiselect("Assign subjects", [k for k, v in items.items() if not v["archived"]])
        st.caption("Leave empty to keep existing enrollments. Manage them later in Registered Students.")
        st.caption("Using an existing ID replaces its registration. Obtain consent before capture.")
    with b:
        if visitor is not None:
            st.info("Use a nickname and a test ID. Only capture yourself. The server processes your photo and keeps the face template in this session. Reset the demo to clear it.")
        photo = st.camera_input("Portrait · one face, facing the camera")
    if a.button("Save registration", type="primary", disabled=not (name and sid and photo)):
        import cv2
        import numpy as np
        from camera import register
        try:
            with st.spinner("Checking portrait and saving face data…"):
                image = cv2.imdecode(np.frombuffer(photo.getvalue(), np.uint8), cv2.IMREAD_COLOR)
                if register(image, sid, name, assigned or None, visitor):
                    st.success(f"Saved and verified {name} ({sid}).")
                    st.button("View registered students", on_click=navigate, args=("Registered Students",))
                else:
                    st.warning("Retake the photo with exactly one face in view.")
        except ImportError as exc:
            st.error(f"Face recognition is unavailable. Check the Python installation. {exc}")
        except Exception:
            logging.exception("Registration failed")
            st.error("Registration failed. Check the model download and database access.")

else:
    from streamlit_webrtc import webrtc_streamer, WebRtcMode
    from camera import Camera, ice_config

    video, panel = st.columns([1.7, 1])
    controls = video.container()
    with panel:
        st.subheader("Class details")
        items = catalog()
        if items:
            subject = st.selectbox("Subject code", [k for k, v in items.items() if not v["archived"]],
                                   index=None, placeholder="Select a subject")
            if subject:
                st.caption(items[subject]["title"])
        else:
            subject = st.text_input("Subject code", st.session_state.get("last_subject", ""),
                                    placeholder="e.g. CS-101").strip()
        st.caption("Stop the camera before switching classes.")
        with st.expander("Camera framing"):
            zoom = st.slider("Zoom", 1.0, 3.0, 1.0, 0.1)
            x = st.slider("Horizontal pan", -100, 100, 0, 5, disabled=zoom == 1)
            y = st.slider("Vertical pan", -100, 100, 0, 5, disabled=zoom == 1)
    if not subject:
        controls.info("Choose a subject code to enable the camera. Then select Start and allow camera access.")
        st.stop()
    if visitor is not None:
        people = visitor.faces
    else:
        from db_utils import students
        people = students()
    if not people:
        controls.warning("Sample students have no face data. Register yourself to try the camera." if visitor is not None else "Register a face before starting.")
        controls.button("Register student", on_click=navigate, args=("Register Student",))
        st.stop()
    panel.caption(f"{len(people)} registered face(s) available")
    st.session_state.last_subject = subject
    settings = (subject, zoom, x, y)
    if st.session_state.get("active_settings") != settings or "processor" not in st.session_state:
        st.session_state.active_settings = settings
        st.session_state.processor = Camera(*settings, visitor=visitor)
    processor = st.session_state.processor
    with controls:
        st.subheader(f"Camera · {settings[0]}")
        st.caption("Select Start and allow camera access. Video is processed on the server. Audio is off.")
        try:
            config = ice_config()
        except KeyError:
            st.error("Set TURN_USERNAME and TURN_PASSWORD alongside TURN_URL.")
            st.stop()
        ctx = webrtc_streamer(key=f"classroom-{subject}", mode=WebRtcMode.SENDRECV,
                              rtc_configuration=config, video_frame_callback=processor,
                              media_stream_constraints={"video": {"width": {"ideal": 640},
                                  "height": {"ideal": 480}, "frameRate": {"ideal": 15}},
                                  "audio": False}, async_processing=True)
        if not ctx.state.playing and processor.error:
            st.session_state.processor = Camera(*settings, visitor=visitor)
        if ctx.state.playing:
            st.success("Camera connected · Green indicates a match. Orange indicates an unknown face.")
        else:
            st.caption("Camera off")
        with st.expander("Camera not connecting?"):
            st.write("Open the app in a separate HTTPS tab or on localhost. Allow the camera in site settings and close other apps using it. If Start keeps spinning, the network may need a TURN relay.")

    @st.fragment(run_every=2 if ctx.state.playing else None)
    def recent():
        if processor.error:
            st.error(processor.error)
        elif ctx.state.playing:
            st.caption(processor.status)
        rows = report()
        rows = rows[(rows.Date == now().date().isoformat()) & (rows.Subject == settings[0])]
        st.subheader(f"Present today · {len(rows)}")
        if not rows.empty:
            st.dataframe(rows[["Name", "Time"]], hide_index=True, use_container_width=True)
        else:
            st.caption("Recognized students will appear here.")

    with panel:
        recent()
