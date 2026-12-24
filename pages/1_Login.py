"""Login page (FR-08, FR-09)."""
import streamlit as st

from src.auth import auth_service
from src.ui import components as ui
from src.ui import session
from src.ui.sign_in import intro

session.require_app()

left, right = st.columns([1.1, 1], gap="large", vertical_alignment="center")
with left:
    intro()
with right:
    ui.page_title("Log in")
    notice = session.pop_notice()
    if notice:
        st.info(notice)
    with st.form("login"):
        email = st.text_input("Email", autocomplete="email")
        password = st.text_input("Password", type="password", autocomplete="current-password")
        submitted = st.form_submit_button("Log in", type="primary", width="stretch")
    if submitted:
        with session.handle_errors():
            token, user = auth_service.login(email, password)
            session.start(token)
            session.flash(f"Logged in as {user.name}.")
            st.rerun()
    st.page_link("pages/2_Register.py", label="Create an account", icon=":material/person_add:")
