import pandas as pd
import streamlit as st

from attendance import now
from subjects import daily_report


def done(message):
    st.session_state.notice = message
    st.rerun()


def directory(navigate, visitor=None):
    if visitor is None:
        from db_utils import students, change_registration
        from subjects import catalog
    else:
        students, change_registration, catalog = visitor.students, visitor.change_registration, visitor.catalog
    people = students()
    items = catalog()
    left, right = st.columns([3, 1])
    left.subheader(f"Student directory · {len(people)}")
    right.button("Register student", on_click=navigate, args=("Register Student",), type="primary")
    if not people:
        st.info("No faces are saved in this database. Register a student on this server first.")
        return
    a, b = st.columns([2, 1])
    term = a.text_input("Find a student", placeholder="Name or student ID").strip().casefold()
    subject = b.selectbox("Enrolled in", list(items), index=None, placeholder="All subjects")
    matches = {sid: data for sid, data in people.items()
               if (term in sid.casefold() or term in data[0].casefold())
               and (not subject or subject in data[1])}
    if not matches:
        st.info("No students match those filters.")
        return
    st.dataframe(pd.DataFrame([[sid, name, ", ".join(codes) or "Unassigned"]
                               for sid, (name, codes) in matches.items()],
                              columns=["Student ID", "Name", "Subjects"]),
                 hide_index=True, use_container_width=True)
    sid = st.selectbox("Manage registration", list(matches), index=None,
                       format_func=lambda k: f"{matches[k][0]} · {k}", placeholder="Select a student")
    if sid is None:
        return
    name, codes = matches[sid]
    with st.form(f"student-{sid}"):
        updated = st.text_input("Full name", name)
        choices = sorted(set(codes) | {k for k, v in items.items() if not v["archived"]})
        enrolled = st.multiselect("Subjects", choices, default=codes)
        st.caption("Student ID stays fixed to preserve attendance history. Create subjects in Subject Management.")
        if st.form_submit_button("Save changes", type="primary"):
            change_registration(sid, updated, enrolled, matches[sid])
            done("Registration updated.")
    with st.expander("Delete registration"):
        st.warning("This permanently removes the saved face and enrollments. Historical check-ins remain.")
        confirmed = st.checkbox(f"Delete {name} ({sid})", key=f"confirm-{sid}")
        if st.button("Delete permanently", disabled=not confirmed, key=f"delete-{sid}"):
            change_registration(sid, name, codes, matches[sid], delete=True)
            done("Registration deleted.")


def management(navigate, logs, visitor=None):
    if visitor is None:
        from db_utils import students
        from subjects import catalog, save_subject
    else:
        students, catalog, save_subject = visitor.students, visitor.catalog, visitor.save_subject
    items = catalog()
    with st.expander("Create subject", expanded=not items):
        with st.form("new_subject", clear_on_submit=True):
            a, b = st.columns(2)
            code = a.text_input("Subject code", placeholder="CS-101")
            title = b.text_input("Subject name", placeholder="Computer Networks")
            if st.form_submit_button("Create subject", type="primary"):
                save_subject(code, title, create=True)
                st.session_state.chosen_code = code.strip()
                done("Subject created. Assign students from Registered Students.")
    if not items:
        st.info("Use the same subject code as existing check-ins to include them in reports.")
        return
    a, b = st.columns([2, 1])
    code = a.selectbox("Subject", list(items), key="chosen_code",
                       format_func=lambda k: f"{k} · {items[k]['title']}" +
                       (" (archived)" if items[k]["archived"] else ""))
    day = b.date_input("Attendance date", max_value=now().date(), value=now().date()).isoformat()
    item = items[code]
    with st.expander("Edit subject"):
        with st.form(f"edit-{code}"):
            title = st.text_input("Display name", item["title"])
            archived = st.checkbox("Archive subject", item["archived"])
            st.caption("Archived subjects retain their rosters and reports. Uncheck to restore.")
            if st.form_submit_button("Save subject"):
                save_subject(code, title, archived)
                done("Subject updated.")
    rows = daily_report(code, day, students(), logs)
    present = int((rows.Status == "Present").sum())
    a, b, c = st.columns(3)
    a.metric("Enrolled", len(rows))
    b.metric("Present", present)
    c.metric("Absent", len(rows) - present)
    st.caption("Uses the current roster. Absent means no check-in on the selected date, even if class has not started.")
    outside = {r["Student ID"] for r in logs if r["Date"] == day and r["Subject"] == code} - set(rows["Student ID"])
    if outside:
        st.info(f"{len(outside)} student(s) checked in outside the current roster. See Dashboard for the full log.")
    st.button("Manage enrollments", on_click=navigate, args=("Registered Students",))
    if rows.empty:
        st.info("No students enrolled yet. Select a registration and add this subject.")
        return
    view = st.radio("Show", ["All", "Present", "Absent"], horizontal=True)
    shown = rows if view == "All" else rows[rows.Status == view]
    st.dataframe(shown[["Student ID", "Name", "Status", "Time"]], hide_index=True, use_container_width=True)
    st.download_button("Download full roster CSV", rows.to_csv(index=False).encode("utf-8-sig"),
                       f"{code}-{day}.csv", "text/csv", type="primary")
