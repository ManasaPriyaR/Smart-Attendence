"""Public deployment. Each visitor gets a separate, in-memory workspace."""
import streamlit as st
from visitor import Visitor

st.set_page_config(page_title="Rollcall · Smart Campus", layout="wide")
if "visitor" not in st.session_state:
    st.session_state.visitor = Visitor()

st.navigation([st.Page("app.py", title="Rollcall")], position="hidden").run()
