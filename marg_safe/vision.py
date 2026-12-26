from __future__ import annotations

from pathlib import Path
import pandas as pd
import numpy as np
import cv2

COCO_NAMES = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


def track_video_yolo(
    video_path: str | Path,
    homography,
    target_fps: float = 3.0,
    model_path: str = "yolo26n.pt",
    tracker: str = "bytetrack.yaml",
    confidence: float = 0.25,
    annotation_image_size: list[int] | None = None,
) -> pd.DataFrame:
    """Optional YOLO26 + ByteTrack path. Model weights download on first use if not cached."""
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError("Optional vision dependencies are missing. Install requirements-vision.txt.") from exc

    model = YOLO(str(model_path))
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frame_step = max(1, int(round(fps / max(0.2, target_fps))))
    rows = []
    frame_index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_index % frame_step == 0:
            time_s = frame_index / fps
            inference_frame = frame
            if annotation_image_size and len(annotation_image_size) == 2:
                target_w, target_h = int(annotation_image_size[0]), int(annotation_image_size[1])
                if target_w > 0 and target_h > 0 and (frame.shape[1] != target_w or frame.shape[0] != target_h):
                    inference_frame = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_AREA)
            result = model.track(
                inference_frame,
                persist=True,
                tracker=tracker,
                conf=confidence,
                classes=list(COCO_NAMES),
                verbose=False,
            )[0]
            if result.boxes is not None and result.boxes.xyxy is not None:
                boxes = result.boxes.xyxy.cpu().numpy()
                cls_ids = result.boxes.cls.cpu().numpy().astype(int)
                confs = result.boxes.conf.cpu().numpy()
                ids = result.boxes.id
                ids_np = ids.cpu().numpy().astype(int) if ids is not None else [-1] * len(boxes)
                bottom_centres = []
                valid_meta = []
                for box, cls_id, conf, track_id in zip(boxes, cls_ids, confs, ids_np):
                    if track_id < 0:
                        continue
                    x1, y1, x2, y2 = [float(v) for v in box]
                    bottom_centres.append([(x1 + x2) / 2.0, y2])
                    valid_meta.append((cls_id, float(conf), int(track_id)))
                if bottom_centres:
                    projected = cv2.perspectiveTransform(
                        np.asarray(bottom_centres, dtype="float32").reshape(-1, 1, 2),
                        homography,
                    ).reshape(-1, 2)
                    for (cls_id, conf, track_id), (x_m, y_m) in zip(valid_meta, projected):
                        if cls_id in COCO_NAMES:
                            rows.append({
                                "time_s": time_s,
                                "frame_index": frame_index,
                                "track_id": track_id,
                                "class_name": COCO_NAMES[cls_id],
                                "confidence": conf,
                                "x_m": float(x_m),
                                "y_m": float(y_m),
                            })
        frame_index += 1
    cap.release()
    columns = ["time_s", "frame_index", "track_id", "class_name", "confidence", "x_m", "y_m"]
    return pd.DataFrame(rows, columns=columns)


def find_stationary_vehicle_candidates(
    tracks: pd.DataFrame,
    walking_zone_polygon_xy: list[list[float]],
    min_duration_s: float = 10.0,
    max_spread_m: float = 0.35,
) -> pd.DataFrame:
    """Flag vehicle tracks that appear persistently stationary inside the walking zone.

    This is a candidate list only. The reviewer must inspect the frame and trace the
    actual ground footprint before it becomes a confirmed obstruction.
    """
    from .geometry import point_in_polygon
    if tracks.empty:
        return pd.DataFrame(columns=["track_id", "class_name", "start_s", "end_s", "duration_s", "spread_m", "review_status"])
    vehicles = tracks[tracks["class_name"].isin(["motorcycle", "bicycle", "car", "bus", "truck"])].copy()
    candidates = []
    for tid, group in vehicles.groupby("track_id"):
        group = group.sort_values("time_s")
        inside = group[group.apply(lambda r: point_in_polygon([r.x_m, r.y_m], walking_zone_polygon_xy), axis=1)]
        if len(inside) < 2:
            continue
        duration = float(inside.time_s.max() - inside.time_s.min())
        x_med, y_med = float(inside.x_m.median()), float(inside.y_m.median())
        spread = float((((inside.x_m - x_med) ** 2 + (inside.y_m - y_med) ** 2) ** 0.5).max())
        if duration >= min_duration_s and spread <= max_spread_m:
            candidates.append({
                "track_id": tid,
                "class_name": str(inside.class_name.iloc[0]),
                "start_s": float(inside.time_s.min()),
                "end_s": float(inside.time_s.max()),
                "duration_s": duration,
                "spread_m": spread,
                "review_status": "candidate_only_trace_ground_footprint_manually",
            })
    return pd.DataFrame(candidates)
