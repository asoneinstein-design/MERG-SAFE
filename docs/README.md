# MARG-SAFE: Fix-First Footpath Continuity Audit

**Theme 02 — Protecting Two-Wheeler Riders and Pedestrians**

MARG-SAFE is an offline-first, video-assisted audit tool for a short, fixed-camera footpath segment. Its core question is:

> Which confirmed obstruction should be cleared or reorganised first to restore a continuous walking route of the required width, and how much observation time would that hypothetical action restore?

The prototype measures the **maximum continuous geometric clear width** between two mapped portals, tracks how that width changes over time as confirmed obstruction footprints are active, and ranks single and paired obstruction-removal counterfactuals. It can also analyse projected pedestrian and motorcycle trajectories for carriageway exposure and candidate close passes.

This is an engineering decision-support prototype. It does not determine legal ownership, issue enforcement decisions, or prove crash reduction.

## What is implemented

- Four-point ground-plane homography from tape-measured control points.
- OpenCV site-annotation tool for mapping the walking zone, carriageway, MUZ, crossing zones, route portals and manually confirmed obstruction ground footprints.
- Metric grid representation of the walking zone, with obstruction subtraction.
- Euclidean distance transform and connectivity search to estimate maximum continuous usable width.
- Time-window analysis of width continuity.
- Single-obstruction and paired-obstruction what-if ranking using **compliant-path minutes restored**.
- CSV/JSON exports, CLI and Streamlit dashboard.
- Optional YOLO26 + ByteTrack tracking path for pedestrian/motorcycle trajectories.
- Exposure and candidate close-pass calculations from calibrated projected tracks.
- Unit tests for geometry, connectivity, obstruction pairs and trajectory measures.

## What is deliberately not claimed

- Virtual removal is a geometric counterfactual, not proof that an authority can or will remove an object.
- The ranking does not predict crash reduction.
- A candidate close pass is a review screen, not a universal safe/unsafe boundary.
- Computer vision does not determine whether a vendor, utility or vehicle is legally authorised to occupy a space.
- Metric output is valid only for a stationary camera, valid ground-plane calibration and manually verified geometry.
- Geometric clear width is not a full accessibility audit. Slope, kerb ramps, surface quality, tactile paving, overhead clearance and other conditions need field inspection.

## Requirements

Recommended: **Python 3.13.17** (or an already-installed compatible Python 3.11+). Streamlit's installation guidance supports Python 3.11 and later. Python 3.13.17 has official Windows and macOS installers. The core audit uses OpenCV, NumPy, SciPy, Pandas, Plotly and Streamlit.

### Windows (PowerShell)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### macOS / Linux

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Quick algorithm demonstration (synthetic only)

```bash
python scripts/run_demo.py
```

The sample site and tracks are fictional test data. Do not present their values as field results.

## Map a real site

1. Record a fixed-camera video from a safe, elevated location. Keep the camera fixed for the entire clip.
2. Measure four non-collinear ground-plane control points. Record the image position of each point and its corresponding local ground coordinate in metres. A measured rectangle is convenient, but all four image/world correspondences must match exactly.
3. Run the annotator from the project root:

```bash
python tools/annotate_site.py --video "path/to/footpath_clip.mp4" --output config/site.json --site-id pilot-01 --site-name "Bus stop footpath"
```

4. In the OpenCV window, follow the key guide printed in the terminal. Map the **required walking zone**, not the entire footpath/MUZ/frontage strip. Map the carriageway separately. Draw each obstruction's ground footprint and enter when it appears in the clip.
5. Place the start and end portal points inside the route, sufficiently away from the segment end caps. These points define the audit interval. They must not lie on the outer walking-zone boundary.
6. At save time, enter the site-specific required clear width and its reference. Do not guess the threshold; verify the applicable IRC:103-2022 provision and site classification with the responsible engineer.

The annotator window uses the same displayed frame dimensions recorded in `annotation_image_size`. The optional vision module resizes video frames to those dimensions before applying the homography. To add obstructions that appear at different clip times, rerun the annotator at another timestamp with `--existing config/site.json --output config/site.json`; press `8` to draw the additional footprint and enter its active time interval.

### Run the geometric audit

```bash
python -m marg_safe.cli --video "path/to/footpath_clip.mp4" --site config/site.json --output outputs/pilot
```

### Open the dashboard

```bash
streamlit run app.py
```

Upload the fixed-camera video and the `site.json` produced by the annotator. The app displays the continuity timeline, required-width compliance share, and fix-first ranking. It exports CSV/JSON and a fix-first audit PDF. It can also import a projected trajectory CSV.

## Optional AI tracking

The geometric continuity audit does **not** require a neural network. To enable object detection and tracking:

```bash
pip install -r requirements-vision.txt
```

The optional module uses Ultralytics YOLO26 and ByteTrack. On first use, `yolo26n.pt` is downloaded automatically if it is not already cached; that first download requires internet. After the model and dependencies are installed, inference can run locally. You may also provide a local model path in the app.

**Licence note:** Ultralytics is distributed under AGPL-3.0 for the package path used here. Review its licence and model terms before distributing an integrated application or using it in a commercial/closed-source deployment. The core MARG-SAFE code is separate from that dependency.

## Trajectory CSV format

For manual or external trajectory import, use columns:

```csv
time_s,track_id,class_name,x_m,y_m
0.0,10,person,3.2,2.1
0.2,10,person,3.3,2.1
0.0,22,motorcycle,3.5,3.2
```

Coordinates must already be projected into the same ground-plane coordinate frame as the site polygons. Timestamps must match between tracks for synchronized-pair analysis.

## Validation protocol

Before reporting a result:

1. Compare calibration-derived width against tape measurements at several independent locations.
2. Report absolute width error and the grid resolution used.
3. Hand-label obstruction footprints and compare detected/annotated footprints against the labels.
4. Hand-review pedestrian spillover events and report precision/recall.
5. Review every candidate close pass; exclude broken or identity-switched tracks.
6. Report failures under occlusion, crowding, night, rain, camera movement and low frame rate.
7. State whether each output is a real observation, a manual annotation, an automated estimate or a simulated counterfactual.

## Tests

```bash
python -m pip install pytest
python -m pytest -q
```

## Repository structure

```text
MARG-SAFE/
  app.py
  marg_safe/          # geometry, continuity, ranking, analytics, vision, exports
  tools/              # OpenCV site annotator
  config/             # site configuration and measurement templates
  samples/            # clearly labelled synthetic test data
  scripts/            # synthetic demo
  tests/              # algorithm unit tests
  BLUEPRINT.md        # detailed technical blueprint
  PROJECT_STATUS.md   # tested and unvalidated components
  FIELD_DATA_CHECKLIST.md
  MARG-SAFE_Technical_Blueprint.pdf
  outputs/            # generated local reports (not committed)
```

## Responsible data collection

- Obtain permission where required and film from a safe location.
- Do not place obstacles or ask anyone to enter traffic to create a test.
- Avoid collecting identifying information. Blur faces and number plates before any public demo or repository upload.
- Keep original footage local and do not commit raw video to GitHub.
- Treat recommended clearance actions as candidates for an authorised field engineer, not automatic enforcement instructions.

## Credits and technical references

- [Ultralytics tracking documentation](https://docs.ultralytics.com/modes/track/) — optional detection/tracking implementation.
- [SciPy Euclidean distance transform](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html) — free-space clearance computation.
- [Streamlit installation documentation](https://docs.streamlit.io/get-started/installation) — dashboard environment.
- [IRC:103-2022, Guidelines for Pedestrian Facilities](https://law.resource.org/s3/ind/bis/irc/irc.gov.in.078.2.2020.pdf) — verify the applicable walking-zone requirements for each site.
- [Road Safety Hackathon 2027](https://coers.iitm.ac.in/road-safety-hackathon-2027/) — challenge requirements.

## Current development status

**v0.1.0 — initial runnable foundation.** The geometric engine, ranking logic, CLI, annotator source, dashboard source and algorithm tests are included. A site-specific result still requires a real fixed-camera video, four measured calibration control points, mapped zones, confirmed obstruction footprints and a site-appropriate width criterion. The optional YOLO path requires local installation and a first-time model download.
