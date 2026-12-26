from pathlib import Path
import json
import pandas as pd
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from marg_safe.schema import SiteConfig
from marg_safe.ranking import compute_timeline
from marg_safe.analytics import analyse_trajectories

ROOT = Path(__file__).resolve().parents[1]
site = SiteConfig.from_dict(json.loads((ROOT / "samples/demo_site.json").read_text(encoding="utf-8")))
errors = site.validate()
if errors:
    raise SystemExit("Demo site configuration invalid:\n" + "\n".join(errors))

timeline, ranking = compute_timeline(
    walking_polygon_xy=site.walking_zone_xy,
    obstructions=site.obstructions,
    start_xy=site.start_portal_xy,
    end_xy=site.end_portal_xy,
    duration_s=60.0,
    required_width_m=site.required_clear_width_m,
    grid_resolution_m=site.grid_resolution_m,
    window_s=5.0,
    pair_analysis=True,
)
tracks = pd.read_csv(ROOT / "samples/demo_trajectories.csv")
metrics, close_passes = analyse_trajectories(
    tracks,
    carriageway_polygon_xy=site.carriageway_xy,
    crossing_zones_xy=site.crossing_zones_xy,
)

out = ROOT / "outputs/demo"
out.mkdir(parents=True, exist_ok=True)
timeline.to_csv(out / "continuity_timeline.csv", index=False)
ranking.to_csv(out / "fix_first_ranking.csv", index=False)
close_passes.to_csv(out / "candidate_close_passes.csv", index=False)
(out / "trajectory_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
print("DEMO DATA ONLY — not a field result")
print("Continuity timeline:")
print(timeline.head().to_string(index=False))
print("\nFix-first ranking:")
print(ranking.to_string(index=False))
print("\nTrajectory metrics:")
print(json.dumps(metrics, indent=2))
print(f"\nOutputs written to: {out}")
