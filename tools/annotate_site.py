#!/usr/bin/env python3
"""OpenCV click-to-map helper for MARG-SAFE site configuration.

Run: python tools/annotate_site.py --video path/to/clip.mp4 --output config/site.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import cv2
import numpy as np

from marg_safe.geometry import compute_homography, project_points

HELP = """
MARG-SAFE SITE ANNOTATOR

Keys:
  1  Calibrate: click four non-collinear ground-plane points, then enter their
     measured world coordinates in the terminal (x,y pairs in metres).
  2  Draw the REQUIRED WALKING ZONE polygon; press Enter to finish.
  3  Draw the CARRIAGEWAY polygon; press Enter to finish.
  4  Draw the MUZ polygon (optional); press Enter to finish.
  5  Draw one CROSSING polygon (optional); press Enter to finish.
  6  Set START portal point (click once).
  7  Set END portal point (click once).
  8  Draw an OBSTRUCTION ground-footprint polygon; press Enter, then answer prompts.
  u  Undo last current click.
  c  Clear current polygon/points.
  s  Save JSON and exit.
  q  Quit without saving.

Important: trace the object's GROUND FOOTPRINT, not its full visible bounding box.
For the walking zone, trace the area pedestrians are meant to use, not the entire
footpath/MUZ/frontage strip. The two portal points should sit inside the mapped segment, at least about half the
required route width away from the segment end caps; they should not sit on outer boundaries.
"""

class Annotator:
    def __init__(self, frame: np.ndarray, video_duration: float, output: Path, site_id: str, site_name: str, initial_site: dict | None = None):
        self.frame = frame
        self.display = frame.copy()
        self.h, self.w = frame.shape[:2]
        self.video_duration = video_duration
        self.output = output
        self.site = initial_site or {
            "site_id": site_id,
            "site_name": site_name,
            "video_fps_hint": 0.0,
            "annotation_image_size": [int(frame.shape[1]), int(frame.shape[0])],
            "audit": {"grid_resolution_m": 0.10, "required_clear_width_m": 0.0, "window_s": 5.0},
            "calibration": {"image_points": [], "world_points": []},
            "zones": {"walking_zone_xy": [], "carriageway_xy": [], "muz_xy": [], "crossing_zones_xy": []},
            "portals": {"start_xy": [], "end_xy": []},
            "obstructions": [],
            "notes": "Confirm site-specific required walking width against applicable guidance and field conditions.",
        }
        if self.site.get("annotation_image_size") != [int(frame.shape[1]), int(frame.shape[0])]:
            raise ValueError("Existing site map image size differs from this annotator frame. Use the same video, resolution and display scaling.")
        self.mode = "idle"
        self.current: list[list[float]] = []
        self.calibration_done = len(self.site.get("calibration", {}).get("image_points", [])) == 4
        self.message = "Existing site map loaded. Press 8 to add another obstruction, or s to save."

    def on_mouse(self, event, x, y, flags, userdata):
        if event == cv2.EVENT_LBUTTONDOWN and self.mode != "idle":
            self.current.append([float(x), float(y)])

    def homography(self):
        cal = self.site["calibration"]
        if len(cal["image_points"]) != 4:
            raise ValueError("Calibrate four image points first (key 1).")
        return compute_homography(cal["image_points"], cal["world_points"])

    def world(self, pts):
        return project_points(pts, self.homography()).round(4).tolist()

    def draw(self):
        canvas = self.frame.copy()
        cal = self.site["calibration"].get("image_points", [])
        for p in cal:
            cv2.circle(canvas, tuple(np.int32(p)), 7, (255, 200, 0), -1)
        layers = [
            ("walking_zone_xy", (0, 220, 0), "WALK"),
            ("carriageway_xy", (0, 120, 255), "ROAD"),
            ("muz_xy", (255, 200, 0), "MUZ"),
        ]
        H = None
        try:
            if self.calibration_done:
                H = self.homography()
        except Exception:
            H = None
        if H is not None:
            for key, color, label in layers:
                pts = self.site["zones"].get(key, [])
                if len(pts) >= 3:
                    inv = np.linalg.inv(H)
                    pix = cv2.perspectiveTransform(np.asarray(pts, np.float32).reshape(-1,1,2), inv).reshape(-1,2).astype(np.int32)
                    cv2.polylines(canvas, [pix], True, color, 2)
                    cv2.putText(canvas, label, tuple(pix[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            for poly in self.site["zones"].get("crossing_zones_xy", []):
                pix = cv2.perspectiveTransform(np.asarray(poly, np.float32).reshape(-1,1,2), np.linalg.inv(H)).reshape(-1,2).astype(np.int32)
                cv2.polylines(canvas, [pix], True, (255, 0, 255), 2)
            for obs in self.site.get("obstructions", []):
                pix = cv2.perspectiveTransform(np.asarray(obs["polygon_xy"], np.float32).reshape(-1,1,2), np.linalg.inv(H)).reshape(-1,2).astype(np.int32)
                cv2.polylines(canvas, [pix], True, (0, 0, 255), 2)
                cv2.putText(canvas, obs["id"], tuple(pix[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,0,255), 2)
            for key, color in [("start_xy", (255,255,255)), ("end_xy", (0,255,255))]:
                p = self.site["portals"].get(key, [])
                if len(p) == 2:
                    pix = cv2.perspectiveTransform(np.asarray([p], np.float32).reshape(-1,1,2), np.linalg.inv(H)).reshape(-1,2)[0].astype(int)
                    cv2.circle(canvas, tuple(pix), 8, color, -1)
        if self.current:
            pts = np.asarray(self.current, dtype=np.int32).reshape(-1,1,2)
            for p in self.current:
                cv2.circle(canvas, tuple(np.int32(p)), 5, (255,255,255), -1)
            if len(self.current) > 1:
                cv2.polylines(canvas, [pts], False, (255,255,255), 2)
        overlay = f"MODE: {self.mode.upper()} | {self.message}"
        cv2.rectangle(canvas, (0,0), (self.w, 34), (20,20,20), -1)
        cv2.putText(canvas, overlay[:135], (10,23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 1, cv2.LINE_AA)
        return canvas

    def finish_calibration(self):
        if len(self.current) != 4:
            self.message = f"Calibration needs exactly 4 clicks; current: {len(self.current)}."
            return
        print("\nEnter four matching ground-plane coordinates in metres, in the SAME order as clicked.")
        print("Example for a measured rectangle: 0,0; 8,0; 8,2; 0,2")
        while True:
            raw = input("World coordinates x,y; x,y; x,y; x,y: ").strip()
            try:
                pts = [[float(v.strip()) for v in pair.split(",")] for pair in raw.split(";")]
                if len(pts) != 4 or any(len(p) != 2 for p in pts):
                    raise ValueError
                compute_homography(self.current, pts)
                self.site["calibration"] = {"image_points": self.current.copy(), "world_points": pts}
                self.current = []
                self.calibration_done = True
                self.mode = "idle"
                self.message = "Calibration saved. Draw walking zone with key 2."
                return
            except Exception:
                print("Invalid or degenerate coordinates. Please enter four valid x,y pairs.")

    def finish_polygon(self):
        if len(self.current) < 3:
            self.message = "A polygon needs at least 3 clicks. Press c to clear and retry."
            return
        try:
            world_pts = self.world(self.current)
        except Exception as exc:
            self.message = str(exc)
            return
        mode = self.mode
        if mode == "walking":
            self.site["zones"]["walking_zone_xy"] = world_pts
        elif mode == "carriageway":
            self.site["zones"]["carriageway_xy"] = world_pts
        elif mode == "muz":
            self.site["zones"]["muz_xy"] = world_pts
        elif mode == "crossing":
            self.site["zones"]["crossing_zones_xy"].append(world_pts)
        elif mode == "obstruction":
            idx = len(self.site["obstructions"]) + 1
            print("\nObstruction details")
            label = input("Label (e.g. parked two-wheeler): ").strip() or f"Obstruction {idx}"
            category = input("Category [parking/vending/utility/construction/rubble/pole/other]: ").strip().lower() or "other"
            try:
                start_s = float(input("Start time in clip seconds [0]: ").strip() or 0)
                end_s = float(input(f"End time in clip seconds [{self.video_duration:.1f}]: ").strip() or self.video_duration)
            except ValueError:
                start_s, end_s = 0.0, self.video_duration
            self.site["obstructions"].append({
                "id": f"O{idx}", "label": label, "category": category,
                "polygon_xy": world_pts, "start_s": start_s, "end_s": end_s,
                "confirmed": True, "source": "manual", "notes": "Ground footprint manually traced by site reviewer."
            })
        self.current = []
        self.mode = "idle"
        self.message = f"Saved {mode} polygon. Continue with the next mapping step."

    def loop(self):
        cv2.namedWindow("MARG-SAFE Site Annotator", cv2.WINDOW_NORMAL)
        cv2.setMouseCallback("MARG-SAFE Site Annotator", self.on_mouse)
        print(HELP)
        while True:
            cv2.imshow("MARG-SAFE Site Annotator", self.draw())
            key = cv2.waitKey(30) & 0xFF
            if key == ord('1'):
                self.mode, self.current = "calibration", []
                self.message = "Click exactly four ground-plane control points."
            elif key in [13, 10] and self.mode == "calibration":
                self.finish_calibration()
            elif key in [13, 10] and self.mode in {"walking", "carriageway", "muz", "crossing", "obstruction"}:
                self.finish_polygon()
            elif key == ord('2'):
                self.mode, self.current = "walking", []
                self.message = "Click walking-zone boundary vertices; Enter to finish."
            elif key == ord('3'):
                self.mode, self.current = "carriageway", []
                self.message = "Click carriageway boundary vertices; Enter to finish."
            elif key == ord('4'):
                self.mode, self.current = "muz", []
                self.message = "Click MUZ boundary vertices; Enter to finish."
            elif key == ord('5'):
                self.mode, self.current = "crossing", []
                self.message = "Click one crossing-zone polygon; Enter to finish."
            elif key == ord('6'):
                self.mode, self.current = "start_portal", []
                self.message = "Click start portal once."
            elif key == ord('7'):
                self.mode, self.current = "end_portal", []
                self.message = "Click end portal once."
            elif key == ord('8'):
                self.mode, self.current = "obstruction", []
                self.message = "Trace one obstruction ground footprint; Enter to finish."
            elif key == ord('u') and self.current:
                self.current.pop()
            elif key == ord('c'):
                self.current = []
            elif key == ord('s'):
                self.save()
                break
            elif key == ord('q'):
                print("Quit without saving.")
                break
            elif self.mode in {"start_portal", "end_portal"} and len(self.current) >= 1:
                try:
                    p = self.world(self.current[:1])[0]
                    key_name = "start_xy" if self.mode == "start_portal" else "end_xy"
                    self.site["portals"][key_name] = p
                    self.current = []
                    self.mode = "idle"
                    self.message = f"{key_name} saved."
                except Exception as exc:
                    self.message = str(exc)
        cv2.destroyAllWindows()

    def save(self):
        current = float(self.site["audit"].get("required_clear_width_m", 0.0))
        if current <= 0:
            while True:
                raw = input("Required clear walking width for this site in metres (verify the applicable IRC:103-2022 provision): ").strip()
                try:
                    width = float(raw)
                    if width > 0:
                        self.site["audit"]["required_clear_width_m"] = width
                        break
                except ValueError:
                    pass
                print("Enter a positive width in metres. Do not guess this value.")
        reference = input("Width criterion reference / site classification (e.g. IRC:103-2022, applicable land-use category): ").strip()
        self.site["audit"]["required_width_reference"] = reference or "Not recorded - verify before interpreting compliance"
        self.output.parent.mkdir(parents=True, exist_ok=True)
        with open(self.output, "w", encoding="utf-8") as f:
            json.dump(self.site, f, indent=2)
        print(f"Saved site configuration: {self.output}")


def main():
    parser = argparse.ArgumentParser(description="Map a fixed-camera road segment for MARG-SAFE.")
    parser.add_argument("--video", required=True, help="Input fixed-camera video")
    parser.add_argument("--output", default="config/site.json", help="Output site JSON")
    parser.add_argument("--frame-time", type=float, default=0.0, help="Video timestamp in seconds to use as mapping frame")
    parser.add_argument("--site-id", default="site-001")
    parser.add_argument("--site-name", default="Pilot footpath")
    parser.add_argument("--existing", help="Load an existing site JSON and append additional time-varying obstruction footprints")
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video: {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    duration = (cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) / fps
    cap.set(cv2.CAP_PROP_POS_MSEC, args.frame_time * 1000.0)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise SystemExit("Could not read selected mapping frame.")
    h, w = frame.shape[:2]
    scale = min(1.0, 1400 / w, 900 / h)
    if scale < 1.0:
        frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
    initial_site = None
    if args.existing:
        with open(args.existing, "r", encoding="utf-8") as f:
            initial_site = json.load(f)
    ann = Annotator(frame, duration, Path(args.output), args.site_id, args.site_name, initial_site=initial_site)
    ann.site["video_fps_hint"] = fps
    if scale != 1.0:
        print(f"NOTE: annotator view scaled by {scale:.4f}. Saved pixel coordinates use this displayed frame size.")
        print("Use the same video and mapping frame each time; the calibration is tied to this image resolution.")
    ann.loop()

if __name__ == "__main__":
    main()
