"""StudyFlow: Academic Workload Planner.

Start with:  streamlit run app.py

This file only builds the frame: styling, navigation and logout. The token is
validated on every run. Without a valid token the only pages that exist are
Login and Register, so no other page can be opened, by link or by address.
"""
import streamlit as st

from src.config import BASE_DIR
from src.database.db import init_db
from src.ui import components as ui
from src.ui import session

st.set_page_config(page_title="StudyFlow", page_icon=str(BASE_DIR / "assets" / "icon.png"),
                   layout="wide")
init_db()
ui.load_styles()

user = session.current_user()
st.session_state[session.FRAME] = True

if user is None:
    page = st.navigation([
        st.Page("pages/1_Login.py", title="Log in", default=True),
        st.Page("pages/2_Register.py", title="Create account"),
    ], position="hidden")
else:
    st.logo(BASE_DIR / "assets" / "logo.png", size="large")
    page = st.navigation({
        "": [
            st.Page("pages/3_Dashboard.py", title="Dashboard", icon=":material/dashboard:",
                    default=True),
            st.Page("pages/4_Tasks.py", title="Tasks", icon=":material/checklist:"),
            st.Page("pages/5_Courses.py", title="Courses", icon=":material/menu_book:"),
        ],
        "Plan": [
            st.Page("pages/6_Schedule.py", title="Schedule", icon=":material/calendar_month:"),
            st.Page("pages/7_Workload.py", title="Workload", icon=":material/bar_chart:"),
            st.Page("pages/8_Analytics.py", title="Analytics", icon=":material/insights:"),
        ],
    })
    with st.sidebar:
        ui.html(f'<div class="sf-user"><strong>{ui.escape(user.name)}</strong>'
                f"<small>{ui.escape(user.email)}</small>"
                f"<small>Signed in until {session.expires_at():%H:%M}</small></div>")
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            session.clear("You are logged out.")
            st.rerun()
    session.show_flash()

page.run()
