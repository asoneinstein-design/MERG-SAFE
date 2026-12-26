from __future__ import annotations

from pathlib import Path
import cv2
import pandas as pd

from .geometry import compute_homography
from .ranking import compute_timeline
from .analytics import analyse_trajectories
from .schema import SiteConfig


def video_metadata(video_path: str | Path) -> dict:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    return {"fps": fps, "frame_count": frames, "duration_s": frames / fps if fps > 0 else 0, "width": width, "height": height}


def run_geometric_audit(video_path: str | Path, site: SiteConfig, window_s: float = 5.0, pair_analysis: bool = True):
    errors = site.validate()
    if errors:
        raise ValueError("Site configuration errors:\n- " + "\n- ".join(errors))
    meta = video_metadata(video_path)
    homography = compute_homography(site.image_points, site.world_points)
    timeline, ranking = compute_timeline(
        walking_polygon_xy=site.walking_zone_xy,
        obstructions=site.obstructions,
        start_xy=site.start_portal_xy,
        end_xy=site.end_portal_xy,
        duration_s=meta["duration_s"],
        required_width_m=site.required_clear_width_m,
        grid_resolution_m=site.grid_resolution_m,
        window_s=window_s,
        pair_analysis=pair_analysis,
    )
    summary = {
        "site_id": site.site_id,
        "site_name": site.site_name,
        "video": meta,
        "required_clear_width_m": site.required_clear_width_m,
        "required_width_reference": site.required_width_reference,
        "windows_analysed": int(len(timeline)),
        "share_time_meeting_width_pct": float(timeline.meets_required_width.mean() * 100.0) if len(timeline) else 0.0,
        "median_max_clear_width_m": float(timeline.max_clear_width_m.median()) if len(timeline) else 0.0,
        "minimum_max_clear_width_m": float(timeline.max_clear_width_m.min()) if len(timeline) else 0.0,
        "homography": homography.tolist(),
        "status": "geometry_only_until_tracks_are_analysed",
    }
    return summary, timeline, ranking, homography


def run_track_analytics(tracks_csv: str | Path, site: SiteConfig, close_pass_threshold_m: float = 1.5):
    tracks = pd.read_csv(tracks_csv)
    return analyse_trajectories(
        tracks,
        carriageway_polygon_xy=site.carriageway_xy,
        crossing_zones_xy=site.crossing_zones_xy,
        close_pass_threshold_m=close_pass_threshold_m,
    )
