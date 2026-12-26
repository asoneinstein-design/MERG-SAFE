# MARG-SAFE Technical Blueprint
## Fix-First Footpath Continuity Audit

**Version:** 0.1.0  
**Theme:** Road Safety Hackathon 2027 — Theme 02: Protecting Two-Wheeler Riders and Pedestrians  
**Product role:** Offline engineering decision-support tool for short pedestrian-route segments.

---

## 1. Product definition

MARG-SAFE answers one operational question:

> Which confirmed obstruction should be cleared or reorganised first to restore a continuous walking route of the required width, and how much observation time would that hypothetical action restore?

The product is not a general crash predictor, automatic enforcement system or universal pedestrian-safety score. Its central unit is a **continuous route between two operator-defined portals** through a mapped walking zone.

## 2. User and use case

**Primary users:** municipal engineers, traffic police, campus/school safety cells and authorised footpath-inspection teams.

**Use case:** an authorised reviewer selects a short footpath segment (initial target 20–30 m), records a fixed-camera clip, measures four ground-plane control points, maps the walking zone and carriageway, confirms obstruction ground footprints, and runs the audit. MARG-SAFE returns a time-varying clear-width profile and ranked geometric clearance actions.

## 3. Scope and non-goals

### In scope for v0.1
- Fixed-camera video metadata and site mapping.
- Four-point homography using measured ground coordinates.
- Separate walking-zone, MUZ, carriageway and crossing-zone polygons.
- Manual confirmation and timing of obstruction footprints.
- 10 cm default metric raster grid, configurable by the operator.
- Maximum continuous width between start/end portals.
- Single and paired obstruction-removal counterfactuals.
- Pedestrian-seconds in carriageway from projected trajectories.
- Candidate pedestrian–motorcycle close-pass screening from synchronized tracks.
- Fix tickets/ranking and CSV/JSON exports.

### Explicit non-goals
- No crash probability or crash-reduction prediction.
- No legal judgement about encroachment, ownership or vending permissions.
- No automatic instruction to remove property.
- No complete accessibility audit from video alone.
- No physical speed/distance outputs from uncalibrated or moving-camera footage.

## 4. End-to-end system flow

```mermaid
flowchart TD
  A[Fixed-camera video] --> B[Video metadata and mapping frame]
  B --> C[4-point ground-plane calibration]
  C --> D[Map walking zone, MUZ, road, crossings and portals]
  D --> E[Confirm obstruction ground footprints and time intervals]
  E --> F[Rasterise walking zone at metric grid resolution]
  F --> G[Compute time-varying maximum continuous clear width]
  G --> H[Counterfactual: remove each obstruction / pair]
  H --> I[Rank by compliant-path minutes restored]
  A --> J[Optional YOLO26 + ByteTrack]
  C --> J
  J --> K[Project pedestrian and motorcycle track points]
  K --> L[Carriageway exposure and candidate close-pass analysis]
  I --> M[Fix-first ticket and dashboard]
  L --> M
  M --> N[Engineer review and later reinspection]
```

## 5. Data and coordinate model

### 5.1 Image and ground coordinates

The annotator captures four image points `image_points` and their matching ground-plane coordinates `world_points` in metres. OpenCV estimates a homography:

\[
\lambda [X,Y,1]^T = H[x,y,1]^T
\]

The calibration is valid only for the same fixed camera pose, lens configuration and annotated image dimensions. Do not move, zoom or re-aim the camera after calibration. A single planar homography is for ground-contact points and the road plane; it is not a general 3D transformation.

### 5.2 Site polygons

- `walking_zone_xy`: only the designated pedestrian walking zone.
- `muz_xy`: separate multi-utility zone; not automatically treated as walking space.
- `carriageway_xy`: road area used for pedestrian exposure classification.
- `crossing_zones_xy`: marked/observed crossing areas excluded from non-crossing spillover.
- `start_xy`, `end_xy`: interior portal points that define the audit interval.
- `obstructions`: manually confirmed ground-footprint polygons with `start_s`, `end_s`, category and provenance.

The start/end portals must be placed inside the mapped route and sufficiently away from the segment end caps; otherwise the artificial segment ends can become the limiting clearance. The selected route should represent the actual audit interval, not an arbitrary line through the polygon.

## 6. Core algorithm: maximum continuous width

### 6.1 Rasterisation

1. Compute the world-coordinate bounding box of the walking polygon plus margin.
2. Build a regular grid with default cell size \(r=0.10\) m.
3. Rasterise the walking polygon as free cells.
4. Rasterise active, confirmed obstruction footprints as blocked cells.
5. The outside of the mapped walking zone is blocked.

### 6.2 Clearance field

Use the Euclidean distance transform:

\[
d(p)=\min_{q\in B}\|p-q\|_2
\]

where \(B\) is the blocked-cell set. Convert cell-centre distance conservatively to an approximate clearance by subtracting one grid cell, because polygon rasterisation includes cells whose centres lie on a boundary. The width of a passage through a centreline point is approximately twice its clearance.

### 6.3 Widest connected route

For a trial width \(W\), keep free cells whose clearance is at least \(W/2\). Use 4-neighbour connected-component labelling to test whether the start and end portals remain connected. Binary-search the largest connected width. Reconstruct a route at the final feasible threshold using breadth-first search.

The 4-neighbour condition avoids diagonal corner-cutting. Grid resolution is part of the result and must be reported. The width estimate is not a survey-grade measurement; it must be checked against tape measurements at independent locations.

### 6.4 Time variation

Partition the video into windows, default 5 seconds. At each window midpoint, activate all confirmed obstruction footprints whose `start_s <= t < end_s`. Compute width for each window.

Outputs:
- `max_clear_width_m`
- `continuous_route`
- `meets_required_width`
- active obstruction IDs
- start/end timestamps

## 7. Fix-first counterfactual ranking

For obstruction \(j\), let \(W_t\) be the observed geometric width and \(W_t^{-j}\) the width with only obstruction \(j\) removed from the map.

\[
M_j=\sum_t \Delta t\,\mathbf{1}(W_t<W_{req}\leq W_t^{-j})
\]

`M_j` is the **counterfactual compliant-path time restored**. It assumes the obstruction could be removed/relocated and all other conditions stay the same. It is not an implementation guarantee or a crash-reduction estimate.

Rank criteria, in order:
1. Compliant-path minutes restored.
2. Mean clear-width gain.
3. Number of time windows improved.
4. Paired-removal result when neither obstruction alone restores the required width.

The current implementation evaluates single objects and a configurable capped set of pairs. The annotator can be reopened at another timestamp with the existing site JSON to append obstruction footprints that appear later in the clip. A future optimisation can precompute masks, use bitsets or build a dependency graph of jointly blocking footprints.

## 8. Road-user analytics

### 8.1 Optional detection/tracking

Optional path: Ultralytics YOLO26n + ByteTrack. The default COCO classes used are person, bicycle, car, motorcycle, bus and truck. The detector/tracker produces bounding boxes and IDs; the bottom-centre point is projected to the ground plane. Model class coverage must be checked. Do not assume a standard COCO checkpoint identifies auto-rickshaws separately.

### 8.2 Pedestrian spillover exposure

For each pedestrian track, count adjacent observation intervals during which both endpoints are in the carriageway and outside mapped crossing zones. Require a maximum gap between observations. Sum the seconds and normalise per 100 observed pedestrian tracks/passages.

This is a descriptive video measure. It is not a causal effect estimate. Passage counting rules should be refined for the site geometry and tested against manual review.

### 8.3 Candidate close passes

Join pedestrian and motorcycle observations at matching timestamps, calculate simultaneous ground-plane separation, and flag pairs whose minimum separation is below the operator-selected screening threshold (default display 1.5 m). This is a **candidate screen only**; it is not a universal safe/unsafe boundary. Manual reviewers must inspect each event. Broken/identity-switched tracks must be excluded.

The current prototype uses simultaneous Euclidean separation. A future build should add a pass-event state machine, lateral-vs-longitudinal decomposition, synchronized interpolation and a sensitivity analysis over alternative thresholds.

## 9. Intervention logic

The core ranking is geometric, not a generative prescription. It identifies which footprint removal changes route continuity. The fix-ticket layer maps confirmed categories to review prompts:

- parking: review parking management and protect the walking zone;
- vending: review MUZ allocation and preserve a clear walking zone;
- utility/pole: review relocation with the responsible service agency;
- construction/rubble: review temporary storage and safe pedestrian diversion;
- other: engineer review required.

All actions require field inspection, legal/ownership review and responsible-authority approval. Use the current applicable IRC:103-2022 provisions for the site category; the software must not silently assume one universal required width.

## 10. Required inputs and field protocol

Before a real site audit:
1. Obtain permission where required.
2. Fix the camera at a safe elevated viewpoint; do not put personnel or equipment in traffic.
3. Record 30–60 minutes for a field audit; use a shorter 2–5 minute clip for initial software debugging.
4. Measure four non-collinear ground control points and record their paired image coordinates.
5. Select the correct walking zone, separate from MUZ/frontage.
6. Mark start/end portals on the route centre region, away from artificial segment ends.
7. Trace each obstruction's ground footprint and record its active interval.
8. Confirm required clear width and record the exact site-specific guidance reference.
9. Collect manual labels for a sample of spillover and close-pass events.

## 11. Validation and acceptance criteria

| Component | Test | Initial acceptance target (project target, not achieved result) |
|---|---|---|
| Calibration | Predicted width vs tape at independent points | Mean absolute width error <= 0.15 m on chosen controlled view |
| Continuity algorithm | Synthetic clear, narrow and disconnected corridors | Correct topology in all unit tests |
| Obstruction footprints | Compare manual polygon against reviewer annotation | Report intersection/area agreement; no accuracy claim without labels |
| Spillover | Event precision/recall against hand labels | Report both, with sample size and confidence intervals where possible |
| Close pass | Manual event review and threshold sensitivity | Report candidate precision, not crash risk |
| Reproducibility | Repeat with identical video/config | Same geometric outputs |
| Runtime | Processing time per minute of video | Record actual measured value on target device |

Failure cases to report: camera movement, rolling-shutter distortion, lens distortion, bad control-point geometry, occlusion, crowds, rain, night/low light, insufficient frame rate, inaccurate ground footprints and pedestrian track identity switches.

## 12. Project structure and modules

- `schema.py`: site config and validation.
- `geometry.py`: homography, projections and metric grid.
- `continuity.py`: distance transform, width threshold search, route connectivity.
- `ranking.py`: time windows, single/pair counterfactuals and rank output.
- `analytics.py`: projected trajectory exposure and candidate close passes.
- `vision.py`: optional YOLO26 + ByteTrack integration.
- `audit.py`: orchestration and metadata.
- `exports.py`: CSV/JSON outputs.
- `tools/annotate_site.py`: fixed-frame geometry annotation.
- `app.py`: Streamlit dashboard.

## 13. Build sequence from zero

| Phase | Work | Definition of done |
|---|---|---|
| 0. Environment | Python venv, dependencies, repo structure | App imports; tests run |
| 1. Geometry | Four-point homography and world-coordinate zones | Known points project correctly |
| 2. Site annotation | Map zones, portals and obstacle ground footprints | Valid `site.json` produced |
| 3. Continuity engine | Grid, EDT, connectivity and widest width | Synthetic corridor tests pass |
| 4. Counterfactual ranking | Single and pair removal per time bin | Expected pair/single ranking tests pass |
| 5. Video integration | Metadata and time-window loop | Real clip produces timeline |
| 6. Road-user analytics | Optional tracking and trajectory analysis | Track CSV and manually reviewed events |
| 7. Dashboard/exports | UI, charts, CSV/JSON reports | Reviewer can reproduce an audit |
| 8. Field validation | Tape-width checks, event labels and failure analysis | Evidence table with real sample counts |

## 14. What the team must provide

- A 30–60 minute fixed-camera clip for the selected site (or 2–5 minutes to debug first).
- Permission to record/use the footage.
- Four matching image/world calibration control points and their tape-measured coordinates.
- Site name/type and a reason for the selected width criterion.
- Mapped zone information and manually confirmed obstruction ground footprints/time ranges.
- A safe place and tape measure for independent width checks.
- Optional: RTX Windows/Linux laptop for faster inference; CPU/Mac processing is acceptable for a short clip.

No dedicated roadside hardware, paid cloud service or public dataset download is required for the core geometric audit. Optional YOLO tracking needs a one-time model-weight download or a user-supplied local model file.

## 15. Delivery status

This repository contains the first runnable implementation of the geometric engine, fix-first ranking, annotation helper, CLI, dashboard source and automated tests. It has been tested against included synthetic geometry/trajectory cases. It has **not** been field-validated against the user's video, camera calibration or tape measurements. That validation requires the user-provided site material above.
