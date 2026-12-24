"""Student dashboard (FR-10): what to do next and how full the coming days are."""
from datetime import date, timedelta

import streamlit as st

from src.services import analytics_service, task_service, workload_service
from src.ui import components as ui
from src.ui import session
from src.utils import fmt_hours, is_open

session.require_app()

token, today = session.token(), date.today()

with session.handle_errors():
    user = session.current_user()
    stats = analytics_service.get_analytics(token)
    tasks = task_service.list_tasks(token)
    ahead = workload_service.get_workload(token, today, today + timedelta(days=13))
    day = ahead.days[0]

    ui.page_title(f"Welcome, {user.name}", f"{today:%A}, {today.day} {today:%B %Y}")

    if not stats.by_course:
        st.info("Start by adding a course. Then add its tasks and your study hours.")
        st.page_link("pages/5_Courses.py", label="Add a course", icon=":material/menu_book:")
        st.stop()

    ui.figures([
        ("Courses", len(stats.by_course)),
        ("Tasks", stats.total),
        ("Completed", stats.completed),
        ("Pending", stats.pending, f"and {stats.in_progress} in progress"),
        ("Overdue", len(stats.overdue), "", "bad" if stats.overdue else ""),
        ("Completion", f"{stats.completion_pct:g}%"),
        ("Planned today", fmt_hours(day.planned), f"{fmt_hours(day.available)} available",
         "bad" if day.level == workload_service.OVERLOADED else ""),
    ])

    with st.container(key="panel_load"):
        ui.heading("The next 14 days")
        ui.load_strip(ahead)
        over = len(ahead.overloaded_days)
        if over:
            st.page_link("pages/7_Workload.py", icon=":material/warning:",
                         label=f"{over} overloaded day{'s' if over != 1 else ''}: see the conflicts "
                               "and what to do")

    open_tasks = [t for t in tasks if is_open(t)]
    left, right = st.columns([1.25, 1], gap="medium")
    with left, st.container(key="panel_priority"):
        ui.heading("Highest priority")
        if open_tasks:
            ui.html("".join(f'<div class="sf-item"><div>{ui.task_summary(t)}</div></div>'
                            for t in open_tasks[:6]))
            st.page_link("pages/4_Tasks.py", label="See all tasks", icon=":material/checklist:")
        else:
            st.write("No open tasks. Add one on the Tasks page.")
    with right:
        with st.container(key="panel_deadlines"):
            ui.heading("Upcoming deadlines")
            upcoming = sorted((t for t in open_tasks if t["deadline"] >= today.isoformat()),
                              key=lambda t: t["deadline"])[:5]
            if upcoming:
                ui.html("".join(
                    f'<div class="sf-item"><div><strong>{ui.escape(t["title"])}</strong>'
                    f'<small>{ui.escape(t["course_code"])}, {ui.due_text(t)[0].replace("D", "d", 1)}</small>'
                    f"</div>{ui.badge(t['priority_level'], ui.LEVEL_TONE[t['priority_level']])}</div>"
                    for t in upcoming))
            else:
                st.write("Nothing is due.")
        with st.container(key="panel_courses"):
            ui.heading("Course progress")
            ui.html(ui.progress_items(stats.by_course))
