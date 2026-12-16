"""Derived analytics computed from measured FortyGuard tiles (no API calls, no credits).

Everything here is *derived*: it re-arranges FortyGuard's tile values, it never
creates new measurements.

- Grid: tiles are ~uniform 100 m cells; each is assigned a (row, col) index from
  its south-west corner so neighbours can be found.
- Hot / cool spots: tiles at or above the 90th percentile (or at or below the 10th)
  of the selected value, grouped into 4-connected clusters, ranked by "excess":
  sum over the cluster of (tile value - area mean), i.e. size x how much warmer.
- Data boundaries: a straight row/column line across which nearly every pair of
  neighbouring tiles jumps in the same direction, far more than the typical
  neighbour-to-neighbour difference. Such lines are usually artefacts of the
  underlying gridded model, not real urban heat edges, so they are flagged.
"""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from typing import Any

HOT_PERCENTILE = 90
COOL_PERCENTILE = 10
MIN_CLUSTER_TILES = 3          # ignore specks smaller than ~0.03 km²
MAX_CLUSTERS = 5
BOUNDARY_FACTOR = 6.0          # step vs typical neighbour difference
BOUNDARY_MIN_STEP_C = 0.15     # ignore sub-0.15 °C steps entirely
BOUNDARY_CONSISTENCY = 0.7     # share of tile pairs that must jump the same way
MAX_TILES_PER_CLUSTER = 400    # cap geometry sent to the browser
WEAK_SPOT = 0.3                # a spot within 0.3 (°C / units) of the area mean is "weak";
                               # if every spot is weak the map is flagged low-contrast


def percentile(sorted_vals: list[float], p: float) -> float:
    """Linear-interpolated percentile of an already sorted list."""
    if not sorted_vals:
        raise ValueError("no values")
    k = (len(sorted_vals) - 1) * p / 100
    lo, hi = math.floor(k), math.ceil(k)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


class TileGrid:
    """Index compact tiles ([w, s, e, n, *values]) on FortyGuard's own row/column grid.

    The tiles are ~100 m cells on a grid that is very slightly rotated relative to
    longitude/latitude (offsets drift by about one tile over ~80 rows), so rounding
    positions against one origin would merge neighbours. Instead each tile's real
    east and north neighbours are found geometrically, and (row, col) indices are
    assigned by walking those links (breadth-first), which follows the true grid.
    """

    def __init__(self, tiles: list[list[float | None]], value_index: int) -> None:
        items = [t for t in tiles if t[4 + value_index] is not None]
        self.dx = statistics.median(t[2] - t[0] for t in items)
        self.dy = statistics.median(t[3] - t[1] for t in items)
        self.x0 = min(t[0] for t in items)
        self.y0 = min(t[1] for t in items)
        centres = [((t[0] + t[2]) / 2, (t[1] + t[3]) / 2) for t in items]

        buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
        for i, (cx, cy) in enumerate(centres):
            buckets[(math.floor((cx - self.x0) / self.dx), math.floor((cy - self.y0) / self.dy))].append(i)

        def find(i: int, ddx: int, ddy: int) -> int | None:
            cx, cy = centres[i]
            bx, by = math.floor((cx - self.x0) / self.dx), math.floor((cy - self.y0) / self.dy)
            best, best_d = None, None
            for gx in range(bx + ddx - 1, bx + ddx + 2):
                for gy in range(by + ddy - 1, by + ddy + 2):
                    for j in buckets.get((gx, gy), ()):
                        ox, oy = centres[j][0] - cx, centres[j][1] - cy
                        along, across = (ox / self.dx, oy / self.dy) if ddx else (oy / self.dy, ox / self.dx)
                        if 0.5 < along < 1.5 and abs(across) < 0.5:
                            d = abs(along - 1) + abs(across)
                            if best_d is None or d < best_d:
                                best, best_d = j, d
            return best

        east = {i: find(i, 1, 0) for i in range(len(items))}
        north = {i: find(i, 0, 1) for i in range(len(items))}
        links: dict[int, list[tuple[int, int, int]]] = defaultdict(list)  # i -> (j, dr, dc)
        for i, j in east.items():
            if j is not None:
                links[i].append((j, 0, 1))
                links[j].append((i, 0, -1))
        for i, j in north.items():
            if j is not None:
                links[i].append((j, 1, 0))
                links[j].append((i, -1, 0))

        index: dict[int, tuple[int, int]] = {}
        for seed in range(len(items)):  # breadth-first over each connected patch
            if seed in index:
                continue
            cx, cy = centres[seed]
            index[seed] = (round((cy - self.y0) / self.dy - 0.5), round((cx - self.x0) / self.dx - 0.5))
            queue = [seed]
            while queue:
                i = queue.pop()
                r, c = index[i]
                for j, dr, dc in links[i]:
                    if j not in index:
                        index[j] = (r + dr, c + dc)
                        queue.append(j)

        self.cells: dict[tuple[int, int], dict[str, Any]] = {}
        self.collisions = 0
        for i, key in index.items():
            if key in self.cells:
                self.collisions += 1
                continue
            self.cells[key] = {"box": items[i][:4], "value": float(items[i][4 + value_index]),
                               "centre": centres[i]}

    def neighbours(self, key: tuple[int, int]):
        r, c = key
        for k in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if k in self.cells:
                yield k


def _clusters(grid: TileGrid, members: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    seen: set[tuple[int, int]] = set()
    groups = []
    for start in members:
        if start in seen:
            continue
        stack, group = [start], []
        seen.add(start)
        while stack:
            key = stack.pop()
            group.append(key)
            for nb in grid.neighbours(key):
                if nb in members and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        groups.append(group)
    return groups


def _describe(grid: TileGrid, group: list[tuple[int, int]], area_mean: float, rank: int,
              tile_km2: float) -> dict[str, Any]:
    vals = [grid.cells[k]["value"] for k in group]
    boxes = [grid.cells[k]["box"] for k in group]
    west = min(b[0] for b in boxes)
    south = min(b[1] for b in boxes)
    east = max(b[2] for b in boxes)
    north = max(b[3] for b in boxes)
    # centroid of tile centres
    lon = statistics.fmean((b[0] + b[2]) / 2 for b in boxes)
    lat = statistics.fmean((b[1] + b[3]) / 2 for b in boxes)
    mean = statistics.fmean(vals)
    return {
        "rank": rank,
        "n_tiles": len(group),
        "area_km2": round(len(group) * tile_km2, 3),
        "mean": round(mean, 2),
        "peak": round(max(vals), 2) if mean >= area_mean else round(min(vals), 2),
        "difference_from_area_mean": round(mean - area_mean, 2),
        "centroid": {"latitude": round(lat, 6), "longitude": round(lon, 6)},
        "bounds": [west, south, east, north],
        "rows": [min(k[0] for k in group), max(k[0] for k in group)],
        "cols": [min(k[1] for k in group), max(k[1] for k in group)],
        "tiles": boxes[:MAX_TILES_PER_CLUSTER],
    }


def _spots(grid: TileGrid, threshold: float, hot: bool, area_mean: float,
           tile_km2: float) -> list[dict[str, Any]]:
    members = {k for k, cell in grid.cells.items()
               if (cell["value"] >= threshold if hot else cell["value"] <= threshold)}
    groups = [g for g in _clusters(grid, members) if len(g) >= MIN_CLUSTER_TILES]
    sign = 1 if hot else -1
    groups.sort(key=lambda g: sum(sign * (grid.cells[k]["value"] - area_mean) for k in g),
                reverse=True)
    return [_describe(grid, g, area_mean, i + 1, tile_km2) for i, g in enumerate(groups[:MAX_CLUSTERS])]


def _boundaries(grid: TileGrid) -> list[dict[str, Any]]:
    """Straight transition bands across which neighbouring tiles jump consistently.

    A grid line qualifies when the mean step across it is at least
    max(BOUNDARY_FACTOR x typical neighbour difference, BOUNDARY_MIN_STEP) and at
    least BOUNDARY_CONSISTENCY of the tile pairs jump the same way. Adjacent
    qualifying lines with the same direction are merged into one band.
    """
    all_diffs = []
    for (r, c), cell in grid.cells.items():
        for k in ((r + 1, c), (r, c + 1)):
            if k in grid.cells:
                all_diffs.append(abs(grid.cells[k]["value"] - cell["value"]))
    if not all_diffs:
        return []
    typical = statistics.median(all_diffs)
    min_step = max(BOUNDARY_FACTOR * typical, BOUNDARY_MIN_STEP_C)

    bands = []
    for axis in ("row", "col"):
        by_line: dict[int, list[tuple[float, float]]] = defaultdict(list)  # line -> (step, midpoint)
        for (r, c), cell in grid.cells.items():
            nb = (r + 1, c) if axis == "row" else (r, c + 1)
            if nb in grid.cells:
                other = grid.cells[nb]
                coord = 1 if axis == "row" else 0  # latitude for rows, longitude for cols
                mid = (cell["centre"][coord] + other["centre"][coord]) / 2
                by_line[r if axis == "row" else c].append((other["value"] - cell["value"], mid))
        lines = []
        for line, pairs in by_line.items():
            if len(pairs) < 10:
                continue
            steps = [p[0] for p in pairs]
            mean_step = statistics.fmean(steps)
            consistency = sum(1 for d in steps if d * mean_step > 0 and abs(d) >= min_step / 2) / len(steps)
            if abs(mean_step) >= min_step and consistency >= BOUNDARY_CONSISTENCY:
                lines.append({"index": line, "step": mean_step, "consistency": consistency,
                              "position": statistics.fmean(p[1] for p in pairs), "pairs": len(pairs)})
        lines.sort(key=lambda x: x["index"])
        current: list[dict] = []
        for line in lines + [None]:
            if line and current and line["index"] == current[-1]["index"] + 1 \
                    and (line["step"] > 0) == (current[-1]["step"] > 0):
                current.append(line)
                continue
            if current:
                positions = [x["position"] for x in current]
                bands.append({
                    "orientation": "east-west" if axis == "row" else "north-south",
                    "axis": axis,
                    "first_index": current[0]["index"],
                    "last_index": current[-1]["index"],
                    "from_position": round(min(positions), 6),  # latitude (east-west) or longitude
                    "to_position": round(max(positions), 6),
                    "width_tiles": len(current),
                    "total_step": round(sum(x["step"] for x in current), 3),  # crossing north/east
                    "min_consistency": round(min(x["consistency"] for x in current), 2),
                    "pairs_per_line": min(x["pairs"] for x in current),
                    "typical_neighbour_difference": round(typical, 3),
                })
            current = [line] if line else []
    bands.sort(key=lambda b: abs(b["total_step"]), reverse=True)
    return bands


def analyse(compact: dict[str, Any], field: str) -> dict[str, Any]:
    """Hot/cool spots and data-boundary flags for one value field of a compact heatmap."""
    if field not in compact["fields"]:
        raise ValueError(f"field must be one of {compact['fields']}")
    grid = TileGrid(compact["tiles"], compact["fields"].index(field))
    values = sorted(cell["value"] for cell in grid.cells.values())
    if len(values) < 10:
        raise ValueError("too few tiles to analyse")
    area_mean = statistics.fmean(values)
    tile_km2 = (compact.get("granularity_m") or 100) ** 2 / 1_000_000
    hot_t = percentile(values, HOT_PERCENTILE)
    cool_t = percentile(values, COOL_PERCENTILE)
    hot = _spots(grid, hot_t, True, area_mean, tile_km2)
    cool = _spots(grid, cool_t, False, area_mean, tile_km2)
    boundaries = _boundaries(grid)

    for spot in hot + cool:  # warn when a spot touches a suspected boundary band
        spot["touches_data_boundary"] = any(
            (b["axis"] == "row" and spot["rows"][0] - 1 <= b["last_index"]
             and b["first_index"] <= spot["rows"][1])
            or (b["axis"] == "col" and spot["cols"][0] - 1 <= b["last_index"]
                and b["first_index"] <= spot["cols"][1])
            for b in boundaries
        )
    for spot in hot + cool:
        spot["weak"] = abs(spot["difference_from_area_mean"]) < WEAK_SPOT
    contrast = hot_t - cool_t
    low_contrast = all(spot["weak"] for spot in hot + cool)
    return {
        "cache_key": compact["cache_key"],
        "field": field,
        "units": compact["units"],
        "provenance": "derived",
        "method": {
            "hot_threshold": round(hot_t, 2), "hot_percentile": HOT_PERCENTILE,
            "cool_threshold": round(cool_t, 2), "cool_percentile": COOL_PERCENTILE,
            "min_cluster_tiles": MIN_CLUSTER_TILES, "connectivity": "4-neighbour",
            "ranking": "sum of (tile value - area mean) over the cluster",
            "weak_spot_threshold": WEAK_SPOT,
        },
        "area_mean": round(area_mean, 2),
        "n_tiles": len(values),
        "contrast_p90_p10": round(contrast, 3),
        "low_contrast": low_contrast,
        "hotspots": hot,
        "coolspots": cool,
        "data_boundaries": boundaries,
    }


def compare(a: dict[str, Any], b: dict[str, Any], field: str) -> dict[str, Any]:
    """Change from map A to map B (same area): summary deltas and per-tile differences."""
    if a.get("aoi") != b.get("aoi"):
        raise ValueError("maps cover different areas")
    if field not in a["fields"] or field not in b["fields"]:
        raise ValueError("field not present in both maps")
    ia, ib = a["fields"].index(field), b["fields"].index(field)
    index_b = {tuple(t[:4]): t[4 + ib] for t in b["tiles"]}
    diffs = []
    for t in a["tiles"]:
        vb = index_b.get(tuple(t[:4]))
        va = t[4 + ia]
        if vb is not None and va is not None:
            diffs.append(t[:4] + [round(vb - va, 2)])

    def summary(compact, i):
        vals = [t[4 + i] for t in compact["tiles"] if t[4 + i] is not None]
        return {"min": min(vals), "mean": round(statistics.fmean(vals), 2), "max": max(vals),
                "n_tiles": len(vals)}

    sa, sb = summary(a, ia), summary(b, ib)
    d_vals = [d[4] for d in diffs]
    return {
        "provenance": "derived",
        "field": field,
        "a": {"cache_key": a["cache_key"], "date_time": a.get("date_time"), **sa},
        "b": {"cache_key": b["cache_key"], "date_time": b.get("date_time"), **sb},
        "change": {k: round(sb[k] - sa[k], 2) for k in ("min", "mean", "max")},
        "matched_tiles": len(diffs),
        "difference_stats": ({"min": min(d_vals), "mean": round(statistics.fmean(d_vals), 2),
                              "max": max(d_vals)} if d_vals else None),
        "difference_tiles": diffs,  # [w, s, e, n, B - A]
    }
