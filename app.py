from __future__ import annotations

import json
import hashlib
from pathlib import Path
import streamlit as st
import pandas as pd
import plotly.express as px

from marg_safe.schema import SiteConfig
from marg_safe.audit import run_geometric_audit, run_track_analytics
from marg_safe.exports import write_outputs
from marg_safe.pdf_report import build_audit_pdf

ROOT = Path(__file__).resolve().parent
UPLOAD_DIR = ROOT / "outputs" / "app_uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="MARG-SAFE | Fix-First Footpath Audit", page_icon="🚶", layout="wide")

def run_track_analytics_from_frame(tracks_df, site_config, threshold):
    from marg_safe.analytics import analyse_trajectories
    return analyse_trajectories(
        tracks_df,
        carriageway_polygon_xy=site_config.carriageway_xy,
        crossing_zones_xy=site_config.crossing_zones_xy,
        close_pass_threshold_m=threshold,
    )

st.title("MARG-SAFE")
st.subheader("Fix-First Footpath Continuity Audit")
st.caption("Measure the continuous walking route, rank obstruction-clearance actions, and review pedestrian exposure. Offline-first; fixed-camera footage only for calibrated measurements.")

with st.sidebar:
    st.header("Audit settings")
    window_s = st.number_input("Analysis window (seconds)", min_value=1.0, max_value=60.0, value=5.0, step=1.0)
    pair_analysis = st.checkbox("Test paired obstruction removals", value=True)
    st.divider()
    st.markdown("**Measurement warning**")
    st.caption("Physical widths and distances are valid only when the four-point ground-plane calibration is correct and the camera remains fixed. Confirm all geometry against field measurements.")

template_bytes = (ROOT / "config" / "site_template.json").read_bytes()
st.download_button("Download blank site-config template", template_bytes, "site_template.json", "application/json")

st.markdown("### 1. Load site footage and site map")
left, right = st.columns([1, 1])
with left:
    video_file = st.file_uploader("Fixed-camera video", type=["mp4", "mov", "avi", "mkv"])
with right:
    site_file = st.file_uploader("Site configuration JSON (created by tools/annotate_site.py)", type=["json"])

if site_file is not None:
    try:
        site_payload = json.loads(site_file.getvalue().decode("utf-8"))
        site = SiteConfig.from_dict(site_payload)
        config_errors = site.validate()
        if config_errors:
            st.error("Site configuration needs attention:\n- " + "\n- ".join(config_errors))
        else:
            st.success(f"Loaded site: {site.site_name} ({site.site_id}) | {len(site.obstructions)} confirmed obstruction(s)")
            with st.expander("View loaded site configuration"):
                st.json(site_payload)
    except Exception as exc:
        site = None
        st.error(f"Could not read site JSON: {exc}")
else:
    site = None
    st.info("Create a site map first. Run the OpenCV annotator from your terminal; instructions are in README.md and BLUEPRINT.md.")

if video_file is not None:
    video_bytes = video_file.getvalue()
    safe_name = Path(video_file.name).name.replace("..", "_")
    video_path = UPLOAD_DIR / safe_name
    video_path.write_bytes(video_bytes)
    st.video(video_bytes)
else:
    video_path = None
    video_bytes = b""

# Do not accidentally display results from a previous upload after the inputs change.
site_bytes = site_file.getvalue() if site_file is not None else b""
input_fingerprint = hashlib.sha256(video_bytes + b"\0" + site_bytes).hexdigest()
if st.session_state.get("marg_input_fingerprint") != input_fingerprint:
    st.session_state.pop("marg_result", None)
    st.session_state.pop("marg_vision", None)
    st.session_state["marg_input_fingerprint"] = input_fingerprint

st.markdown("### 2. Run the geometric continuity audit")
run_disabled = video_path is None or site is None or bool(site.validate())
if st.button("Run MARG-SAFE audit", type="primary", disabled=run_disabled):
    with st.spinner("Measuring the maximum continuous clear width across the clip..."):
        try:
            summary, timeline, ranking, homography = run_geometric_audit(
                video_path, site, window_s=window_s, pair_analysis=pair_analysis
            )
            st.session_state["marg_result"] = {
                "summary": summary,
                "timeline": timeline,
                "ranking": ranking,
                "site": site,
                "video_path": str(video_path),
                "homography": homography,
                "input_fingerprint": input_fingerprint,
            }
            st.success("Geometric audit completed.")
        except Exception as exc:
            st.exception(exc)

result = st.session_state.get("marg_result")
if result:
    summary = result["summary"]
    timeline = result["timeline"]
    ranking = result["ranking"]
    site = result["site"]
    st.markdown("---")
    st.markdown("### 3. Audit results")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Required clear width", f"{summary['required_clear_width_m']:.2f} m")
    c2.metric("Median maximum width", f"{summary['median_max_clear_width_m']:.2f} m")
    c3.metric("Minimum maximum width", f"{summary['minimum_max_clear_width_m']:.2f} m")
    c4.metric("Time meeting width", f"{summary['share_time_meeting_width_pct']:.1f}%")

    chart = px.line(
        timeline,
        x="mid_s",
        y="max_clear_width_m",
        title="Maximum continuous usable width over time",
        labels={"mid_s": "Video time (seconds)", "max_clear_width_m": "Maximum continuous width (m)"},
    )
    chart.add_hline(y=summary["required_clear_width_m"], line_dash="dash", annotation_text="Required width")
    st.plotly_chart(chart, use_container_width=True)

    with st.expander("Continuity timeline", expanded=True):
        st.dataframe(timeline, use_container_width=True, hide_index=True)
    st.markdown("#### Fix-first ranking")
    if ranking.empty:
        st.info("No obstruction candidates were configured. Add confirmed obstruction footprints in the site annotator.")
    else:
        st.dataframe(ranking, use_container_width=True, hide_index=True)
        st.caption("Ranking is a geometric what-if calculation. It assumes the selected obstruction(s) are removed from the mapped walking zone and does not predict crash reduction or determine legal ownership.")

    st.markdown("### 4. Optional pedestrian and two-wheeler analysis")
    st.caption("Upload a projected trajectories CSV, or install the optional vision dependencies and run YOLO26 + ByteTrack. For close passes, the result is a candidate screening event requiring manual review.")
    trajectory_file = st.file_uploader(
        "Projected trajectories CSV (optional)",
        type=["csv"],
        key="trajectory_upload",
        help="Required columns: time_s, track_id, class_name, x_m, y_m. Coordinates must already be in the calibrated ground plane.",
    )
    run_yolo = st.checkbox("Run optional YOLO26 + ByteTrack on this video", value=False)
    target_fps = st.slider("Tracking sample rate (frames per second)", 0.5, 10.0, 3.0, 0.5, disabled=not run_yolo)
    model_path = st.text_input("Model path/name", value="yolo26n.pt", disabled=not run_yolo)
    close_threshold = st.slider("Candidate close-pass screen (metres)", 0.5, 3.0, 1.5, 0.1)

    tracks = None
    metrics = None
    close_passes = None
    if trajectory_file is not None:
        tmp_csv = UPLOAD_DIR / (Path(trajectory_file.name).stem + "_projected.csv")
        tmp_csv.write_bytes(trajectory_file.getvalue())
        try:
            metrics, close_passes = run_track_analytics(tmp_csv, site, close_pass_threshold_m=close_threshold)
            tracks = pd.read_csv(tmp_csv)
            st.success("Trajectory analysis completed.")
        except Exception as exc:
            st.error(f"Trajectory analysis failed: {exc}")

    if run_yolo and st.button("Run YOLO tracking", key="run_vision"):
        try:
            from marg_safe.geometry import compute_homography
            from marg_safe.vision import track_video_yolo, find_stationary_vehicle_candidates
            H = compute_homography(site.image_points, site.world_points)
            with st.spinner("Running YOLO26 + ByteTrack. First run may download model weights..."):
                tracks = track_video_yolo(
                    result["video_path"], H,
                    target_fps=target_fps,
                    model_path=model_path,
                    annotation_image_size=site.annotation_image_size or None,
                )
                metrics, close_passes = run_track_analytics_from_frame(tracks, site, close_threshold)
                stationary_candidates = find_stationary_vehicle_candidates(tracks, site.walking_zone_xy)
                st.session_state["marg_vision"] = {"tracks": tracks, "metrics": metrics, "close_passes": close_passes, "stationary_candidates": stationary_candidates}
        except Exception as exc:
            st.error(f"Vision analysis could not run: {exc}")
            st.info("Install requirements-vision.txt first. YOLO model weights are downloaded on first use if not already cached.")

    vision_result = st.session_state.get("marg_vision")
    if vision_result:
        tracks = vision_result["tracks"]
        metrics = vision_result["metrics"]
        close_passes = vision_result["close_passes"]
        stationary_candidates = vision_result.get("stationary_candidates", pd.DataFrame())
        if not stationary_candidates.empty:
            st.markdown("**Stationary vehicle candidates inside walking zone (manual confirmation required)**")
            st.dataframe(stationary_candidates, use_container_width=True, hide_index=True)
    if metrics:
        d1, d2, d3 = st.columns(3)
        d1.metric("Pedestrian-seconds in carriageway", f"{metrics['pedestrian_seconds_in_carriageway']:.1f} s")
        d2.metric("Spillover seconds / 100 pedestrian tracks", f"{metrics['spillover_seconds_per_100_pedestrian_tracks']:.2f}")
        d3.metric("Candidate close-pass pairs", str(metrics["close_pass_events"]))
        st.dataframe(close_passes, use_container_width=True, hide_index=True)
        st.caption(metrics["interpretation"])
        if tracks is not None:
            st.download_button("Download projected trajectories CSV", tracks.to_csv(index=False), "projected_trajectories.csv", "text/csv")

    st.markdown("### 5. Export audit outputs")
    out_dir = ROOT / "outputs" / "latest_audit"
    write_outputs(out_dir, summary, timeline, ranking, tracks=tracks, metrics=metrics, close_passes=close_passes)
    e1, e2, e3 = st.columns(3)
    e1.download_button("Download continuity timeline", timeline.to_csv(index=False), "continuity_timeline.csv", "text/csv")
    e2.download_button("Download fix-first ranking", ranking.to_csv(index=False), "fix_first_ranking.csv", "text/csv")
    e3.download_button("Download audit summary JSON", json.dumps({"audit": summary, "trajectory_metrics": metrics or {}}, indent=2), "summary.json", "application/json")
    st.download_button("Download fix-first audit PDF", build_audit_pdf(summary, timeline, ranking, metrics), "fix_first_audit_report.pdf", "application/pdf")


st.markdown("---")
st.caption("MARG-SAFE is a road-safety audit decision-support prototype. It does not identify individuals, enforce laws, or prove crash reduction. All recommended actions require site inspection and approval by the responsible authority.")
