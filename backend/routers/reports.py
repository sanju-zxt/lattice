"""Reports router — compliance-grade PDF generation with ReportLab."""
import io
import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from database.connection import get_db
from database.models import Scan, Finding, User
from routers.auth import get_current_user

router = APIRouter(prefix="/reports", tags=["reports"])
logger = logging.getLogger(__name__)

CYAN = colors.HexColor("#00D4FF")
PURPLE = colors.HexColor("#7C3AED")
GREEN = colors.HexColor("#00FF88")
RED = colors.HexColor("#FF4444")
DARK = colors.HexColor("#080C18")


def _severity_color(level: str):
    return {
        "critical": RED,
        "high": colors.HexColor("#FF8C00"),
        "medium": colors.HexColor("#FFD700"),
        "low": CYAN,
        "safe": GREEN,
    }.get(level, colors.grey)


def _own_scan(scan_id: str, user: User, db: Session) -> Scan:
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    if str(scan.user_id) != str(user.id):
        raise HTTPException(status_code=403, detail="Not your scan")
    return scan


@router.get("/{scan_id}/pdf")
def generate_pdf(
    scan_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scan = _own_scan(scan_id, user, db)
    findings = db.query(Finding).filter(Finding.scan_id == scan.id).all()
    if not findings and scan.status != "completed":
        raise HTTPException(status_code=400, detail="Scan not complete yet")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=15 * mm, leftMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleX", parent=styles["Title"], textColor=DARK, fontSize=22, spaceAfter=4)
    h2 = ParagraphStyle("H2X", parent=styles["Heading2"], textColor=DARK, fontSize=14, spaceBefore=10, spaceAfter=6)
    body = ParagraphStyle("BodyX", parent=styles["BodyText"], textColor=colors.HexColor("#333333"), fontSize=9.5, leading=13)
    small = ParagraphStyle("SmallX", parent=styles["BodyText"], fontSize=8, textColor=colors.HexColor("#666666"))

    story = []
    story.append(Paragraph("Lattice — Quantum Security Audit Report", title_style))
    story.append(Paragraph(f"Domain: {scan.domain}", body))
    story.append(Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')} · Scan ID: {scan_id}", small))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=CYAN))

    risk = scan.risk_score or 0
    risk_label = "CRITICAL" if risk >= 80 else "HIGH" if risk >= 50 else "MEDIUM" if risk >= 25 else "LOW"
    risk_color = RED if risk >= 80 else colors.HexColor("#FF8C00") if risk >= 50 else colors.HexColor("#FFD700") if risk >= 25 else GREEN

    story.append(Spacer(1, 8))
    story.append(Paragraph("Executive Summary", h2))
    story.append(Paragraph(
        f"This report summarizes the post-quantum cryptography readiness of <b>{scan.domain}</b>. "
        f"Overall quantum-risk score: <b><font color='#{risk_color.hexval()[2:]}'>{risk} / 100 ({risk_label})</font></b>. "
        "Findings identify cryptographic algorithms that will be broken by cryptographically-relevant "
        "quantum computers and the recommended FIPS 203/204/205 replacements.", body))

    summary = Table([
        ["Risk Score", f"{risk} / 100 — {risk_label}"],
        ["Assets Scanned", str(scan.total_assets or 0)],
        ["Critical", str(scan.critical_count or 0)],
        ["High", str(scan.high_count or 0)],
        ["Medium", str(scan.medium_count or 0)],
        ["Low", str(scan.low_count or 0)],
        ["Quantum Safe", str(scan.safe_count or 0)],
    ], colWidths=[40 * mm, 110 * mm])
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#0A0F1E")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.white),
        ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#F5F7FA")),
        ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#111827")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
    ]))
    story.append(Spacer(1, 6))
    story.append(summary)

    if findings:
        story.append(Spacer(1, 8))
        story.append(Paragraph("Findings", h2))
        rows = [["Severity", "Algorithm", "Location", "Type", "Break Year", "Effort"]]
        for f in findings:
            rows.append([
                f.risk_level or "low",
                f.algorithm or "",
                (f.location or "")[:40],
                f.asset_type or "",
                f.break_year_estimate or "N/A",
                f"{f.effort_days}d" if f.effort_days else "N/A",
            ])
        table = Table(rows, colWidths=[20 * mm, 35 * mm, 55 * mm, 25 * mm, 20 * mm, 15 * mm], repeatRows=1)
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A0F1E")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        for i, f in enumerate(findings, start=1):
            style.append(("BACKGROUND", (0, i), (0, i), _severity_color(f.risk_level)))
        table.setStyle(TableStyle(style))
        story.append(table)

        story.append(Spacer(1, 10))
        story.append(Paragraph("Recommended Actions", h2))
        for f in [x for x in findings if x.recommended_fix][:12]:
            story.append(Paragraph(
                f"• <b>{f.algorithm}</b> ({f.risk_level}): {f.recommended_fix}"
                + (f" — <i>{f.fix_standard}</i>" if f.fix_standard else ""),
                body,
            ))

    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=1, color=PURPLE))
    story.append(Paragraph(
        "Lattice recommends migrating all identified cryptography to ML-KEM-768 (FIPS 203), "
        "ML-DSA-65 (FIPS 204) and SLH-DSA (FIPS 205) before the NIST 2030 deadline. "
        "Contact Lattice for a full migration roadmap.", small,
    ))
    story.append(Paragraph("Generated by Lattice Security — Confidential", small))

    doc.build(story)
    buf.seek(0)
    logger.info("PDF report generated for scan %s", scan_id)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="lattice-report-{scan_id}.pdf"'},
    )