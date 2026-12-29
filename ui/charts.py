"""Unified Plotly chart templates styled for the EvacCommand 3D ops-slate system."""
from __future__ import annotations

from typing import Any
import plotly.graph_objects as go

from ui.theme import PALETTE

_BASE_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor=PALETTE["panel"],
    font=dict(family="Inter, sans-serif", color="#CBD5E1", size=11),
    margin=dict(l=18, r=16, t=38, b=28),
    hoverlabel=dict(
        bgcolor="#0B0F17",
        bordercolor="rgba(148,163,184,0.32)",
        font=dict(family="JetBrains Mono, monospace", size=11, color="#F1F5F9"),
    ),
)

_GRID_COLOR = "rgba(148, 163, 184, 0.12)"


def evacuation_curve_chart(
    curve: list[dict[str, Any]],
    total_people: int,
    height: int = 270,
    title: str = "Evacuation Curve",
) -> go.Figure:
    times = [c["timeSec"] for c in curve]
    evac = [c["evacuated"] for c in curve]
    rem = [c["remaining"] for c in curve]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=times,
            y=evac,
            name="Evacuated",
            mode="lines",
            line=dict(color=PALETTE["safe"], width=2.5),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.12)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=times,
            y=rem,
            name="Remaining",
            mode="lines",
            line=dict(color=PALETTE["active"], width=2, dash="dot"),
        )
    )
    fig.update_layout(
        **_BASE_LAYOUT,
        title=dict(text=title, font=dict(color=PALETTE["text"], size=13, weight=600), x=0.01),
        hovermode="x unified",
        xaxis=dict(
            title="Time (s)",
            gridcolor=_GRID_COLOR,
            linecolor=_GRID_COLOR,
            tickfont=dict(family="JetBrains Mono, monospace", size=10),
        ),
        yaxis=dict(
            title="Occupants",
            range=[0, max(1, total_people + 1)],
            gridcolor=_GRID_COLOR,
            linecolor=_GRID_COLOR,
            tickfont=dict(family="JetBrains Mono, monospace", size=10),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=10, color=PALETTE["muted"]),
        ),
        height=height,
    )
    return fig


def exit_utilization_chart(exit_breakdown: dict[str, int], height: int = 270) -> go.Figure:
    labels = list(exit_breakdown.keys()) or ["No exits"]
    values = list(exit_breakdown.values()) or [0]
    colors = [
        PALETTE["critical"] if "blocked" in lbl.lower() else PALETTE["active"]
        for lbl in labels
    ]

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=values,
                marker=dict(color=colors, line=dict(color="rgba(15,23,42,0.7)", width=1)),
                text=values,
                textposition="outside",
                textfont=dict(family="JetBrains Mono, monospace", size=10, color="#E2E8F0"),
                cliponaxis=False,
            )
        ]
    )
    fig.update_layout(
        **_BASE_LAYOUT,
        title=dict(text="Exit Load Distribution", font=dict(color=PALETTE["text"], size=13, weight=600), x=0.01),
        hovermode="x unified",
        xaxis=dict(
            title=None,
            gridcolor="rgba(0,0,0,0)",
            linecolor=_GRID_COLOR,
            tickfont=dict(size=10),
        ),
        yaxis=dict(
            title="Routed",
            gridcolor=_GRID_COLOR,
            linecolor=_GRID_COLOR,
            tickfont=dict(family="JetBrains Mono, monospace", size=10),
        ),
        height=height,
    )
    return fig


def rollcall_donut_chart(counts: dict[str, int], height: int = 270) -> go.Figure:
    labels = ["Safe", "Missing", "Needs Help", "Unknown", "Unmarked"]
    values = [
        counts.get("safe", 0),
        counts.get("missing", 0),
        counts.get("needs-help", 0),
        counts.get("unknown", 0),
        counts.get("unmarked", 0),
    ]
    colors = [
        PALETTE["safe"],
        PALETTE["critical"],
        PALETTE["assist"],
        PALETTE["active"],
        "#334155",
    ]
    total = sum(values)
    accounted = total - counts.get("unmarked", 0)

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values if total > 0 else [1],
                hole=0.68,
                marker=dict(
                    colors=colors if total > 0 else ["#1E293B"],
                    line=dict(color=PALETTE["panel"], width=2),
                ),
                textinfo="none" if total == 0 else "percent",
                hovertemplate="%{label}: <b>%{value}</b><extra></extra>" if total > 0 else "No occupants<extra></extra>",
                sort=False,
            )
        ]
    )
    fig.update_layout(
        **_BASE_LAYOUT,
        title=dict(text="Roll Call Status", font=dict(color=PALETTE["text"], size=13, weight=600), x=0.01),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.04,
            xanchor="center",
            x=0.5,
            font=dict(size=10, color=PALETTE["muted"]),
        ),
        annotations=[
            dict(
                text=f"<b>{accounted}/{total}</b><br><span style='font-size:10px;color:#94A3B8'>marked</span>",
                x=0.5,
                y=0.5,
                font=dict(family="JetBrains Mono, monospace", size=14, color=PALETTE["text"]),
                showarrow=False,
            )
        ],
        height=height,
    )
    return fig
