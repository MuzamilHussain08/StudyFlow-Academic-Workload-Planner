"""Streamlit session handling (FR-09, FR-11). No SQL and no business rules.

The JWT lives only in ``st.session_state``, on the server side of the browser
session. It is checked at the start of every page run and again inside every
service call. Personal data is never put in Streamlit's shared cache, so
clearing the session state removes everything that belongs to the user.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from typing import Iterator, Optional

import streamlit as st

from src.auth import auth_service, jwt_service
from src.auth.auth_service import CurrentUser
from src.exceptions import AppError, TokenError

TOKEN, NOTICE, FLASH, FRAME = "jwt", "sign_in_notice", "flash", "opened_by_app"


def start(token: str) -> None:
    clear()
    st.session_state[TOKEN] = token


def clear(notice: Optional[str] = None) -> None:
    """Remove the token and all other state of this session."""
    for key in list(st.session_state):
        del st.session_state[key]
    if notice:
        st.session_state[NOTICE] = notice


def require_app() -> None:
    """Send a page that was opened outside app.py back to app.py.

    Until app.py has run once, Streamlit serves the files in pages/ by address without it, so
    without the navigation and the token check. Every page calls this first.
    """
    if FRAME not in st.session_state:
        st.switch_page("app.py")


def token() -> Optional[str]:
    return st.session_state.get(TOKEN)


def current_user() -> Optional[CurrentUser]:
    """The signed-in user, or ``None``. A bad or expired token ends the session."""
    if token() is None:
        return None
    try:
        return auth_service.get_current_user(token())
    except TokenError as exc:
        clear(str(exc))
        return None


def expires_at() -> datetime:
    return datetime.fromtimestamp(jwt_service.decode_token(token())["exp"])


def pop_notice() -> Optional[str]:
    return st.session_state.pop(NOTICE, None)


@contextmanager
def handle_errors() -> Iterator[None]:
    """Show expected errors to the user; a token error sends them to the login page."""
    try:
        yield
    except TokenError as exc:
        clear(str(exc))
        st.rerun()
    except AppError as exc:
        st.error(str(exc), icon=":material/error:")


def flash(message: str) -> None:
    """Show a confirmation after the next rerun."""
    st.session_state[FLASH] = message


def show_flash() -> None:
    message = st.session_state.pop(FLASH, None)
    if message:
        st.toast(message, icon=":material/check_circle:")
