"""Plotly figures for the app. Each function takes data and returns a figure.

The banks are drawn as small multiples: one panel per bank, same axes, same
colour. Five overlapping lines in five colours would be hard to read, and since
every panel shows the same measure there is nothing for colour to say.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BLUE, ORANGE = "#257de0", "#f47230"
NEUTRAL = "#9c9c9c"  # fitted lines, zero lines, and points left out of a fit
GRID = "rgba(128,128,128,0.2)"


def _style(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        showlegend=False,
        hovermode="closest",
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=True, zerolinecolor=NEUTRAL, zerolinewidth=1)
    return fig


def pcl_ratio_panels(panel: pd.DataFrame, banks: list[str]) -> go.Figure:
    """PCL ratio by fiscal year, one panel per bank, with each bank's peak labelled."""
    fig = make_subplots(
        rows=1, cols=len(banks), subplot_titles=banks, shared_yaxes=True, horizontal_spacing=0.02
    )
    for col, bank in enumerate(banks, start=1):
        rows = panel[panel["bank"] == bank].sort_values("fiscal_year")
        fig.add_trace(
            go.Scatter(
                x=rows["fiscal_year"],
                y=rows["pcl_ratio_bps"],
                mode="lines+markers",
                line=dict(color=BLUE, width=2),
                marker=dict(size=6, color=BLUE),
                name=bank,
                hovertemplate="Fiscal %{x}: %{y:.0f} bps<extra></extra>",
            ),
            row=1,
            col=col,
        )
        peak = rows.loc[rows["pcl_ratio_bps"].idxmax()]
        fig.add_annotation(
            x=peak["fiscal_year"],
            y=peak["pcl_ratio_bps"],
            text=f"{peak['fiscal_year']:.0f}: {peak['pcl_ratio_bps']:.0f}",
            showarrow=False,
            yshift=12,
            font=dict(size=12),
            row=1,
            col=col,
        )
    first, last = int(panel["fiscal_year"].min()), int(panel["fiscal_year"].max())
    fig.update_xaxes(tickmode="array", tickvals=list(range(last, first - 1, -3)), range=[first - 0.6, last + 0.6])
    # Headroom so the peak labels are not cut off at the top of the panel.
    top = panel["pcl_ratio_bps"].max()
    fig.update_yaxes(range=[min(panel["pcl_ratio_bps"].min(), 0) - 8, top * 1.18])
    fig.update_yaxes(title_text="PCL ratio (bps of average loans)", row=1, col=1)
    return _style(fig, height=320)


def monthly_line(series: pd.Series, colour: str, label_peak: bool = True) -> go.Figure:
    """One monthly series in percent, with the latest value (and the peak) labelled."""
    fig = go.Figure(
        go.Scatter(
            x=series.index,
            y=series.values,
            mode="lines",
            line=dict(color=colour, width=2),
            hovertemplate="%{x|%b %Y}: %{y:.2f}%<extra></extra>",
        )
    )
    last_date, last_value = series.index[-1], series.iloc[-1]
    fig.add_annotation(
        x=last_date,
        y=last_value,
        text=f"{last_value:.1f}%",
        showarrow=False,
        xanchor="left",
        xshift=6,
        font=dict(size=12),
    )
    if label_peak:
        peak_date = series.idxmax()
        fig.add_annotation(
            x=peak_date,
            y=series.max(),
            text=f"{peak_date:%b %Y}: {series.max():.1f}%",
            showarrow=False,
            xanchor="left",
            xshift=8,
            font=dict(size=12),
        )
    # Extra room on the right so the label for the latest value has space.
    fig.update_xaxes(range=[series.index[0], last_date + pd.DateOffset(months=12)])
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    return _style(fig, height=300)


def sensitivity_panels(
    panel: pd.DataFrame, fits: pd.DataFrame, banks: list[str], left_out: list[int]
) -> go.Figure:
    """PCL ratio against unemployment, one panel per bank, with the fitted line.

    Each dot is one fiscal year. Years in `left_out` are drawn in grey and are
    not part of the fit. The pandemic years 2020 and 2021 are labelled because
    they sit furthest from the other points.
    """
    fig = make_subplots(
        rows=1, cols=len(banks), subplot_titles=banks, shared_yaxes=True, horizontal_spacing=0.02
    )
    x_low, x_high = panel["unemployment_rate"].min(), panel["unemployment_rate"].max()
    for col, bank in enumerate(banks, start=1):
        rows = panel[panel["bank"] == bank]
        fit = fits[fits["bank"] == bank].iloc[0]
        if pd.notna(fit["slope"]):
            fig.add_trace(
                go.Scatter(
                    x=[x_low, x_high],
                    y=[fit["intercept"] + fit["slope"] * x for x in (x_low, x_high)],
                    mode="lines",
                    line=dict(color=NEUTRAL, width=2),
                    hoverinfo="skip",
                ),
                row=1,
                col=col,
            )
        used = ~rows["fiscal_year"].isin(left_out)
        fig.add_trace(
            go.Scatter(
                x=rows["unemployment_rate"],
                y=rows["pcl_ratio_bps"],
                mode="markers",
                marker=dict(size=10, color=[BLUE if u else NEUTRAL for u in used]),
                customdata=rows["fiscal_year"],
                hovertemplate=(
                    "Fiscal %{customdata}<br>Unemployment %{x:.1f}%"
                    "<br>PCL ratio %{y:.0f} bps<extra></extra>"
                ),
            ),
            row=1,
            col=col,
        )
        for _, point in rows[rows["fiscal_year"].isin([2020, 2021])].iterrows():
            fig.add_annotation(
                x=point["unemployment_rate"],
                y=point["pcl_ratio_bps"],
                text=f"{point['fiscal_year']:.0f}",
                showarrow=False,
                xanchor="right",
                xshift=-9,
                font=dict(size=12),
                row=1,
                col=col,
            )
    fig.update_xaxes(ticksuffix="%", range=[x_low - 0.9, x_high + 0.5], dtick=1)
    fig.update_xaxes(title_text="Unemployment rate, fiscal-year average", row=1, col=(len(banks) + 1) // 2)
    fig.update_yaxes(title_text="PCL ratio (bps of average loans)", row=1, col=1)
    return _style(fig, height=340)


def slope_chart(fits: pd.DataFrame) -> go.Figure:
    """Each bank's slope as a dot, with a bar of plus and minus two standard errors.

    If a bank's bar crosses zero, its slope cannot be told apart from zero. If
    two banks' bars overlap, the data cannot say which one is more sensitive.
    """
    fits = fits.dropna(subset=["slope"]).iloc[::-1]  # reversed so the first bank is on top
    fig = go.Figure(
        go.Scatter(
            x=fits["slope"],
            y=fits["bank"],
            mode="markers",
            marker=dict(size=10, color=BLUE),
            error_x=dict(type="data", array=2 * fits["slope_error"], color=BLUE, thickness=2, width=0),
            customdata=fits[["slope_error", "observations"]],
            hovertemplate=(
                "%{y}: %{x:.1f} bps per point"
                "<br>standard error %{customdata[0]:.1f}, %{customdata[1]} years<extra></extra>"
            ),
        )
    )
    fig.add_vline(x=0, line=dict(color=NEUTRAL, width=1))
    fig = _style(fig, height=300)
    # This chart reads left to right, so the gridlines go on the x axis instead.
    fig.update_xaxes(
        title_text="Slope (bps per point of unemployment)",
        showgrid=True,
        gridcolor=GRID,
    )
    fig.update_yaxes(showgrid=False, zeroline=False, type="category")
    return fig
