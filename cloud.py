"""Hosted entry point. Local development continues to use app.py."""
import hmac
import os

import streamlit as st

st.set_page_config(page_title="Rollcall | Staff access", layout="wide")
password = os.getenv("ROLLCALL_PASSWORD")
if not password:
    try:
        password = st.secrets.get("ROLLCALL_PASSWORD")
    except FileNotFoundError:
        password = None

if not password or len(password) < 16:
    st.error("Staff access is locked. Configure ROLLCALL_PASSWORD with at least 16 characters in hosting secrets.")
    st.stop()


def sign_in():
    supplied = st.session_state.pop("staff_key", "")
    st.session_state.authorized = hmac.compare_digest(supplied.encode(), password.encode())


if not st.session_state.get("authorized"):
    st.title("Rollcall")
    st.subheader("Staff sign-in")
    with st.form("staff_login", clear_on_submit=True):
        st.text_input("Staff password", type="password", key="staff_key")
        st.form_submit_button("Sign in", type="primary", on_click=sign_in)
    if st.session_state.get("authorized") is False:
        st.error("Incorrect password.")
    st.stop()

if st.sidebar.button("Sign out"):
    st.session_state.clear()
    st.rerun()

st.navigation([st.Page("app.py", title="Rollcall")], position="hidden").run()
