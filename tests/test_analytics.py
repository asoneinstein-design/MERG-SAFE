import pandas as pd
from marg_safe.analytics import analyse_trajectories


def test_spillover_and_candidate_close_pass():
    rows = []
    for i, t in enumerate([0.0, 0.2, 0.4, 0.6]):
        rows.append({"time_s": t, "track_id": 1, "class_name": "person", "x_m": i * 0.2 + 1, "y_m": 3.0})
        rows.append({"time_s": t, "track_id": 2, "class_name": "motorcycle", "x_m": i * 0.2 + 1, "y_m": 3.8})
    df = pd.DataFrame(rows)
    metrics, events = analyse_trajectories(df, [[0,2],[5,2],[5,5],[0,5]], close_pass_threshold_m=1.5)
    assert metrics["pedestrian_seconds_in_carriageway"] > 0
    assert metrics["close_pass_events"] == 1
    assert len(events) == 1
