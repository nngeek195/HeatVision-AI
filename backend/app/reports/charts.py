"""Chart and map images for PDF reports (matplotlib, rendered off-screen to PNG bytes).

Colours match the web app: the validated single-hue heat ramp for temperatures,
the validated blue-grey-red diverging ramp for changes, dataviz categorical slots
for multi-series charts. Text uses the app's ink colours, never series colours.
"""

from __future__ import annotations

import io
import math

import matplotlib

matplotlib.use("Agg")  # no display
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm  # noqa: E402

HEAT_RAMP = ["#febd9b", "#ff8f52", "#ea6a04", "#c15602", "#9a4300", "#6d3717"]
DIVERGING_RAMP = ["#1757ac", "#338ced", "#9dc8f7", "#efefef", "#f4b0a9", "#de5955", "#9d2b2b"]
SERIES = ["#257de0", "#f47230", "#00b894"]  # dataviz categorical slots 1-3, fixed order
INK, INK_SOFT, GRID = "#1e292f", "#4f5f69", "#e7e3e4"
WINE, SLATE = "#6b1d3a", "#2e3c45"

HEAT_CMAP = LinearSegmentedColormap.from_list("heat", HEAT_RAMP)
DIVERGING_CMAP = LinearSegmentedColormap.from_list("diverging", DIVERGING_RAMP)

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": "#c9c4c6", "axes.labelcolor": INK_SOFT,
    "xtick.color": INK_SOFT, "ytick.color": INK_SOFT, "axes.titlecolor": INK, "axes.titlesize": 9.5,
    "axes.spines.top": False, "axes.spines.right": False,
})


def to_unit(c: float, unit: str) -> float:
    return c * 9 / 5 + 32 if unit == "F" else c


def signed_delta_format(lo_c: float, hi_c: float, unit: str):
    """Formatter for temperature *changes* with enough decimals that colour-bar ticks never repeat."""
    span = (hi_c - lo_c) * (9 / 5 if unit == "F" else 1)
    digits = 1 if span >= 2 else 2 if span >= 0.2 else 3
    return lambda v: f"{v * 9 / 5 if unit == 'F' else v:+.{digits}f}"


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _tile_polys(tiles):
    return [[(t[0], t[1]), (t[2], t[1]), (t[2], t[3]), (t[0], t[3])] for t in tiles]


def heat_map(tiles: list[list[float]], value_index: int, *, label: str, value_format=lambda v: f"{v:.1f}",
             spots: dict | None = None, boundaries: list | None = None, diverging: bool = False,
             vmin: float | None = None, vmax: float | None = None, ax=None, colorbar: bool = True,
             title: str | None = None, size=(6.2, 5.4)) -> bytes | None:
    """Tile map. Returns PNG bytes, or draws into `ax` (small multiples) and returns None."""
    rows = [t for t in tiles if t[4 + value_index] is not None]
    values = [t[4 + value_index] for t in rows]
    own = ax is None
    if own:
        fig, ax = plt.subplots(figsize=size)
    lo = min(values) if vmin is None else vmin
    hi = max(values) if vmax is None else vmax
    if diverging:
        lim = max(abs(lo), abs(hi)) or 0.01
        norm, cmap = TwoSlopeNorm(vmin=-lim, vcenter=0, vmax=lim), DIVERGING_CMAP
    else:
        norm, cmap = Normalize(vmin=lo, vmax=hi if hi > lo else lo + 0.01), HEAT_CMAP
    coll = PolyCollection(_tile_polys(rows), array=values, cmap=cmap, norm=norm, linewidths=0, antialiased=False)
    ax.add_collection(coll)
    xs = [t[0] for t in rows] + [t[2] for t in rows]
    ys = [t[1] for t in rows] + [t[3] for t in rows]
    ax.set_xlim(min(xs), max(xs))
    ax.set_ylim(min(ys), max(ys))
    ax.set_aspect(1 / math.cos(math.radians((min(ys) + max(ys)) / 2)))
    ax.set_facecolor("#f2f2f0")
    ax.tick_params(labelsize=6.5)
    if own:
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")
    for b in boundaries or []:
        mid = (b["from_position"] + b["to_position"]) / 2
        if b["orientation"] == "east-west":
            ax.axhline(mid, color=INK, linestyle=(0, (2, 2)), linewidth=1.2)
        else:
            ax.axvline(mid, color=INK, linestyle=(0, (2, 2)), linewidth=1.2)
    for kind, colour in (("hot", WINE), ("cool", SLATE)):
        for s in (spots or {}).get(kind, []):
            ax.scatter(s["centroid"]["longitude"], s["centroid"]["latitude"], s=150, color=colour,
                       edgecolors="white", linewidths=1.5, zorder=5)
            ax.annotate(f"{'H' if kind == 'hot' else 'C'}{s['rank']}",
                        (s["centroid"]["longitude"], s["centroid"]["latitude"]), color="white",
                        fontsize=6.5, ha="center", va="center", fontweight="bold", zorder=6)
    if title:
        ax.set_title(title, fontsize=8 if not own else 9.5)
    if colorbar:
        cb = plt.colorbar(coll, ax=ax, fraction=0.046, pad=0.03)
        cb.set_label(label, color=INK_SOFT)
        cb.ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: value_format(v)))
        cb.outline.set_visible(False)
    return _png(fig) if own else None


def small_multiples(maps: list[tuple[str, list[list[float]]]], value_index: int, *, label: str,
                    value_format) -> bytes:
    """Several day maps on ONE shared colour scale so they can be compared."""
    allv = [t[4 + value_index] for _, tiles in maps for t in tiles if t[4 + value_index] is not None]
    lo, hi = min(allv), max(allv)
    n = len(maps)
    cols = min(n, 4)
    rows_n = math.ceil(n / cols)
    fig, axes = plt.subplots(rows_n, cols, figsize=(1.9 * cols + 0.8, 2.0 * rows_n + 0.4), squeeze=False)
    for ax in axes.flat[n:]:
        ax.axis("off")
    for ax, (name, tiles) in zip(axes.flat, maps, strict=False):  # axes may outnumber maps
        heat_map(tiles, value_index, label=label, vmin=lo, vmax=hi, ax=ax, colorbar=False, title=name)
        ax.set_xticks([])
        ax.set_yticks([])
    sm = plt.cm.ScalarMappable(norm=Normalize(vmin=lo, vmax=hi if hi > lo else lo + 0.01), cmap=HEAT_CMAP)
    cb = fig.colorbar(sm, ax=axes.ravel().tolist(), fraction=0.025, pad=0.02)
    cb.set_label(label, color=INK_SOFT)
    cb.ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: value_format(v)))
    cb.outline.set_visible(False)
    return _png(fig)


def histogram(values: list[float], *, label: str, unit_label: str, size=(6.2, 2.3)) -> bytes:
    fig, ax = plt.subplots(figsize=size)
    ax.hist(values, bins=30, color=SERIES[0], edgecolor="white", linewidth=0.6)
    ax.set_xlabel(f"{label} ({unit_label})")
    ax.set_ylabel("Tiles")
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    return _png(fig)


def line_chart(x_labels: list[str], series: list[tuple[str, list[float | None]]], *, y_label: str,
               size=(6.2, 2.5), y_limits=None) -> bytes:
    """Lines in fixed categorical order; legend only for 2+ series (dataviz rules). One y-axis."""
    if len(series) > len(SERIES):
        raise ValueError(f"line_chart supports at most {len(SERIES)} series")  # never drop a series silently
    fig, ax = plt.subplots(figsize=size)
    xs = range(len(x_labels))
    for (name, ys), colour in zip(series, SERIES, strict=False):
        ax.plot(xs, [float("nan") if y is None else y for y in ys], color=colour, linewidth=2,
                marker="o" if len(x_labels) <= 10 else None, markersize=4, label=name)
    step = max(1, len(x_labels) // 8)
    ax.set_xticks(list(xs)[::step])
    ax.set_xticklabels(x_labels[::step], fontsize=7)
    ax.set_ylabel(y_label)
    if y_limits:
        ax.set_ylim(*y_limits)
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    if len(series) > 1:
        # Above the plot area so it never covers data.
        ax.legend(frameon=False, fontsize=7.5, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=len(series),
                  borderaxespad=0.3, handlelength=1.6)
    return _png(fig)
