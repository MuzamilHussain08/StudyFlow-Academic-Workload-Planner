"""Task management: CRUD (FR-01), priority (FR-02) and prerequisites (FR-06)."""
from datetime import date, timedelta

import streamlit as st

from src.config import EFFORT_MAX_HOURS, PENDING, TASK_STATUSES
from src.services import course_service, dependency_service, task_service
from src.services.priority_service import PRIORITY_LEVELS, explain_priority
from src.ui import components as ui
from src.ui import session
from src.utils import is_open

session.require_app()

PAGE_SIZE = 10
token = session.token()


def task_form(task: dict | None) -> None:
    """The form used for both adding and editing."""
    courses = course_service.list_courses(token)
    others = [t for t in task_service.list_tasks(token) if not task or t["id"] != task["id"]]
    names = {t["id"]: f"{t['title']} ({t['course_code']}, {t['status'].lower()})" for t in others}
    current = dependency_service.get_prerequisites(token, task["id"]) if task else []
    course_ids = [c["id"] for c in courses]

    with st.form("task_form", border=False):
        title = st.text_input("Title", value=task["title"] if task else "", max_chars=150,
                              placeholder="For example: Assignment 2, normalization")
        a, b = st.columns(2)
        course_id = a.selectbox(
            "Course", course_ids, index=course_ids.index(task["course_id"]) if task else 0,
            format_func={c["id"]: f"{c['code']} {c['name']}" for c in courses}.get)
        deadline = b.date_input(
            "Deadline", format="DD/MM/YYYY",
            value=date.fromisoformat(task["deadline"]) if task else date.today() + timedelta(days=7))
        importance = st.slider("Importance (1 is low, 5 is high)", 1, 5,
                               task["importance"] if task else 3)
        a, b, c = st.columns(3)
        effort = a.number_input("Estimated effort (hours)", 0.0, EFFORT_MAX_HOURS,
                                float(task["effort_hours"]) if task else 2.0, 0.5)
        spent = b.number_input("Hours already spent", 0.0, EFFORT_MAX_HOURS,
                               float(task["hours_spent"]) if task else 0.0, 0.5)
        status = c.selectbox("Status", TASK_STATUSES,
                             index=TASK_STATUSES.index(task["status"] if task else PENDING))
        prerequisites = st.multiselect(
            "Prerequisites (tasks that must be completed first)", list(names),
            default=[p["id"] for p in current], format_func=names.get)
        save = st.form_submit_button("Save changes" if task else "Add task", type="primary",
                                     width="stretch")
    if save:
        with session.handle_errors():
            if task:
                saved = task_service.update_task(
                    token, task["id"], prerequisite_ids=prerequisites, title=title,
                    course_id=course_id, deadline=deadline, importance=importance,
                    effort_hours=effort, hours_spent=spent, status=status)
            else:
                saved = task_service.create_task(token, course_id, title, deadline, importance,
                                                 effort, status, spent, prerequisites)
            session.flash(f"Task {'saved' if task else 'added'}. Priority "
                          f"{saved['priority_score']:.0f}, {saved['priority_level'].lower()}.")
            st.rerun()


@st.dialog("Add task", width="medium")
def add_dialog() -> None:
    with session.handle_errors():
        task_form(None)


@st.dialog("Edit task", width="medium")
def edit_dialog(task_id: int) -> None:
    with session.handle_errors():
        task = task_service.get_task(token, task_id)
        task_form(task)
        points = explain_priority(task)
        st.caption(f"Priority {task['priority_score']:g} = "
                   + " + ".join(f"{value:g} for {name.lower()}" for name, value in points.items()))


@st.dialog("Delete task")
def delete_dialog(task_id: int) -> None:
    with session.handle_errors():
        task = task_service.get_task(token, task_id)
        st.write(f"Delete **{ui.md(task['title'])}**? This cannot be undone.")
        needed_by = dependency_service.get_dependents(token, task_id)
        if needed_by:
            st.warning("These tasks will no longer have it as a prerequisite: "
                       + ui.md(", ".join(t["title"] for t in needed_by)))
        if st.button("Delete task", type="primary"):
            task_service.delete_task(token, task_id)
            session.flash("Task deleted.")
            st.rerun()


def show_list(tasks: list[dict], courses: list[dict]) -> None:
    a, b, c = st.columns([2, 1.4, 1])
    text = a.text_input("Search", placeholder="Title or course", icon=":material/search:")
    course = b.selectbox("Course", [None, *courses],
                         format_func=lambda x: f"{x['code']} {x['name']}" if x else "All courses")
    status = c.selectbox("Status", [None, *TASK_STATUSES], format_func=lambda x: x or "All statuses")
    a, b, c = st.columns(3)
    level = a.selectbox("Priority", [None, *(name for _, name in PRIORITY_LEVELS)],
                        format_func=lambda x: x or "All levels")
    due = b.selectbox("Deadline", task_service.DUE_FILTERS)
    sort_by = c.selectbox("Sort by", task_service.SORT_OPTIONS)

    found = task_service.filter_tasks(tasks, text, course["id"] if course else None, status, level,
                                      due, sort_by)
    if not found:
        st.info("No task matches these filters." if tasks else "Add your first task to get started.")
        return
    pages = (len(found) - 1) // PAGE_SIZE + 1
    a, b = st.columns([3, 1], vertical_alignment="bottom")
    number = b.number_input(f"Page (of {pages})", 1, pages, 1) if pages > 1 else 1
    first = (number - 1) * PAGE_SIZE
    shown = found[first:first + PAGE_SIZE]
    a.write(f"Showing {first + 1} to {first + len(shown)} of {len(found)} tasks")

    by_id = {t["id"]: t for t in tasks}
    links = dependency_service.get_prerequisite_map(token)
    for t in shown:
        waiting = [by_id[p]["title"] for p in links.get(t["id"], []) if is_open(by_id[p])]
        with st.container(key=f"task_{t['id']}"):
            info, done, edit, delete = st.columns([8, 1.5, 1.1, .6], vertical_alignment="center")
            with info:
                ui.html(ui.task_summary(t, waiting))
            if is_open(t) and done.button("Complete", key=f"done_{t['id']}", width="stretch"):
                with session.handle_errors():
                    task_service.complete_task(token, t["id"])
                    session.flash("Task completed.")
                    st.rerun()
            if edit.button("Edit", key=f"edit_{t['id']}", width="stretch"):
                edit_dialog(t["id"])
            if delete.button("", key=f"delete_{t['id']}", icon=":material/delete:",
                             help=f"Delete {t['title']}", width="stretch"):
                delete_dialog(t["id"])


def show_dependencies(tasks: list[dict], courses: list[dict]) -> None:
    links = dependency_service.get_prerequisite_map(token)
    by_id = {t["id"]: t for t in tasks}
    if not links:
        st.info("No task has prerequisites yet. Choose them when you add or edit a task.")
        return
    course = st.selectbox("Course to show", courses, format_func=lambda x: f"{x['code']} {x['name']}")
    linked = {i for task, needs in links.items() for i in (task, *needs)
              if by_id[task]["course_id"] == course["id"]}
    if not linked:
        st.info("No task in this course has prerequisites.")
        return
    ui.note("An arrow points from a prerequisite to the task that needs it. Green is completed, "
            "blue is in progress, white is pending.")
    colours = {"Completed": "#D5EEE5", "In-Progress": "#DCE8F6", "Pending": "#FFFFFF"}
    lines = ['digraph { rankdir=LR; bgcolor="transparent"; node [shape=box, style="rounded,filled", '
             'color="#9FB0C4", fontname="Segoe UI", fontsize=11]; edge [color="#56657B"];']
    lines += [f'{i} [label="{ui.dot(by_id[i]["title"])}", fillcolor="{colours[by_id[i]["status"]]}"];'
              for i in sorted(linked)]
    lines += [f"{p} -> {task};" for task, needs in links.items() for p in needs
              if task in linked and p in linked]
    st.graphviz_chart("\n".join(lines) + "}", width="stretch")
    rows = [{"Task": by_id[i]["title"], "Status": by_id[i]["status"],
             "Needs first": ", ".join(by_id[p]["title"] for p in links[i]),
             "Can be completed": "Already completed" if not is_open(by_id[i]) else
             "No, waiting" if any(is_open(by_id[p]) for p in links[i]) else "Yes"}
            for i in sorted(linked) if i in links]
    st.dataframe(rows, hide_index=True, width="stretch")


with session.handle_errors():
    head, action = st.columns([4, 1], vertical_alignment="center")
    with head:
        ui.page_title("Tasks", "Ordered by priority: 50% urgency, 35% importance and 15% effort, "
                               "on a scale of 0 to 100.")
    courses = course_service.list_courses(token)
    if not courses:
        st.info("Every task belongs to a course. Add a course first.")
        st.page_link("pages/5_Courses.py", label="Add a course", icon=":material/menu_book:")
        st.stop()
    if action.button("Add task", type="primary", icon=":material/add:", width="stretch"):
        add_dialog()
    all_tasks = task_service.list_tasks(token)
    list_tab, link_tab = st.tabs(["Task list", "Prerequisites"])
    with list_tab:
        show_list(all_tasks, courses)
    with link_tab:
        show_dependencies(all_tasks, courses)
