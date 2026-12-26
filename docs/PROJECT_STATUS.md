# MARG-SAFE v0.1.0 - Build status

## Implemented in this delivery

- Ground-plane homography and point projection.
- Site JSON schema and validation.
- OpenCV annotation helper for calibration, zones, portals and obstruction footprints.
- Reopening the annotator with `--existing` to add later-visible obstruction footprints.
- Metric grid construction and obstruction rasterisation.
- Euclidean distance transform and maximum continuous width search.
- Time-window timeline with obstruction start/end boundaries.
- Single and pair obstruction-removal counterfactual ranking.
- Projected trajectory analysis for pedestrian carriageway exposure and candidate close-pass pairs.
- Optional YOLO26 + ByteTrack road-user tracking path.
- Stationary-vehicle candidate listing inside the mapped walking zone (manual footprint confirmation remains required).
- Streamlit dashboard, CLI, CSV/JSON/PDF exports.
- Synthetic sample site/trajectory data and unit tests.

## Test status

The code was checked with `compileall`, an end-to-end CLI smoke run using a generated synthetic MP4, and the unit test suite (8 tests passed). The tests cover:

1. Four-point homography projection.
2. Point-in-polygon checks.
3. Clear rectangular route width.
4. A complete barrier disconnecting the portals.
5. A partial obstruction leaving a narrow route.
6. A paired obstruction removal restoring the required width when neither single removal is enough.
7. Spillover and candidate close-pass calculations from synthetic tracks.
8. Audit PDF/CSV/JSON export creation.

Run `python -m pytest -q` from the repository root to reproduce the test suite.

## Not yet validated

- Actual execution of the Streamlit app on the user's device. Streamlit is not installed in the build environment, so dashboard execution has not been verified here.
- OpenCV GUI annotator behaviour on the user's OS/video codec.
- Optional YOLO26 model download, PyTorch/CUDA compatibility and GPU inference.
- Real-footage calibration error against tape measurements.
- Real obstruction annotation agreement.
- Real pedestrian tracking quality, spillover precision/recall or candidate close-pass precision.

These require the user-specific environment, a fixed-camera video and field measurements.
