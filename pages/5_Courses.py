"""Course management: CRUD (FR-01)."""
import streamlit as st

from src.services import analytics_service, course_service
from src.ui import components as ui
from src.ui import session
from src.utils import fmt_hours

session.require_app()

token = session.token()


def course_form(course: dict | None) -> None:
    with st.form("course_form", border=False):
        name = st.text_input("Course name", value=course["name"] if course else "", max_chars=100)
        code = st.text_input("Course code", value=course["code"] if course else "", max_chars=20,
                             placeholder="For example: CSC3109")
        save = st.form_submit_button("Save changes" if course else "Add course", type="primary",
                                     width="stretch")
    if save:
        with session.handle_errors():
            if course:
                course_service.update_course(token, course["id"], name, code)
            else:
                course_service.create_course(token, name, code)
            session.flash("Course saved." if course else "Course added.")
            st.rerun()


@st.dialog("Add course")
def add_dialog() -> None:
    course_form(None)


@st.dialog("Edit course")
def edit_dialog(course_id: int) -> None:
    with session.handle_errors():
        course_form(course_service.get_course(token, course_id))


@st.dialog("Delete course")
def delete_dialog(course_id: int) -> None:
    with session.handle_errors():
        course = course_service.get_course(token, course_id)
        count = course["task_count"]
        st.write(f"Delete **{ui.md(course['name'])}**"
                 + (f" and its {count} task{'s' if count != 1 else ''}" if count else "")
                 + "? This cannot be undone.")
        if st.button("Delete course", type="primary"):
            course_service.delete_course(token, course_id)
            session.flash("Course deleted.")
            st.rerun()


with session.handle_errors():
    head, action = st.columns([4, 1], vertical_alignment="center")
    with head:
        ui.page_title("Courses", "Your courses this term and how far along each one is.")
    if action.button("Add course", type="primary", icon=":material/add:", width="stretch"):
        add_dialog()
    courses = analytics_service.get_analytics(token).by_course
    if not courses:
        st.info("You have no courses yet. Add one to start planning.")
    for start in range(0, len(courses), 3):
        for column, c in zip(st.columns(3), courses[start:start + 3]):
            with column, st.container(key=f"course_{c['id']}"):
                late = ui.badge(f"{c['overdue']} overdue", "bad") if c["overdue"] else ""
                ui.html(f'<div class="sf-course">{ui.badge(c["code"], "blue")} {late}'
                        f'<h3>{ui.escape(c["name"])}</h3>'
                        f'<div class="sf-bar"><i style="width:{c["completion_pct"]}%"></i></div>'
                        f'<div class="sf-note">{c["completed"]} of {c["total"]} tasks completed '
                        f'({c["completion_pct"]:.0f}%)<br>{fmt_hours(c["remaining_hours"])} of work '
                        "left</div>"
                        "</div>")
                a, b = st.columns(2)
                if a.button("Edit", key=f"edit_{c['id']}", width="stretch"):
                    edit_dialog(c["id"])
                if b.button("Delete", key=f"delete_{c['id']}", width="stretch"):
                    delete_dialog(c["id"])
