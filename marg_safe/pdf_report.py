from __future__ import annotations

from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from xml.sax.saxutils import escape


def build_audit_pdf(summary: dict, timeline, ranking, trajectory_metrics: dict | None = None) -> bytes:
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="MTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=21, leading=26, textColor=colors.HexColor("#14243A"), alignment=TA_CENTER, spaceAfter=8))
    styles.add(ParagraphStyle(name="MSub", parent=styles["Normal"], fontSize=9, leading=13, textColor=colors.HexColor("#526273"), alignment=TA_CENTER, spaceAfter=8))
    styles.add(ParagraphStyle(name="MH1", parent=styles["Heading1"], fontSize=14, leading=17, textColor=colors.HexColor("#245B86"), spaceBefore=9, spaceAfter=6))
    styles.add(ParagraphStyle(name="MB", parent=styles["BodyText"], fontSize=8.8, leading=12, spaceAfter=5))
    styles.add(ParagraphStyle(name="MSmall", parent=styles["BodyText"], fontSize=7.3, leading=9.5, textColor=colors.HexColor("#526273")))

    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=17*mm, rightMargin=17*mm, topMargin=16*mm, bottomMargin=18*mm)
    story = [Paragraph("MARG-SAFE", styles["MTitle"]),
             Paragraph("Fix-First Footpath Continuity Audit | Site audit report", styles["MSub"]),
             Paragraph(f"<b>Site:</b> {escape(str(summary.get('site_name','')))} ({escape(str(summary.get('site_id','')))})", styles["MB"]),
             Paragraph("<b>Interpretation:</b> Geometric audit output based on the uploaded video and manually mapped site configuration. Counterfactuals assume the selected obstruction footprint is absent; they do not establish legal authority, implementation feasibility or crash reduction.", styles["MB"]),
             Paragraph("1. Audit summary", styles["MH1"])]

    rows = [["Measure", "Result"],
            ["Required clear width (user-entered)", f"{summary.get('required_clear_width_m',0):.2f} m"],
            ["Width criterion reference", str(summary.get("required_width_reference", "Not recorded"))],
            ["Median maximum continuous width", f"{summary.get('median_max_clear_width_m',0):.2f} m"],
            ["Minimum maximum continuous width", f"{summary.get('minimum_max_clear_width_m',0):.2f} m"],
            ["Observation time meeting criterion", f"{summary.get('share_time_meeting_width_pct',0):.1f}%"],
            ["Windows analysed", str(summary.get("windows_analysed", 0))],
            ["Video duration", f"{summary.get('video',{}).get('duration_s',0):.1f} s"],
            ["Video frame size", f"{summary.get('video',{}).get('width',0)} x {summary.get('video',{}).get('height',0)}"]]
    t = Table(rows, colWidths=[83*mm, 78*mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#14243A")),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
        ("FONTSIZE",(0,0),(-1,-1),8),
        ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#D5DEE6")),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, colors.HexColor("#F5F8FA")]),
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),6), ("RIGHTPADDING",(0,0),(-1,-1),6),
        ("TOPPADDING",(0,0),(-1,-1),5), ("BOTTOMPADDING",(0,0),(-1,-1),5),
    ]))
    story += [t, Paragraph("2. Fix-first counterfactual ranking", styles["MH1"])]

    if ranking is None or ranking.empty:
        story.append(Paragraph("No confirmed obstruction candidates were present in the site configuration.", styles["MB"]))
    else:
        table_rows = [["Rank", "Candidate", "Type", "Restored compliant-path minutes", "Mean width gain"]]
        for _, r in ranking.head(12).iterrows():
            table_rows.append([
                str(r.get("priority_rank", "")), str(r.get("fix_id", "")), str(r.get("fix_type", "")),
                f"{float(r.get('compliant_path_minutes_restored',0)):.2f}",
                f"{float(r.get('mean_width_gain_m',0)):.2f} m",
            ])
        rt = Table(table_rows, colWidths=[12*mm, 23*mm, 31*mm, 55*mm, 35*mm], repeatRows=1)
        rt.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#245B86")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
            ("FONTSIZE",(0,0),(-1,-1),7),
            ("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#D5DEE6")),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, colors.HexColor("#F5F8FA")]),
            ("VALIGN",(0,0),(-1,-1),"TOP"),
            ("LEFTPADDING",(0,0),(-1,-1),4), ("RIGHTPADDING",(0,0),(-1,-1),4),
            ("TOPPADDING",(0,0),(-1,-1),4), ("BOTTOMPADDING",(0,0),(-1,-1),4),
        ]))
        story.append(rt)
        story.append(Spacer(1, 4))
        for _, r in ranking.head(8).iterrows():
            story.append(Paragraph(f"<b>{escape(str(r.get('fix_id','')))} - {escape(str(r.get('obstruction_label','')))}</b>: {escape(str(r.get('recommendation','')))}", styles["MSmall"]))

    story.append(Paragraph("3. Continuity timeline", styles["MH1"]))
    if timeline is not None and not timeline.empty:
        sample = timeline.head(20)
        time_rows = [["Start (s)", "End (s)", "Width (m)", "Route connected", "Meets criterion"]]
        for _, r in sample.iterrows():
            time_rows.append([f"{r.start_s:.1f}", f"{r.end_s:.1f}", f"{r.max_clear_width_m:.2f}", str(bool(r.continuous_route)), str(bool(r.meets_required_width))])
        tt = Table(time_rows, colWidths=[25*mm,25*mm,28*mm,42*mm,45*mm], repeatRows=1)
        tt.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#14243A")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
            ("FONTSIZE",(0,0),(-1,-1),7.5),
            ("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#D5DEE6")),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, colors.HexColor("#F5F8FA")]),
        ]))
        story.append(tt)
        if len(timeline) > 20:
            story.append(Paragraph(f"Showing first 20 of {len(timeline)} windows. Full timeline is in the CSV export.", styles["MSmall"]))

    if trajectory_metrics:
        story.append(Paragraph("4. Optional road-user trajectory measures", styles["MH1"]))
        story.append(Paragraph(
            f"Pedestrian-seconds in carriageway: {trajectory_metrics.get('pedestrian_seconds_in_carriageway',0):.2f}; "
            f"spillover seconds per 100 pedestrian tracks: {trajectory_metrics.get('spillover_seconds_per_100_pedestrian_tracks',0):.2f}; "
            f"candidate close-pass pairs: {trajectory_metrics.get('close_pass_events',0)}.", styles["MB"]))
        story.append(Paragraph(str(trajectory_metrics.get("interpretation", "")), styles["MSmall"]))

    story += [Paragraph("5. Validation and limitations", styles["MH1"]),
              Paragraph("Tape-measure comparison, calibration error, obstacle annotation agreement and manual event review must be recorded separately. Width values are grid estimates and require independent field checks. A fixed-camera homography is not valid after the camera moves or zooms. Geometric clear width is not a complete accessibility assessment. Candidate close passes are screening outputs and are not crash predictions. Simulated object removal is not a real intervention or before/after study.", styles["MB"]),
              Paragraph("MARG-SAFE | Generated by the local audit prototype. Verify the site-specific width criterion and every proposed action with the responsible road-safety/engineering authority.", styles["MSmall"])]
    doc.build(story)
    return buffer.getvalue()
