from __future__ import annotations

import argparse
from pathlib import Path
import json

from .schema import load_site
from .audit import run_geometric_audit
from .exports import write_outputs


def main():
    parser = argparse.ArgumentParser(description="Run the MARG-SAFE geometric footpath audit.")
    parser.add_argument("--video", required=True, help="Fixed-camera road video")
    parser.add_argument("--site", required=True, help="Site JSON produced by tools/annotate_site.py")
    parser.add_argument("--output", default="outputs/audit", help="Output folder")
    parser.add_argument("--window", type=float, default=5.0, help="Analysis time window in seconds")
    parser.add_argument("--no-pairs", action="store_true", help="Skip pair-removal counterfactuals")
    args = parser.parse_args()

    site = load_site(args.site)
    summary, timeline, ranking, _ = run_geometric_audit(
        args.video, site, window_s=args.window, pair_analysis=not args.no_pairs
    )
    out = write_outputs(args.output, summary, timeline, ranking)
    print("MARG-SAFE geometric audit completed")
    print(json.dumps(summary, indent=2))
    print("\nFix-first ranking:")
    print(ranking.to_string(index=False) if not ranking.empty else "No confirmed obstruction candidates.")
    print(f"\nOutputs: {Path(out).resolve()}")


if __name__ == "__main__":
    main()
