from __future__ import annotations

from collections import defaultdict
import pandas as pd

from .geometry import point_in_polygon


def analyse_trajectories(
    tracks: pd.DataFrame,
    carriageway_polygon_xy: list[list[float]],
    crossing_zones_xy: list[list[list[float]]] | None = None,
    close_pass_threshold_m: float = 1.5,
    max_track_gap_s: float = 1.0,
) -> tuple[dict, pd.DataFrame]:
    """Analyse already-projected ground-plane tracks.

    Required columns: time_s, track_id, class_name, x_m, y_m.
    The close-pass measure is minimum simultaneous separation, not a universal safety boundary.
    """
    required = {"time_s", "track_id", "class_name", "x_m", "y_m"}
    missing = required - set(tracks.columns)
    if missing:
        raise ValueError(f"Trajectory CSV is missing columns: {sorted(missing)}")
    if tracks.empty:
        return {"pedestrian_seconds_in_carriageway": 0.0, "pedestrian_tracks_observed": 0, "spillover_seconds_per_100_pedestrian_tracks": 0.0, "close_pass_events": 0}, pd.DataFrame()

    data = tracks.copy()
    data["time_s"] = pd.to_numeric(data["time_s"], errors="coerce")
    for c in ["x_m", "y_m"]:
        data[c] = pd.to_numeric(data[c], errors="coerce")
    data = data.dropna(subset=["time_s", "track_id", "class_name", "x_m", "y_m"])
    crossings = crossing_zones_xy or []
    data["class_name"] = data["class_name"].astype(str).str.lower()
    data = data.sort_values(["track_id", "time_s"])

    pedestrian_seconds = 0.0
    pedestrian_ids = data.loc[data["class_name"].isin(["person", "pedestrian"]), "track_id"].unique()
    spillover_records = []
    for tid in pedestrian_ids:
        g = data[(data.track_id == tid) & data.class_name.isin(["person", "pedestrian"])].sort_values("time_s")
        rows = list(g.itertuples(index=False))
        seconds = 0.0
        for a, b in zip(rows[:-1], rows[1:]):
            dt = float(b.time_s - a.time_s)
            if 0 < dt <= max_track_gap_s:
                p1 = [float(a.x_m), float(a.y_m)]
                p2 = [float(b.x_m), float(b.y_m)]
                in_road = point_in_polygon(p1, carriageway_polygon_xy) and point_in_polygon(p2, carriageway_polygon_xy)
                in_crossing = any(point_in_polygon(p1, z) and point_in_polygon(p2, z) for z in crossings)
                if in_road and not in_crossing:
                    seconds += dt
        pedestrian_seconds += seconds
        if seconds > 0:
            spillover_records.append({"track_id": tid, "carriageway_seconds": seconds})

    # A passage is a unique pedestrian track in the observed clip. A site-specific passage rule may be added later.
    pedestrian_tracks_observed = int(len(pedestrian_ids))
    rate = (pedestrian_seconds / pedestrian_tracks_observed * 100.0) if pedestrian_tracks_observed else 0.0

    # Synchronized minimum separation for pedestrian–motorcycle pairs.
    people = data[data.class_name.isin(["person", "pedestrian"])].copy()
    bikes = data[data.class_name.isin(["motorcycle", "motorbike", "scooter"])] .copy()
    events = []
    for pid, pg in people.groupby("track_id"):
        for mid, mg in bikes.groupby("track_id"):
            joined = pg[["time_s", "x_m", "y_m"]].merge(
                mg[["time_s", "x_m", "y_m"]], on="time_s", suffixes=("_p", "_m")
            )
            if joined.empty:
                continue
            joined["in_carriageway"] = joined.apply(
                lambda r: point_in_polygon([r.x_m_p, r.y_m_p], carriageway_polygon_xy), axis=1
            )
            joined = joined[joined.in_carriageway]
            if joined.empty:
                continue
            joined["separation_m"] = ((joined.x_m_p - joined.x_m_m) ** 2 + (joined.y_m_p - joined.y_m_m) ** 2) ** 0.5
            min_row = joined.loc[joined.separation_m.idxmin()]
            if float(min_row.separation_m) < close_pass_threshold_m:
                events.append({
                    "pedestrian_track_id": pid,
                    "motorcycle_track_id": mid,
                    "time_s": float(min_row.time_s),
                    "minimum_simultaneous_separation_m": float(min_row.separation_m),
                    "screen_threshold_m": close_pass_threshold_m,
                    "review_status": "candidate_close_pass_manual_review_required",
                })
    event_df = pd.DataFrame(events)
    metrics = {
        "pedestrian_seconds_in_carriageway": pedestrian_seconds,
        "pedestrian_tracks_observed": pedestrian_tracks_observed,
        "spillover_seconds_per_100_pedestrian_tracks": rate,
        "close_pass_events": int(len(event_df)),
        "close_pass_threshold_m": close_pass_threshold_m,
        "interpretation": "Descriptive video measures. Candidate close-pass screening is not a universal safe/unsafe boundary and does not prove crash causation.",
    }
    return metrics, event_df
