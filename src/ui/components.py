"""Reusable display pieces. All user text is escaped before it becomes HTML."""
from __future__ import annotations

import base64
import re
import textwrap
from datetime import date
from functools import lru_cache
from html import escape
from typing import Iterable, Mapping, Optional

import streamlit as st

from src.config import BASE_DIR, COMPLETED, IN_PROGRESS
from src.services.conflict_service import Conflict
from src.services.workload_service import WorkloadReport
from src.utils import fmt_day, fmt_hours, is_open, remaining_effort, to_date

LEVEL_TONE = {"Critical": "bad", "High": "warn", "Medium": "blue", "Low": ""}
SEVERITY_TONE = {"High": "bad", "Medium": "warn", "Low": ""}
LOAD_TONE = {"Overloaded": "bad", "Approaching": "warn", "Safe": "good", "Past": ""}


def html(markup: str) -> None:
    st.html(markup)


def md(text: str) -> str:
    """Escape user text for use inside Markdown."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~$:])", r"\\\1", text)


def dot(text: str, width: int = 24) -> str:
    """Escape and wrap user text for a Graphviz label."""
    safe = text.replace("\\", "\\\\").replace('"', '\\"')
    return "\\n".join(textwrap.wrap(safe, width))


def load_styles() -> None:
    st.html(BASE_DIR / "assets" / "styles.css")


@lru_cache(maxsize=4)
def image_uri(name: str) -> str:
    data = base64.b64encode((BASE_DIR / "assets" / name).read_bytes()).decode()
    return f"data:image/png;base64,{data}"


def page_title(title: str, text: str = "") -> None:
    html(f'<div class="sf-title"><h1>{escape(title)}</h1>'
         + (f"<p>{escape(text)}</p>" if text else "") + "</div>")


def heading(text: str) -> None:
    html(f'<h2 class="sf-h2">{escape(text)}</h2>')


def note(text: str) -> None:
    html(f'<div class="sf-note">{escape(text)}</div>')


def badge(text: str, tone: str = "") -> str:
    return f'<span class="sf-badge {tone}">{escape(text)}</span>'


def status_badge(status: str) -> str:
    return badge(status, {COMPLETED: "good", IN_PROGRESS: "blue"}.get(status, ""))


def figures(items: Iterable[tuple]) -> None:
    """A row of figures. Each item is ``(label, value[, small text[, tone]])``."""
    cells = []
    for label, value, *rest in items:
        small, tone = (rest + ["", ""])[:2]
        cells.append(f'<div class="sf-figure {tone}"><span>{escape(label)}</span>'
                     f"<b>{escape(str(value))}</b><small>{escape(small)}</small></div>")
    html(f'<div class="sf-figures">{"".join(cells)}</div>')


def due_text(task: Mapping, today: Optional[date] = None) -> tuple[str, str]:
    """Deadline wording and its CSS class."""
    deadline = to_date(task["deadline"])
    days = (deadline - (today or date.today())).days
    if not is_open(task):
        return f"Was due {fmt_day(deadline)}", ""
    if days < 0:
        return f"Overdue by {-days} day{'s' if days != -1 else ''} ({fmt_day(deadline)})", "late"
    if days == 0:
        return f"Due today ({fmt_day(deadline)})", "soon"
    if days == 1:
        return f"Due tomorrow ({fmt_day(deadline)})", "soon"
    return f"Due in {days} days ({fmt_day(deadline)})", "soon" if days <= 3 else ""


def task_summary(task: Mapping, waiting_for: Iterable[str] = ()) -> str:
    """HTML for one task: score, title, course, deadline, effort, status."""
    when, tone = due_text(task)
    if is_open(task):
        effort = f"{fmt_hours(remaining_effort(task))} left of {fmt_hours(task['effort_hours'])}"
        score = (f'<div class="sf-score {LEVEL_TONE[task["priority_level"]]}">'
                 f'<b>{task["priority_score"]:.0f}</b><span>{task["priority_level"]}</span></div>')
    else:
        effort = f"{fmt_hours(task['effort_hours'])} estimated"
        score = '<div class="sf-score"><b>✓</b><span>Done</span></div>'
    names = ", ".join(f"“{escape(w)}”" for w in waiting_for)
    waiting = f'<div class="sf-wait">Waiting for {names}</div>' if names else ""
    return (f'<div class="sf-task">{score}<div><h4>{escape(task["title"])}</h4>'
            f'<div class="sf-facts">{badge(task["course_code"])}{status_badge(task["status"])}'
            f'<span class="{tone}">{when}</span><span>Importance {task["importance"]} of 5</span>'
            f"<span>{effort}</span></div>{waiting}</div></div>")


def load_strip(report: WorkloadReport, today: Optional[date] = None) -> None:
    """One column per day: the fill is planned work, the dashed line is study time."""
    today = today or date.today()
    top = max([1.0, *(max(d.planned, d.available) for d in report.days)]) * 1.05
    cells = []
    for d in report.days:
        fill, limit = 100 * d.planned / top, 100 * d.available / top
        label = (f"{fmt_day(d.day)}: {fmt_hours(d.planned)} planned, "
                 f"{fmt_hours(d.available)} available, {d.level.lower()}")
        cells.append(
            f'<div class="sf-day {"today" if d.day == today else ""}" title="{label}" '
            f'aria-label="{label}"><b>{"Today" if d.day == today else f"{d.day:%a}"}</b>{d.day.day} '
            f'{d.day:%b}<div class="sf-tank"><i class="lv-{d.level}" style="height:{fill:.1f}%"></i>'
            f'<u style="bottom:{limit:.1f}%"></u></div>{d.planned:.1f} h</div>')
    html(f'<div class="sf-strip" role="img" aria-label="Planned hours for each day">'
         f'{"".join(cells)}</div>'
         '<div class="sf-legend"><span><i class="lv-Safe"></i>Safe</span>'
         '<span><i class="lv-Approaching"></i>80 % of study time or more</span>'
         '<span><i class="lv-Overloaded"></i>Overloaded</span>'
         "<span><u></u>Your study hours</span></div>")


def progress_items(courses: Iterable[Mapping]) -> str:
    return "".join(
        f'<div class="sf-item"><div><strong>{escape(c["name"])}</strong>'
        f'<div class="sf-bar"><i style="width:{c["completion_pct"]}%"></i></div>'
        f'<small>{c["completed"]} of {c["total"]} tasks completed</small></div>'
        f'<b>{c["completion_pct"]:.0f}%</b></div>' for c in courses)


def conflict_card(conflict: Conflict) -> str:
    titles = [escape(t) for t in conflict.task_titles]
    shown = ", ".join(titles[:6]) + (f" and {len(titles) - 6} more" if len(titles) > 6 else "")
    tone = SEVERITY_TONE[conflict.severity]
    return (f'<div class="sf-conflict"><h4>{escape(conflict.type)}'
            f"{badge(conflict.severity + ' severity', tone)}</h4>"
            f"<p>{escape(conflict.explanation)}</p>"
            f"<p><strong>What to do:</strong> {escape(conflict.suggestion)}</p>"
            f"<small>Affected tasks: {shown}</small></div>")
