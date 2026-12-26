from __future__ import annotations

from itertools import combinations
from typing import Any
import pandas as pd

from .geometry import build_ground_grid
from .continuity import measure_max_continuous_width
from .schema import Obstruction


def _active_obstructions(obstructions: list[Obstruction], t_s: float, excluded: set[str] | None = None) -> list[Obstruction]:
    excluded = excluded or set()
    return [o for o in obstructions if o.id not in excluded and o.confirmed and o.start_s <= t_s < o.end_s]


def compute_timeline(
    walking_polygon_xy: list[list[float]],
    obstructions: list[Obstruction],
    start_xy: list[float],
    end_xy: list[float],
    duration_s: float,
    required_width_m: float,
    grid_resolution_m: float = 0.10,
    window_s: float = 5.0,
    pair_analysis: bool = True,
    max_pairs: int = 30,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if duration_s <= 0 or window_s <= 0:
        raise ValueError("duration_s and window_s must be positive.")
    # Split at every known obstruction start/end boundary, then subdivide long
    # periods. This prevents a 5-second midpoint approximation from smearing
    # the time an obstruction was actually present.
    breakpoints = {0.0, float(duration_s)}
    for obs in obstructions:
        if 0.0 < obs.start_s < duration_s:
            breakpoints.add(float(obs.start_s))
        if 0.0 < obs.end_s < duration_s:
            breakpoints.add(float(obs.end_s))
    coarse = sorted(breakpoints)
    windows = []
    for left, right in zip(coarse[:-1], coarse[1:]):
        t = left
        while t < right - 1e-9:
            end_t = min(right, t + window_s)
            windows.append((t, end_t, (t + end_t) / 2.0, end_t - t))
            t = end_t

    rows: list[dict[str, Any]] = []
    for start_s, end_s, mid_s, dt_s in windows:
        active = _active_obstructions(obstructions, mid_s)
        grid = build_ground_grid(walking_polygon_xy, [o.polygon_xy for o in active], grid_resolution_m)
        result = measure_max_continuous_width(grid, start_xy, end_xy)
        rows.append({
            "start_s": start_s,
            "end_s": end_s,
            "mid_s": mid_s,
            "duration_s": dt_s,
            "active_obstructions": ",".join(o.id for o in active),
            "active_count": len(active),
            "max_clear_width_m": result.max_clear_width_m,
            "continuous_route": result.connected,
            "meets_required_width": result.connected and result.max_clear_width_m + 1e-6 >= required_width_m,
        })

    timeline = pd.DataFrame(rows)
    ranked: list[dict[str, Any]] = []

    # Single-obstruction counterfactuals.
    for obs in obstructions:
        restored_s = 0.0
        gains = []
        improved_windows = 0
        for _, row in timeline.iterrows():
            mid = float(row["mid_s"])
            if not (obs.confirmed and obs.start_s <= mid < obs.end_s and obs.id in str(row["active_obstructions"]).split(",")):
                continue
            active_without = _active_obstructions(obstructions, mid, {obs.id})
            grid_without = build_ground_grid(walking_polygon_xy, [o.polygon_xy for o in active_without], grid_resolution_m)
            alt = measure_max_continuous_width(grid_without, start_xy, end_xy)
            gain = alt.max_clear_width_m - float(row["max_clear_width_m"])
            gains.append(gain)
            if gain > grid_resolution_m * 0.25:
                improved_windows += 1
            if (not bool(row["meets_required_width"])) and alt.connected and alt.max_clear_width_m + 1e-6 >= required_width_m:
                restored_s += float(row["duration_s"])
        ranked.append({
            "fix_id": obs.id,
            "fix_type": "single_obstruction",
            "obstruction_ids": obs.id,
            "obstruction_label": obs.label,
            "compliant_path_minutes_restored": restored_s / 60.0,
            "mean_width_gain_m": float(sum(gains) / len(gains)) if gains else 0.0,
            "windows_improved": improved_windows,
            "recommendation": _recommendation(obs),
        })

    # Pair counterfactuals are examined only when at least two obstructions are present.
    if pair_analysis and len(obstructions) >= 2:
        all_pairs = list(combinations(obstructions, 2))[:max_pairs]
        for first, second in all_pairs:
            restored_s = 0.0
            gains = []
            improved_windows = 0
            for _, row in timeline.iterrows():
                mid = float(row["mid_s"])
                if not (first.start_s <= mid < first.end_s and second.start_s <= mid < second.end_s):
                    continue
                active_ids = set(str(row["active_obstructions"]).split(",")) if row["active_obstructions"] else set()
                if first.id not in active_ids or second.id not in active_ids:
                    continue
                active_without = _active_obstructions(obstructions, mid, {first.id, second.id})
                grid_without = build_ground_grid(walking_polygon_xy, [o.polygon_xy for o in active_without], grid_resolution_m)
                alt = measure_max_continuous_width(grid_without, start_xy, end_xy)
                gain = alt.max_clear_width_m - float(row["max_clear_width_m"])
                gains.append(gain)
                if gain > grid_resolution_m * 0.25:
                    improved_windows += 1
                if (not bool(row["meets_required_width"])) and alt.connected and alt.max_clear_width_m + 1e-6 >= required_width_m:
                    restored_s += float(row["duration_s"])
            ranked.append({
                "fix_id": f"{first.id}+{second.id}",
                "fix_type": "paired_obstructions",
                "obstruction_ids": f"{first.id},{second.id}",
                "obstruction_label": f"{first.label} + {second.label}",
                "compliant_path_minutes_restored": restored_s / 60.0,
                "mean_width_gain_m": float(sum(gains) / len(gains)) if gains else 0.0,
                "windows_improved": improved_windows,
                "recommendation": "Review both obstructions as a combined clearance action; verify ownership and lawful use before removal or relocation.",
            })

    ranking = pd.DataFrame(ranked)
    if not ranking.empty:
        ranking = ranking.sort_values(
            ["compliant_path_minutes_restored", "mean_width_gain_m", "windows_improved"],
            ascending=False,
        ).reset_index(drop=True)
        ranking.insert(0, "priority_rank", range(1, len(ranking) + 1))
    return timeline, ranking


def _recommendation(obs: Obstruction) -> str:
    label = (obs.category or "other").lower()
    mapping = {
        "parking": "Review parking management and protect the designated walking zone; do not recommend removal without site/legal review.",
        "vending": "Review MUZ allocation and organise vending so the continuous walking zone remains clear.",
        "utility": "Review relocation or redesign of the utility element with the responsible service agency.",
        "construction": "Review temporary works storage and require a protected pedestrian diversion or clear passage.",
        "rubble": "Arrange authorised clearance and verify surface restoration and accessibility.",
        "pole": "Review relocation or repositioning outside the required walking zone, subject to utility approval.",
    }
    return mapping.get(label, "Inspect the obstruction and determine whether it should be cleared, relocated or reorganised while preserving lawful use and pedestrian access.")
