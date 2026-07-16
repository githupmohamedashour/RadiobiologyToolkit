"""Reusable Plotly chart builders. All charts share a common dark/light-aware
template and support hover values, zoom, and PNG download via Plotly's
built-in toolbar (config download button)."""

from __future__ import annotations

from typing import Sequence

import numpy as np
import plotly.graph_objects as go
import streamlit as st

_CHART_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
    "toImageButtonOptions": {"format": "png", "scale": 3},
}


def _template(dark_mode: bool) -> str:
    return "plotly_dark" if dark_mode else "plotly_white"


def line_chart(
    x: np.ndarray,
    y: np.ndarray,
    x_title: str,
    y_title: str,
    title: str,
    dark_mode: bool = True,
    marker_x: float | None = None,
    marker_label: str | None = None,
    key: str | None = None,
) -> None:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(width=3), name=y_title))
    if marker_x is not None:
        marker_y = float(np.interp(marker_x, x, y))
        fig.add_trace(
            go.Scatter(
                x=[marker_x], y=[marker_y], mode="markers+text",
                marker=dict(size=12, symbol="diamond"),
                text=[marker_label or "Current"], textposition="top center",
                name=marker_label or "Current",
            )
        )
    fig.update_layout(
        title=title, xaxis_title=x_title, yaxis_title=y_title,
        template=_template(dark_mode), height=380, margin=dict(l=40, r=20, t=50, b=40),
        hovermode="x unified",
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def multi_line_chart(
    series: dict[str, tuple[np.ndarray, np.ndarray]],
    x_title: str,
    y_title: str,
    title: str,
    dark_mode: bool = True,
    key: str | None = None,
) -> None:
    fig = go.Figure()
    for name, (x, y) in series.items():
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(width=3), name=name))
    fig.update_layout(
        title=title, xaxis_title=x_title, yaxis_title=y_title,
        template=_template(dark_mode), height=420, margin=dict(l=40, r=20, t=50, b=40),
        hovermode="x unified", legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def bar_chart(
    categories: Sequence[str], values: Sequence[float], y_title: str, title: str,
    dark_mode: bool = True, colors: Sequence[str] | None = None, key: str | None = None,
) -> None:
    fig = go.Figure(go.Bar(x=list(categories), y=list(values), marker_color=colors))
    fig.update_layout(
        title=title, yaxis_title=y_title, template=_template(dark_mode),
        height=380, margin=dict(l=40, r=20, t=50, b=40),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def stacked_bar_chart(
    x: Sequence[str], series: dict[str, Sequence[float]], y_title: str, title: str,
    dark_mode: bool = True, key: str | None = None,
) -> None:
    fig = go.Figure()
    for name, vals in series.items():
        fig.add_trace(go.Bar(x=list(x), y=list(vals), name=name))
    fig.update_layout(
        barmode="stack", title=title, yaxis_title=y_title, template=_template(dark_mode),
        height=420, margin=dict(l=40, r=20, t=50, b=40),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def gauge_chart(
    value: float, max_value: float, title: str, dark_mode: bool = True,
    thresholds: tuple[float, float, float] = (60, 85, 100), key: str | None = None,
) -> None:
    g, y, o = thresholds
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            title={"text": title},
            gauge={
                "axis": {"range": [0, max_value]},
                "bar": {"color": "#2e7cf6"},
                "steps": [
                    {"range": [0, max_value * g / 100], "color": "rgba(46,204,113,0.25)"},
                    {"range": [max_value * g / 100, max_value * y / 100], "color": "rgba(241,196,15,0.25)"},
                    {"range": [max_value * y / 100, max_value * o / 100], "color": "rgba(230,126,34,0.25)"},
                    {"range": [max_value * o / 100, max_value], "color": "rgba(231,76,60,0.25)"},
                ],
            },
        )
    )
    fig.update_layout(template=_template(dark_mode), height=300, margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def timeline_chart(
    events: list[dict], dark_mode: bool = True, key: str | None = None
) -> None:
    """events: list of {task, start, end, color}."""
    fig = go.Figure()
    for i, e in enumerate(events):
        fig.add_trace(
            go.Bar(
                x=[e["end"] - e["start"]], y=[e["task"]], base=[e["start"]],
                orientation="h", marker_color=e.get("color", "#2e7cf6"), name=e["task"],
                hovertext=f"{e['task']}: day {e['start']} - {e['end']}",
            )
        )
    fig.update_layout(
        title="Treatment Timeline", xaxis_title="Day", template=_template(dark_mode),
        height=280, margin=dict(l=100, r=20, t=50, b=40), showlegend=False, barmode="overlay",
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def dvh_chart(
    curves: dict[str, tuple[np.ndarray, np.ndarray]], dark_mode: bool = True, key: str | None = None
) -> None:
    fig = go.Figure()
    for name, (dose, vol) in curves.items():
        fig.add_trace(go.Scatter(x=dose, y=vol, mode="lines", name=name, line=dict(width=2.5)))
    fig.update_layout(
        title="Dose-Volume Histogram", xaxis_title="Dose (Gy)", yaxis_title="Volume (%)",
        template=_template(dark_mode), height=450, hovermode="x unified",
        margin=dict(l=40, r=20, t=50, b=40),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def strategy_comparison_chart(
    strategies: Sequence[str], ott_days: Sequence[float], final_bed: Sequence[float],
    extra_fractions: Sequence[float], dose_per_fraction: Sequence[float], eqd2: Sequence[float],
    dark_mode: bool = True, key: str | None = None,
) -> None:
    """Bar chart: x=strategy, y=Overall Treatment Time, color=Final BED,
    with extra fractions / dose per fraction / EQD2 in the hover tooltip."""
    customdata = list(zip(extra_fractions, dose_per_fraction, eqd2))
    fig = go.Figure(
        go.Bar(
            x=list(strategies), y=list(ott_days),
            marker=dict(color=list(final_bed), colorscale="RdYlGn_r", showscale=True,
                        colorbar=dict(title="Final BED (Gy)")),
            customdata=customdata,
            hovertemplate=(
                "<b>%{x}</b><br>OTT: %{y:.0f} days<br>Final BED: %{marker.color:.1f} Gy<br>"
                "Extra fractions: %{customdata[0]:.1f}<br>Dose/fraction: %{customdata[1]:.2f} Gy<br>"
                "Final EQD2: %{customdata[2]:.1f} Gy<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title="Compensation Strategy Comparison — Overall Treatment Time (color = Final BED)",
        yaxis_title="Overall Treatment Time (days)", template=_template(dark_mode),
        height=420, margin=dict(l=40, r=20, t=60, b=80), xaxis_tickangle=-20,
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def surface_3d_chart(
    x: np.ndarray, y: np.ndarray, z: np.ndarray,
    x_title: str, y_title: str, z_title: str, title: str,
    dark_mode: bool = True, marker: tuple[float, float, float] | None = None,
    marker_label: str = "Current", key: str | None = None,
) -> None:
    """3D surface plot. x, y are 1D axis arrays; z is a 2D array of shape
    (len(y), len(x)). Rotatable/zoomable in the browser."""
    fig = go.Figure(data=[go.Surface(x=x, y=y, z=z, colorscale="Viridis", colorbar=dict(title=z_title))])
    if marker is not None:
        mx, my, mz = marker
        fig.add_trace(go.Scatter3d(
            x=[mx], y=[my], z=[mz], mode="markers+text",
            marker=dict(size=6, color="red"), text=[marker_label], textposition="top center", name=marker_label,
        ))
    fig.update_layout(
        title=title, template=_template(dark_mode), height=520,
        scene=dict(xaxis_title=x_title, yaxis_title=y_title, zaxis_title=z_title),
        margin=dict(l=0, r=0, t=50, b=0),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def dual_axis_chart(
    x: np.ndarray, y1: np.ndarray, y2: np.ndarray,
    x_title: str, y1_title: str, y2_title: str, title: str,
    dark_mode: bool = True, marker_x: float | None = None, key: str | None = None,
) -> None:
    """Two series sharing an x-axis but plotted against independent y-axes
    (e.g. BED and EQD2 vs dose per fraction) so both trends are visible
    without rescaling one to match the other."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y1, name=y1_title, mode="lines", line=dict(width=3, color="#2e7cf6")))
    fig.add_trace(go.Scatter(x=x, y=y2, name=y2_title, mode="lines", line=dict(width=3, color="#e67e22"), yaxis="y2"))
    if marker_x is not None:
        my1 = float(np.interp(marker_x, x, y1))
        my2 = float(np.interp(marker_x, x, y2))
        fig.add_trace(go.Scatter(x=[marker_x], y=[my1], mode="markers", marker=dict(size=11, color="#2e7cf6", symbol="diamond"), showlegend=False))
        fig.add_trace(go.Scatter(x=[marker_x], y=[my2], mode="markers", marker=dict(size=11, color="#e67e22", symbol="diamond"), yaxis="y2", showlegend=False))
    fig.update_layout(
        title=title, xaxis_title=x_title, template=_template(dark_mode),
        yaxis=dict(title=dict(text=y1_title, font=dict(color="#2e7cf6")), tickfont=dict(color="#2e7cf6")),
        yaxis2=dict(title=dict(text=y2_title, font=dict(color="#e67e22")), tickfont=dict(color="#e67e22"),
                    overlaying="y", side="right"),
        height=420, margin=dict(l=50, r=50, t=50, b=40), hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def grouped_bar_chart(
    categories: Sequence[str], series: dict[str, Sequence[float]], y_title: str, title: str,
    dark_mode: bool = True, key: str | None = None,
) -> None:
    fig = go.Figure()
    for name, vals in series.items():
        fig.add_trace(go.Bar(x=list(categories), y=list(vals), name=name))
    fig.update_layout(
        barmode="group", title=title, yaxis_title=y_title, template=_template(dark_mode),
        height=420, margin=dict(l=40, r=20, t=50, b=80), xaxis_tickangle=-15,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def threshold_timeline_chart(
    x: Sequence, y: Sequence[float], threshold: float, x_title: str, y_title: str, title: str,
    dark_mode: bool = True, band_thresholds: tuple[float, float, float] = (0.6, 0.85, 1.0), key: str | None = None,
) -> None:
    """Line/marker chart with a horizontal tolerance threshold and shaded
    green/yellow/orange/red risk bands beneath it — e.g. cumulative EQD2
    per course vs organ tolerance."""
    y_list = list(y)
    fig = go.Figure()
    g, y_b, o = band_thresholds
    top = max(threshold * (o + 0.3), max(y_list) * 1.05 if y_list else threshold)
    fig.add_hrect(y0=0, y1=threshold * g, fillcolor="rgba(46,204,113,0.12)", line_width=0)
    fig.add_hrect(y0=threshold * g, y1=threshold * y_b, fillcolor="rgba(241,196,15,0.12)", line_width=0)
    fig.add_hrect(y0=threshold * y_b, y1=threshold * o, fillcolor="rgba(230,126,34,0.12)", line_width=0)
    fig.add_hrect(y0=threshold * o, y1=top, fillcolor="rgba(231,76,60,0.12)", line_width=0)
    fig.add_hline(y=threshold, line_dash="dash", line_color="#e74c3c",
                  annotation_text="Tolerance", annotation_position="top left")
    fig.add_trace(go.Scatter(
        x=list(x), y=y_list, mode="lines+markers", line=dict(width=3, color="#2e7cf6"),
        marker=dict(size=9), name=y_title,
    ))
    fig.update_layout(
        title=title, xaxis_title=x_title, yaxis_title=y_title, template=_template(dark_mode),
        height=420, margin=dict(l=40, r=20, t=50, b=60), hovermode="x unified",
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def tcp_ntcp_overlay_chart(
    dose: np.ndarray, tcp: np.ndarray, ntcp: np.ndarray, x_title: str, title: str,
    dark_mode: bool = True, marker_x: float | None = None, key: str | None = None,
) -> None:
    """TCP and NTCP curves overlaid with the uncomplicated-control probability
    (TCP - NTCP, floored at 0) shaded — the classic 'therapeutic window' plot."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=dose, y=tcp, name="TCP", mode="lines", line=dict(width=3, color="#2ecc71")))
    fig.add_trace(go.Scatter(x=dose, y=ntcp, name="NTCP", mode="lines", line=dict(width=3, color="#e74c3c")))
    uncomplicated = np.clip(np.array(tcp) - np.array(ntcp), 0, None)
    fig.add_trace(go.Scatter(
        x=dose, y=uncomplicated, name="Uncomplicated Control (TCP−NTCP)",
        mode="lines", line=dict(width=1, color="rgba(46,124,246,0.7)"),
        fill="tozeroy", fillcolor="rgba(46,124,246,0.15)",
    ))
    if marker_x is not None:
        fig.add_vline(x=marker_x, line_dash="dot", line_color="#9aacc0",
                      annotation_text="Current", annotation_position="top")
    fig.update_layout(
        title=title, xaxis_title=x_title, yaxis_title="Probability", template=_template(dark_mode),
        height=440, margin=dict(l=40, r=20, t=50, b=40), hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def differential_dvh_chart(
    curves: dict[str, tuple[np.ndarray, np.ndarray]], dark_mode: bool = True, key: str | None = None
) -> None:
    """Differential DVH (volume per unit dose vs dose), derived from a
    cumulative DVH via a negative finite difference — shows the dose at
    which most of a structure's volume actually sits, which the cumulative
    curve alone doesn't make visually obvious."""
    fig = go.Figure()
    for name, (dose, vol) in curves.items():
        dose_arr = np.asarray(dose, dtype=float)
        vol_arr = np.asarray(vol, dtype=float)
        diff = np.clip(-np.gradient(vol_arr, dose_arr), 0, None)
        fig.add_trace(go.Bar(x=dose_arr, y=diff, name=name, opacity=0.65))
    fig.update_layout(
        title="Differential DVH", xaxis_title="Dose (Gy)", yaxis_title="dVolume/dDose (%/Gy)",
        template=_template(dark_mode), height=380, barmode="overlay", margin=dict(l=40, r=20, t=50, b=40),
    )
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def heatmap_chart(
    x_labels: Sequence[str], y_labels: Sequence[str], z: np.ndarray, z_title: str, title: str,
    dark_mode: bool = True, key: str | None = None,
) -> None:
    fig = go.Figure(go.Heatmap(
        x=list(x_labels), y=list(y_labels), z=z, colorscale="RdYlGn_r",
        colorbar=dict(title=z_title), text=z, texttemplate="%{text:.1f}",
    ))
    fig.update_layout(title=title, template=_template(dark_mode), height=380, margin=dict(l=100, r=20, t=50, b=60))
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)


def radar_chart(
    categories: Sequence[str], series: dict[str, Sequence[float]], dark_mode: bool = True, key: str | None = None
) -> None:
    fig = go.Figure()
    for name, vals in series.items():
        fig.add_trace(go.Scatterpolar(r=list(vals) + [vals[0]], theta=list(categories) + [categories[0]], fill="toself", name=name))
    fig.update_layout(template=_template(dark_mode), height=420, margin=dict(l=40, r=40, t=40, b=40))
    st.plotly_chart(fig, use_container_width=True, config=_CHART_CONFIG, key=key)
