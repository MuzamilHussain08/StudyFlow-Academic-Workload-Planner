"""Plotly charts. Each function receives figures that a service calculated."""
from __future__ import annotations

from typing import Mapping

import plotly.graph_objects as go
import streamlit as st

from src.config import COMPLETED, IN_PROGRESS, PENDING
from src.services.workload_service import WorkloadReport
from src.utils import fmt_day

INK, MUTED, GRID = "#17263F", "#56657B", "#E4E9F0"
TEAL, BLUE, GREY = "#0E8F86", "#3E6FB0", "#B3BECC"
LOAD_COLOURS = {"Overloaded": "#C8453B", "Approaching": "#E0A030", "Safe": "#2A9D7C",
                "Past": "#B6C1CF"}
STATUS_COLOURS = {COMPLETED: TEAL, IN_PROGRESS: BLUE, PENDING: GREY}


def _show(fig: go.Figure, height: int, key: str, legend: bool = True) -> None:
    for axis in (fig.update_xaxes, fig.update_yaxes):
        axis(title_font=dict(size=13, color=MUTED))
    fig.update_layout(
        height=height, margin=dict(l=8, r=16, t=36 if legend else 12, b=8), showlegend=legend,
        font=dict(family="StudyFlow Sans, Segoe UI, sans-serif", size=13, color=INK),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", bargap=0.45, barcornerradius=4,
        legend=dict(orientation="h", x=0, y=1.03, yanchor="bottom", font=dict(color=MUTED)),
        hoverlabel=dict(bgcolor="white", font=dict(color=INK)))
    fig.update_xaxes(automargin=True, gridcolor=GRID, zerolinecolor=GRID, tickfont=dict(color=MUTED))
    fig.update_yaxes(automargin=True, gridcolor=GRID, zerolinecolor=GRID, tickfont=dict(color=MUTED))
    st.plotly_chart(fig, width="stretch", key=key, theme=None, config={"displayModeBar": False})


def workload(report: WorkloadReport, key: str) -> None:
    """Planned hours per day, coloured by level, with study hours as a dashed line."""
    labels = [fmt_day(d.day) for d in report.days]
    fig = go.Figure()
    for level, colour in LOAD_COLOURS.items():
        days = [d for d in report.days if d.level == level]
        if any(d.planned for d in days):
            fig.add_bar(x=[fmt_day(d.day) for d in days], y=[d.planned for d in days], name=level,
                        marker_color=colour, width=0.55,
                        customdata=[[d.available, d.remaining_capacity] for d in days],
                        hovertemplate="%{x}<br>Planned %{y:.1f} h<br>Study hours "
                                      "%{customdata[0]:.1f} h<extra>" + level + "</extra>")
    fig.add_scatter(x=labels, y=[d.available for d in report.days], name="Your study hours",
                    mode="lines+markers", line=dict(color=INK, width=1.5, dash="dash", shape="hvh"),
                    marker=dict(size=5, color=INK), hoverinfo="skip")
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(categoryorder="array", categoryarray=labels, showgrid=False)
    fig.update_yaxes(title="Hours", rangemode="tozero")
    _show(fig, 340, key)


def status_distribution(by_status: Mapping[str, int], key: str) -> None:
    fig = go.Figure(go.Bar(
        y=list(by_status), x=list(by_status.values()), orientation="h", width=0.5,
        marker_color=[STATUS_COLOURS[s] for s in by_status], text=list(by_status.values()),
        textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x} tasks<extra></extra>"))
    fig.update_xaxes(rangemode="tozero", title="Tasks")
    fig.update_yaxes(autorange="reversed")
    _show(fig, 250, key, legend=False)


def course_tasks(courses: list[Mapping], key: str) -> None:
    """Completed and open tasks for each course."""
    codes = [c["code"] for c in courses]
    names = [c["name"] for c in courses]
    fig = go.Figure()
    for label, field, colour in (("Completed", "completed", TEAL), ("Open", "open", GREY)):
        fig.add_bar(y=codes, x=[c[field] for c in courses], name=label, orientation="h", width=0.5,
                    marker=dict(color=colour, line=dict(color="white", width=2)), customdata=names,
                    hovertemplate="%{customdata}<br>" + label + ": %{x}<extra></extra>")
    fig.update_layout(barmode="stack", legend_traceorder="normal")
    fig.update_xaxes(title="Tasks")
    fig.update_yaxes(autorange="reversed", type="category")
    _show(fig, 110 + 38 * len(courses), key)


def course_hours(courses: list[Mapping], key: str) -> None:
    ordered = sorted(courses, key=lambda c: -c["remaining_hours"])
    fig = go.Figure(go.Bar(
        y=[c["code"] for c in ordered], x=[c["remaining_hours"] for c in ordered], orientation="h",
        width=0.5, marker_color=BLUE, text=[f"{c['remaining_hours']:g} h" for c in ordered],
        textposition="outside", cliponaxis=False, customdata=[c["name"] for c in ordered],
        hovertemplate="%{customdata}<br>%{x:.1f} h left<extra></extra>"))
    fig.update_xaxes(title="Hours of work left")
    fig.update_yaxes(autorange="reversed", type="category")
    _show(fig, 110 + 38 * len(courses), key, legend=False)


def weekly(weeks: list[Mapping], key: str) -> None:
    labels = [f"{w['start'].day} {w['start']:%b}" for w in weeks]
    fig = go.Figure()
    fig.add_bar(x=labels, y=[w["planned"] for w in weeks], name="Planned work", marker_color=TEAL,
                width=0.4, hovertemplate="Week of %{x}<br>Planned %{y:.1f} h<extra></extra>")
    fig.add_scatter(x=labels, y=[w["available"] for w in weeks], name="Your study hours",
                    mode="lines+markers", line=dict(color=INK, width=1.5, dash="dash"),
                    marker=dict(size=6, color=INK),
                    hovertemplate="Week of %{x}<br>Study hours %{y:.1f} h<extra></extra>")
    fig.update_xaxes(title="Week starting", showgrid=False, type="category")
    fig.update_yaxes(title="Hours", rangemode="tozero")
    _show(fig, 320, key)
