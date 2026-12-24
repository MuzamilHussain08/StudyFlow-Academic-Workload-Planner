"""Study schedule (FR-05)."""
from datetime import date, datetime, timedelta

import streamlit as st

from src.services import availability_service, schedule_service
from src.ui import components as ui
from src.ui import session
from src.utils import capacity_for, date_range, fmt_day, fmt_hours, week_bounds

session.require_app()

token, today = session.token(), date.today()

HOW_IT_WORKS = """
1. Take every open task and work out the hours left (estimate minus hours already spent).
2. Put prerequisites before the tasks that need them. Among the tasks that can start, take the
   earliest deadline first, then the higher priority score.
3. Give each task the first free study hours from today up to its deadline. A task can be split
   over several days, and a day never gets more than its study hours.
4. If a task does not fit before its deadline, it gets no hours and is listed with the reason, so
   the time can be used for work that does fit.
"""


def week_view(schedule: schedule_service.Schedule, hours: dict[int, float], monday: date) -> None:
    totals, columns = schedule.hours_by_day(), []
    for day in date_range(monday, monday + timedelta(days=6)):
        blocks = "".join(
            f'<div class="sf-block"><b>{ui.escape(a["title"])}</b>{fmt_hours(a["hours"])}'
            f'<br><span>{ui.escape(a["course_code"])}, '
            f'{"finishes here" if not a["remaining"] else fmt_hours(a["remaining"]) + " left after"}'
            "</span></div>" for a in schedule.allocations if a["date"] == day)
        state = "today" if day == today else "past" if day < today else ""
        columns.append(f'<div class="sf-col {state}"><b>{fmt_day(day)}</b><small>'
                       f"{fmt_hours(totals.get(day, 0))} of {fmt_hours(capacity_for(day, hours))}"
                       f"</small>{blocks}</div>")
    ui.html(f'<div class="sf-week">{"".join(columns)}</div>')


def day_view(schedule: schedule_service.Schedule, hours: dict[int, float], day: date) -> None:
    used, capacity = schedule.hours_by_day().get(day, 0), capacity_for(day, hours)
    ui.figures([("Scheduled work", fmt_hours(used)), ("Study hours", fmt_hours(capacity)),
                ("Free time", fmt_hours(max(capacity - used, 0)))])
    rows = [{"Date": a["date"], "Task": a["title"], "Course": a["course_code"], "Hours": a["hours"],
             "Hours left after": a["remaining"], "Deadline": a["deadline"],
             "Priority": a["priority_score"]} for a in schedule.allocations if a["date"] == day]
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")
    else:
        st.write("Nothing is scheduled on this day.")


with session.handle_errors():
    head, action = st.columns([3, 1], vertical_alignment="center")
    with head:
        ui.page_title("Schedule", "A suggested plan that finishes work before its deadline, within "
                                  "your study hours.")
    schedule = schedule_service.get_saved_schedule(token)
    label = "Regenerate schedule" if schedule else "Generate schedule"
    if action.button(label, type="primary", icon=":material/autorenew:", width="stretch"):
        schedule = schedule_service.generate_schedule(token)
        if not schedule.allocations and not schedule.unschedulable:
            st.info("There are no open tasks to schedule.")
            st.stop()
        session.flash("Schedule generated.")
        st.rerun()
    if schedule is None:
        st.info("No schedule yet. Generate one from your open tasks and study hours.")
        with st.expander("How the schedule is made", expanded=True):
            st.markdown(HOW_IT_WORKS)
        st.stop()

    if not schedule.is_current:
        st.warning("Your tasks, study hours or the date changed after this schedule was made. "
                   "Regenerate it to bring it up to date.")
    hours = availability_service.get_availability(token)
    totals = schedule.hours_by_day()
    late = len(schedule.unschedulable)
    ui.figures([
        ("Tasks scheduled", len({a["task_id"] for a in schedule.allocations})),
        ("Hours scheduled", fmt_hours(sum(totals.values()))),
        ("Last study day", fmt_day(max(totals)) if totals else "None"),
        ("Could not be scheduled", late, "", "bad" if late else "good"),
    ])
    made = datetime.fromisoformat(schedule.generated_at)
    ui.note(f"Generated on {fmt_day(made.date())} at {made:%H:%M}.")

    a, b = st.columns([1, 1.2], vertical_alignment="bottom")
    view = a.segmented_control("View", ["Week", "Day"], default="Week", required=True)
    chosen = b.date_input("Day or week to show", value=today, format="DD/MM/YYYY")
    if view == "Week":
        week_view(schedule, hours, week_bounds(chosen)[0])
    else:
        day_view(schedule, hours, chosen)

    ui.heading("Tasks that could not be scheduled")
    if schedule.unschedulable:
        with st.container(key="panel_unschedulable"):
            ui.html("".join(
                f'<div class="sf-item"><div><strong>{ui.escape(u["title"])}</strong>'
                f'{ui.escape(u["reason"])}<br><small>{ui.escape(u["course_code"])}, due '
                f'{fmt_day(u["deadline"])}</small></div>'
                f'<b>{fmt_hours(u["remaining"])}</b></div>' for u in schedule.unschedulable))
    else:
        st.write("Every open task fits before its deadline.")

    with st.expander("How the schedule was made"):
        st.markdown(HOW_IT_WORKS)
        st.markdown("**The order used for your tasks**")
        summary: dict[int, dict] = {}
        for a in sorted(schedule.allocations, key=lambda x: (x["position"], x["date"])):
            row = summary.setdefault(a["task_id"], {
                "Task": a["title"], "Course": a["course_code"], "Deadline": a["deadline"],
                "Priority": a["priority_score"], "Starts": a["date"], "Hours": 0.0})
            row["Finishes"], row["Hours"] = a["date"], round(row["Hours"] + a["hours"], 2)
        st.dataframe(list(summary.values()), hide_index=True, width="stretch")
