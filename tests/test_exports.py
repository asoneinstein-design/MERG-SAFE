import pandas as pd
from marg_safe.exports import write_outputs


def test_export_writes_audit_pdf_and_csv(tmp_path):
    summary = {
        "site_id": "test", "site_name": "Test site", "required_clear_width_m": 1.8,
        "required_width_reference": "test-only", "median_max_clear_width_m": 1.9,
        "minimum_max_clear_width_m": 1.2, "share_time_meeting_width_pct": 50.0,
        "windows_analysed": 1, "video": {"duration_s": 5, "width": 640, "height": 360}
    }
    timeline = pd.DataFrame([{"start_s":0,"end_s":5,"mid_s":2.5,"duration_s":5,"active_obstructions":"O1","active_count":1,"max_clear_width_m":1.2,"continuous_route":True,"meets_required_width":False}])
    ranking = pd.DataFrame([{"priority_rank":1,"fix_id":"O1","fix_type":"single_obstruction","obstruction_ids":"O1","obstruction_label":"Parking","compliant_path_minutes_restored":0.08,"mean_width_gain_m":0.7,"windows_improved":1,"recommendation":"Review parking management."}])
    out = write_outputs(tmp_path, summary, timeline, ranking)
    assert (out / "summary.json").exists()
    assert (out / "continuity_timeline.csv").exists()
    assert (out / "fix_first_ranking.csv").exists()
    assert (out / "fix_first_audit_report.pdf").read_bytes().startswith(b"%PDF")
