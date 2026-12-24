"""FR-10 and FR-11: the Streamlit pages, navigation, logout and architecture rules."""
import re

import pytest
from streamlit.testing.v1 import AppTest

from src.auth import auth_service, jwt_service
from src.config import BASE_DIR
from src.database import seed
from src.ui import session

PAGES = sorted((BASE_DIR / "pages").glob("*.py"))


def open_app(token=None) -> AppTest:
    app = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=30)
    if token:
        app.session_state[session.TOKEN] = token
    return app.run()


def headings(app) -> str:
    return " ".join(h.proto.body for h in app.get("html"))


def button(app, label):
    return next(b for b in app.button if b.label == label)


@pytest.fixture
def demo_token():
    seed.seed()
    return auth_service.login("demo1@test.com", "Demo1234")[0]


def test_login_form_stores_a_valid_token(demo_token):
    app = open_app()
    app.text_input[0].input("demo1@test.com")
    app.text_input[1].input("Demo1234")
    button(app, "Log in").click().run()
    token = app.session_state[session.TOKEN]
    assert auth_service.get_current_user(token).email == "demo1@test.com"
    assert "<h1>Welcome, Ayesha Khan</h1>" in headings(open_app(token))


def _logout_script():
    """What the Log out button in app.py does."""
    import streamlit as st

    from src.ui import session as ui_session

    if st.button("Log out"):
        ui_session.clear("You are logged out.")
        st.rerun()
    st.text(ui_session.pop_notice() or "")


def test_logout_clears_the_whole_session():
    app = AppTest.from_function(_logout_script)
    app.session_state[session.TOKEN] = "a-token"
    app.session_state["something_personal"] = "x"
    app.run()
    button(app, "Log out").click().run()
    assert session.TOKEN not in app.session_state
    assert "something_personal" not in app.session_state
    assert app.text[0].value == "You are logged out."


def test_wrong_password_shows_an_error(demo_token):
    app = open_app()
    app.text_input[0].input("demo1@test.com")
    app.text_input[1].input("Wrong1234")
    button(app, "Log in").click().run()
    assert app.error[0].value == "The email or password is not correct."
    assert session.TOKEN not in app.session_state


@pytest.mark.parametrize("page, title", list(zip(
    [p.name for p in PAGES[2:]],
    ["Welcome, Ayesha Khan", "Tasks", "Courses", "Schedule", "Workload", "Analytics"])))
def test_student_pages_open_without_errors(demo_token, page, title):
    app = open_app(demo_token)
    app.switch_page(f"pages/{page}").run()
    assert not app.exception and not app.error
    assert f"<h1>{title}</h1>" in headings(app)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_every_page_checks_that_app_py_opened_it_before_anything_else(page):
    code = page.read_text(encoding="utf-8")
    first = re.split(r"\n(?!from |import |\n)", code.split('"""', 2)[2])[1].splitlines()[0]
    assert first == "session.require_app()"


@pytest.mark.parametrize("page", [p.name for p in PAGES[2:]])
def test_student_pages_do_not_exist_without_a_token(page):
    app = open_app()
    with pytest.raises(ValueError):
        app.switch_page(f"pages/{page}")


def test_expired_token_returns_to_the_login_page(demo_token):
    from datetime import datetime, timedelta, timezone
    user = auth_service.get_current_user(demo_token)
    old = jwt_service.create_token(user.id, user.role, datetime.now(timezone.utc) - timedelta(hours=2))
    app = open_app(old)
    assert "Your session has expired. Please log in again." in [i.value for i in app.info]
    assert session.TOKEN not in app.session_state


def test_the_eight_required_pages_exist():
    assert [p.name for p in PAGES] == [
        "1_Login.py", "2_Register.py", "3_Dashboard.py", "4_Tasks.py", "5_Courses.py",
        "6_Schedule.py", "7_Workload.py", "8_Analytics.py"]


def test_pages_contain_no_sql_and_do_not_reach_the_database():
    files = [BASE_DIR / "app.py", *PAGES, *(BASE_DIR / "src" / "ui").glob("*.py")]
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "sqlite3" not in text and "src.repositories" not in text, path.name
        assert not re.search(r"\b(SELECT|INSERT INTO|UPDATE|DELETE FROM)\b", text), path.name
