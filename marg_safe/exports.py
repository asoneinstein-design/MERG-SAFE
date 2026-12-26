from __future__ import annotations

from pathlib import Path
import json
import pandas as pd
from .pdf_report import build_audit_pdf


def write_outputs(output_dir: str | Path, summary: dict, timeline: pd.DataFrame, ranking: pd.DataFrame, tracks: pd.DataFrame | None = None, metrics: dict | None = None, close_passes: pd.DataFrame | None = None) -> Path:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "summary.json", "w", encoding="utf-8") as f:
        json.dump({"audit": summary, "trajectory_metrics": metrics or {}}, f, indent=2)
    timeline.to_csv(out / "continuity_timeline.csv", index=False)
    ranking.to_csv(out / "fix_first_ranking.csv", index=False)
    if tracks is not None:
        tracks.to_csv(out / "projected_trajectories.csv", index=False)
    if close_passes is not None:
        close_passes.to_csv(out / "candidate_close_passes.csv", index=False)
    (out / "fix_first_audit_report.pdf").write_bytes(build_audit_pdf(summary, timeline, ranking, metrics))
    return out
