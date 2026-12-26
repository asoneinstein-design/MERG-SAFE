# MARG-SAFE field data checklist

Use this before creating a real site configuration. Start with a 2-5 minute clip for the first software test. A longer 30-60 minute observation is useful for a site audit after the pipeline works.

## 1. Select the site

- [ ] Choose one 20-30 m footpath segment with a visible walking zone and adjacent carriageway.
- [ ] Prefer a location where a real obstruction and pedestrian movement can be observed safely.
- [ ] Record the site context: bus stop, school, market, junction, hospital, campus or other.
- [ ] Obtain site/recording permission where required.
- [ ] Do not put people, objects or equipment into traffic to create a test case.

## 2. Record the video

- [ ] Use a fixed phone/camera on a stable support from a safe, elevated viewpoint.
- [ ] Keep the camera fixed; avoid panning, zooming or changing the camera position during the clip.
- [ ] Capture the full walking zone, its boundaries, the adjacent road and relevant crossings.
- [ ] Prefer 1080p or better if available; landscape orientation is usually easier for a corridor view.
- [ ] Record a 2-5 minute debug clip first. Once the software works, record a 30-60 minute audit window if practical.
- [ ] Note the recording start time and any time offset needed to interpret the clip.
- [ ] Keep the original video private. Blur faces and vehicle registration plates before sharing or publishing outputs.

## 3. Measure calibration control points

Choose four non-collinear points on the same ground plane. A measured rectangle is convenient. For example, mark four ground points around a rectangle of measured length L and width B, and record their local coordinates in metres in the same order in which you click them in the annotator.

| Point | Image point to click in annotator | Ground X (m) | Ground Y (m) | Notes |
|---|---|---:|---:|---|
| P1 | Corner 1 | 0.00 | 0.00 | |
| P2 | Corner 2 | L | 0.00 | Measure L |
| P3 | Corner 3 | L | B | Measure B |
| P4 | Corner 4 | 0.00 | B | |

- [ ] All four points are on the same flat ground plane, not on vertical walls or elevated surfaces.
- [ ] The points are spread across the area to be measured; avoid nearly collinear points.
- [ ] The order of image clicks exactly matches the order of world coordinates entered in the terminal.
- [ ] Measure independent footpath widths at several positions for validation; do not use the same four calibration points as the only accuracy check.

## 4. Define site geometry

- [ ] Map the required pedestrian walking zone only.
- [ ] Map the carriageway separately.
- [ ] Map the multi-utility zone (MUZ) separately if visible.
- [ ] Mark crossing areas separately so crossings can be excluded from carriageway spillover measures.
- [ ] Mark start and end portals inside the walking route, not on its outer boundary or artificial segment end cap.
- [ ] Record the required clear-width criterion and its exact site-specific reference. Do not guess a width or treat a research threshold as a legal standard.

## 5. Log obstructions

For each obstruction, record the actual ground footprint, type and the interval during which it is present in the video.

| ID | Type | Label | Start time (s) | End time (s) | Confirmed? | Notes |
|---|---|---|---:|---:|---|---|
| O1 | parking / vending / utility / construction / rubble / pole / other | | 0 | | Yes / No | |
| O2 | parking / vending / utility / construction / rubble / pole / other | | 0 | | Yes / No | |

A vehicle detector can propose a stationary-vehicle candidate, but a person must confirm that it occupies the mapped walking zone and trace its ground footprint. Trace the ground contact footprint, not the full visible bounding box. Do not automatically treat every vendor or utility as unlawful; the intervention may be to organise, relocate or protect the walking zone.

## 6. Confirm site-specific criterion

- [ ] Record the site land-use/context classification.
- [ ] Confirm the applicable required walking-zone width with the relevant IRC:103-2022 provision and, where possible, a qualified road/transport engineer or responsible authority.
- [ ] Enter both the selected width in metres and the reference in the site configuration.

## 7. Validation observations

- [ ] Tape-measured width checks at several independent positions.
- [ ] A short manual log of pedestrian spillover events and approximate times.
- [ ] A short manual log of candidate two-wheeler passing events, if visible.
- [ ] Note occlusion, crowding, night/rain, camera vibration, shadows and other failure conditions.

## What to send with the first test

1. A 2-5 minute fixed-camera video (or a few representative frames if the video is too large to upload).
2. The four measured control-point coordinates and the visible points to click.
3. The site context and the required-width reference, if already confirmed.
4. Tape measurements at 2-4 independent points along the route.
5. A short note identifying the obstructions and approximate time intervals.

Do not send private footage if you do not have permission to share it. The project can also be run locally, and you can share only the resulting anonymised CSV/PDF and site geometry if that is preferable.
