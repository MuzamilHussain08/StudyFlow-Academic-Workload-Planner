"""Progress analytics (FR-07)."""
import streamlit as st

from src.services import analytics_service
from src.ui import charts
from src.ui import components as ui
from src.ui import session
from src.utils import fmt_hours

session.require_app()

token = session.token()

with session.handle_errors():
    ui.page_title("Analytics", "Calculated from your tasks each time you open this page.")
    data = analytics_service.get_analytics(token)
    if not data.total:
        st.info("Add some tasks to see your progress.")
        st.stop()
    ui.figures([
        ("Total tasks", data.total),
        ("Completed", data.completed),
        ("In progress", data.in_progress),
        ("Pending", data.pending),
        ("Overdue", len(data.overdue), "", "bad" if data.overdue else ""),
        ("Work left", fmt_hours(data.remaining_hours)),
        ("Completion", f"{data.completion_pct:g}%"),
    ])
    left, right = st.columns(2, gap="medium")
    with left, st.container(key="panel_status"):
        ui.heading("Tasks by status")
        charts.status_distribution(data.by_status, "status")
    with right, st.container(key="panel_weekly"):
        ui.heading("Planned work for each week")
        charts.weekly(data.weekly, "weekly")
    left, right = st.columns(2, gap="medium")
    with left, st.container(key="panel_progress"):
        ui.heading("Completed and open tasks by course")
        charts.course_tasks(data.by_course, "courses")
    with right, st.container(key="panel_hours"):
        ui.heading("Work left by course")
        charts.course_hours(data.by_course, "hours")

    ui.heading("Course figures")
    st.dataframe([{"Course": f"{c['code']} {c['name']}", "Tasks": c["total"],
                   "Completed": c["completed"], "Overdue": c["overdue"],
                   "Work left (h)": c["remaining_hours"], "Completion": c["completion_pct"]}
                  for c in data.by_course], hide_index=True, width="stretch",
                 column_config={"Completion": st.column_config.ProgressColumn(
                     min_value=0, max_value=100, format="%.0f%%")})
    ui.heading("Overdue tasks")
    if data.overdue:
        st.dataframe([{"Task": t["title"], "Course": t["course_code"], "Deadline": t["deadline"],
                       "Status": t["status"], "Hours left": t["effort_hours"] - t["hours_spent"]}
                      for t in data.overdue], hide_index=True, width="stretch")
    else:
        st.write("Nothing is overdue.")
