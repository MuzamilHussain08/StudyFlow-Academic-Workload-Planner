"""Workload analysis (FR-03), conflicts (FR-04) and study hours."""
from datetime import date, timedelta

import streamlit as st

from src.services import availability_service, conflict_service, workload_service
from src.ui import charts
from src.ui import components as ui
from src.ui import session
from src.utils import WEEKDAY_NAMES, fmt_day, fmt_hours, week_bounds

session.require_app()

token, today = session.token(), date.today()


def show_workload() -> None:
    a, b = st.columns([1, 1.4], vertical_alignment="bottom")
    span = a.segmented_control("Show", ["Day", "Week", "Date range"], default="Week", required=True)
    if span == "Date range":
        chosen = b.date_input("Dates", (today, today + timedelta(days=20)), format="DD/MM/YYYY")
        if len(chosen) != 2:
            st.info("Choose the last day of the range.")
            return
        start, end = chosen
    else:
        day = b.date_input("Day" if span == "Day" else "Any day in the week", today,
                           format="DD/MM/YYYY")
        start, end = (day, day) if span == "Day" else week_bounds(day)

    report = workload_service.get_workload(token, start, end)
    left = report.remaining_capacity
    ui.figures([
        ("Estimated work", fmt_hours(report.total_planned)),
        ("Study hours", fmt_hours(report.total_available)),
        ("Remaining capacity" if left >= 0 else "Over capacity by", fmt_hours(abs(left)), "",
         "bad" if left < 0 else "good"),
        ("Overloaded days", len(report.overloaded_days), "", "bad" if report.overloaded_days else ""),
        ("Approaching capacity", len(report.approaching_days)),
        ("Safe days", len(report.safe_days)),
    ])
    with st.container(key="panel_chart"):
        charts.workload(report, "workload_chart")
        ui.note("The hours left on each task are spread evenly from today to its deadline. Overdue "
                "work is counted today. Days before today are not planned.")
    st.dataframe([{"Day": fmt_day(d.day), "Level": d.level, "Planned (h)": d.planned,
                   "Study hours (h)": d.available, "Remaining capacity (h)": d.remaining_capacity,
                   "Open tasks due": d.due_count} for d in report.days],
                 hide_index=True, width="stretch")


def show_conflicts() -> None:
    conflicts = conflict_service.get_conflicts(token)
    if not conflicts:
        st.success("No conflicts found in your current plan.")
        return
    a, b = st.columns(2)
    kind = a.selectbox("Type", [None, *conflict_service.CONFLICT_TYPES],
                       format_func=lambda x: x or "All types")
    severity = b.selectbox("Severity", [None, *conflict_service.SEVERITIES],
                           format_func=lambda x: x or "All severities")
    shown = [c for c in conflicts if kind in (None, c.type) and severity in (None, c.severity)]
    st.write(f"{len(shown)} of {len(conflicts)} conflicts, most severe first")
    ui.html("".join(ui.conflict_card(c) for c in shown))


def show_study_hours() -> None:
    hours = availability_service.get_availability(token)
    session_hours = availability_service.get_preferred_session(token)
    with st.form("study_hours"):
        ui.note("How many hours can you study on each day? The workload, conflicts and schedule all "
                "use these numbers.")
        columns = st.columns(7)
        values = {n: columns[n].number_input(name, 0.0, 24.0, hours[n], 0.5)
                  for n, name in enumerate(WEEKDAY_NAMES)}
        limit = st.number_input(
            "Preferred study session (hours, optional)", 0.0, 24.0, session_hours or 0.0, 0.5,
            help="The most time to schedule for one task in one day. 0 means no limit.")
        if st.form_submit_button("Save study hours", type="primary"):
            with session.handle_errors():
                availability_service.set_availability(token, values)
                availability_service.set_preferred_session(token, limit)
                session.flash("Study hours saved.")
                st.rerun()


with session.handle_errors():
    ui.page_title("Workload", "Compare the work you have with the time you have.")
    workload_tab, conflict_tab, hours_tab = st.tabs(["Workload", "Conflicts", "Study hours"])
    with workload_tab:
        show_workload()
    with conflict_tab:
        show_conflicts()
    with hours_tab:
        show_study_hours()
