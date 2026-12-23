"""Plotly figures: image views with markers and result charts."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from stellix.ui import theme


def image_figure(
    preview: np.ndarray, origin: tuple[int, int], stride: int, title: str | None = None
) -> go.Figure:
    """Grayscale heatmap of a down-sampled uint8 preview, in full-frame pixel coordinates."""
    height, width = preview.shape
    fig = go.Figure(
        go.Heatmap(
            z=preview,
            x=origin[1] + np.arange(width) * stride,
            y=origin[0] + np.arange(height) * stride,
            colorscale="Greys",
            zmin=0,
            zmax=255,
            showscale=False,
            hovertemplate="x=%{x}<br>y=%{y}<extra></extra>",
        )
    )
    fig.update_yaxes(scaleanchor="x", constrain="domain")
    fig.update_xaxes(constrain="domain")
    return theme.style_figure(fig, title, height=620)


def add_candidates(
    fig: go.Figure, table: pd.DataFrame, method: str, name: str | None = None
) -> None:
    """Mark detections (full-frame ``x``, ``y``) with the method's symbol and colour."""
    fig.add_trace(
        go.Scatter(
            x=table.x,
            y=table.y,
            mode="markers",
            name=f"{name or theme.METHOD_LABELS[method]} ({len(table)})",
            marker={
                "symbol": theme.METHOD_SYMBOLS[method],
                "size": 9 if method == "opencv" else 12,
                "color": theme.METHOD_COLORS[method],
                "line": {"width": 1.3},
            },
            customdata=table[["id"]],
            hovertemplate="id %{customdata[0]}<br>x=%{x:.1f}, y=%{y:.1f}<extra></extra>",
        )
    )


def add_suspects(fig: go.Figure, table: pd.DataFrame, method: str) -> None:
    """Mark artefact-suspect candidates with a light cross."""
    fig.add_trace(
        go.Scatter(
            x=table.x,
            y=table.y,
            mode="markers",
            name=f"Şüpheli artefakt - {theme.METHOD_LABELS[method]} ({len(table)})",
            marker={"symbol": "x-thin", "size": 8, "color": theme.TEXT, "line": {"width": 1.2}},
        )
    )


def add_truth_classes(
    fig: go.Figure, truth: pd.DataFrame, detections: pd.DataFrame, evaluation
) -> None:
    """Mark TP (circle), FP (x) and FN (square); shapes differ so colour is not the only cue."""
    tp = detections[detections.id.isin(evaluation.matches.det_id)]
    fp = detections[detections.id.isin(evaluation.false_positive_ids)]
    fn = truth[truth.id.isin(evaluation.false_negative_ids)]
    specs = (
        ("TP", tp, "circle-open", theme.STATUS_COLORS["tp"], 12),
        ("FP", fp, "x", theme.STATUS_COLORS["fp"], 10),
        ("FN", fn, "square-open", theme.STATUS_COLORS["fn"], 14),
    )
    for name, data, symbol, color, size in specs:
        fig.add_trace(
            go.Scatter(
                x=data.x,
                y=data.y,
                mode="markers",
                name=f"{name} ({len(data)})",
                marker={"symbol": symbol, "size": size, "color": color, "line": {"width": 1.5}},
            )
        )


def histogram(values: pd.Series, title: str, xlabel: str, color: str = theme.PRIMARY) -> go.Figure:
    """Histogram of ``values`` in the primary accent colour."""
    fig = go.Figure(go.Histogram(x=values, nbinsx=30, marker={"color": color}))
    fig.update_layout(xaxis_title=xlabel, yaxis_title="Aday sayısı", bargap=0.05)
    return theme.style_figure(fig, title, height=360)


def top_bar(top: pd.DataFrame) -> go.Figure:
    """Bar chart of the brightest candidates' background-subtracted flux."""
    labels = [f"#{i}<br>({x:.0f}, {y:.0f})" for i, x, y in zip(top.id, top.x, top.y, strict=True)]
    fig = go.Figure(go.Bar(x=labels, y=top.flux, marker={"color": theme.PRIMARY}))
    fig.update_layout(yaxis_title="Arka planı çıkarılmış apertür akısı", bargap=0.35)
    return theme.style_figure(fig, "En parlak 10 güvenilir aday", height=380)


def method_bars(
    summary: pd.DataFrame, metric: str, ylabel: str, title: str, log: bool = False
) -> go.Figure:
    """Draw grouped bars (mean +- std) per noise level; DAO bars are hatched as a secondary cue."""
    levels = ["low", "medium", "high"]
    names = {"low": "Düşük", "medium": "Orta", "high": "Yüksek"}
    fig = go.Figure()
    for method in ("opencv", "dao"):
        rows = summary[summary.method == method].set_index("level").reindex(levels)
        fig.add_trace(
            go.Bar(
                x=[names[lv] for lv in levels],
                y=rows[f"{metric}_mean"],
                error_y={"type": "data", "array": rows[f"{metric}_std"], "color": theme.MUTED},
                name=theme.METHOD_LABELS[method],
                marker={
                    "color": theme.METHOD_COLORS[method],
                    "pattern": {
                        "shape": theme.METHOD_PATTERNS[method],
                        "fgcolor": theme.BG,
                        "size": 6,
                    },
                },
            )
        )
    fig.update_layout(barmode="group", xaxis_title="Gürültü seviyesi", yaxis_title=ylabel)
    if log:
        fig.update_yaxes(type="log")
    return theme.style_figure(fig, title, height=340)


def noise_lines(summary: pd.DataFrame, metrics: tuple[str, ...] = ("precision", "recall", "f1")):
    """Score vs noise sigma; lines differ by dash and symbol as well as colour."""
    dashes = {"precision": "dot", "recall": "dash", "f1": "solid"}
    fig = go.Figure()
    for method in ("opencv", "dao"):
        rows = summary[summary.method == method].sort_values("noise_sigma")
        for metric in metrics:
            fig.add_trace(
                go.Scatter(
                    x=rows.noise_sigma,
                    y=rows[f"{metric}_mean"],
                    error_y={"type": "data", "array": rows[f"{metric}_std"]},
                    mode="lines+markers",
                    name=f"{theme.METHOD_LABELS[method]} {metric}",
                    line={"color": theme.METHOD_COLORS[method], "dash": dashes[metric]},
                    marker={"symbol": "circle" if method == "opencv" else "diamond"},
                )
            )
    fig.update_layout(xaxis_title="Gaussian gürültü σ [e⁻]", yaxis_title="Skor")
    return theme.style_figure(fig, "Gürültü seviyesine göre performans", height=420)
