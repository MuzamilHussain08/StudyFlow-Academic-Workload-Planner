"""Registration page (FR-08)."""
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
    ui.page_title("Create your account")
    with st.form("register"):
        name = st.text_input("Full name", autocomplete="name", max_chars=60)
        email = st.text_input("Email", autocomplete="email")
        password = st.text_input("Password", type="password", autocomplete="new-password",
                                 help="At least 8 characters, with a letter and a number.")
        confirm = st.text_input("Repeat password", type="password", autocomplete="new-password")
        submitted = st.form_submit_button("Create account", type="primary", width="stretch")
    if submitted:
        with session.handle_errors():
            user = auth_service.register(name, email, password, confirm)
            session.clear(f"Account created for {user.email}. Log in to start planning.")
            st.switch_page("pages/1_Login.py")
    st.page_link("pages/1_Login.py", label="I already have an account", icon=":material/login:")
