"""Reports router — compliance-grade PDF generation with ReportLab."""
import io
import json
import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether, Frame, PageTemplate,
    BaseDocTemplate, NextPageTemplate,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from database.connection import get_db
from database.models import Scan, Finding, User
from routers.auth import get_current_user
from engines.cbom_generator import generate_cbom
from engines.risk_scorer import calculate_org_risk_score, count_by_severity

router = APIRouter(prefix="/reports", tags=["reports"])
logger = logging.getLogger(__name__)

# Lattice brand colors
CYAN = colors.HexColor("#00D4FF")
PURPLE = colors.HexColor("#7C3AED")
DARK_PURPLE = colors.HexColor("#5B21B6")
GREEN = colors.HexColor("#00FF88")
RED = colors.HexColor("#FF4444")
ORANGE = colors.HexColor("#FF8C00")
YELLOW = colors.HexColor("#FFD700")
DARK = colors.HexColor("#080C18")
DARK_BG = colors.HexColor("#0A0F1E")
LIGHT_BG = colors.HexColor("#F5F7FA")
WHITE = colors.white
LIGHT_GREY = colors.HexColor("#E5E7EB")
MED_GREY = colors.HexColor("#9CA3AF")
DARK_GREY = colors.HexColor("#374151")
TEXT_DARK = colors.HexColor("#111827")
TEXT_LIGHT = colors.HexColor("#6B7280")

PAGE_W, PAGE_H = A4
MARGIN = 20 * mm
CONTENT_W = PAGE_W - 2 * MARGIN


def _severity_color(level: str):
    return {
        "critical": RED,
        "high": ORANGE,
        "medium": YELLOW,
        "low": CYAN,
        "safe": GREEN,
    }.get(level, MED_GREY)


def _severity_bg(level: str):
    return {
        "critical": colors.HexColor("#FEF2F2"),
        "high": colors.HexColor("#FFF7ED"),
        "medium": colors.HexColor("#FFFBEB"),
        "low": colors.HexColor("#EFF6FF"),
        "safe": colors.HexColor("#F0FDF4"),
    }.get(level, LIGHT_BG)


def _own_scan(scan_id: str, user: User, db: Session) -> Scan:
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    if str(scan.user_id) != str(user.id):
        raise HTTPException(status_code=403, detail="Not your scan")
    return scan


def _build_styles():
    """Build all paragraph styles used in the report."""
    styles = getSampleStyleSheet()
    return {
        "cover_title": ParagraphStyle(
            "CoverTitle", fontSize=36, leading=44, textColor=WHITE,
            alignment=TA_CENTER, spaceAfter=8, fontName="Helvetica-Bold",
        ),
        "cover_subtitle": ParagraphStyle(
            "CoverSubtitle", fontSize=16, leading=22, textColor=CYAN,
            alignment=TA_CENTER, spaceAfter=20, fontName="Helvetica",
        ),
        "cover_meta": ParagraphStyle(
            "CoverMeta", fontSize=11, leading=16, textColor=colors.HexColor("#94A3B8"),
            alignment=TA_CENTER, spaceAfter=4, fontName="Helvetica",
        ),
        "h1": ParagraphStyle(
            "H1", fontSize=20, leading=26, textColor=DARK, spaceBefore=16,
            spaceAfter=8, fontName="Helvetica-Bold", borderWidth=0,
            borderPadding=0, borderColor=PURPLE, borderRadius=2,
        ),
        "h2": ParagraphStyle(
            "H2", fontSize=14, leading=18, textColor=DARK, spaceBefore=12,
            spaceAfter=6, fontName="Helvetica-Bold",
        ),
        "h3": ParagraphStyle(
            "H3", fontSize=11, leading=15, textColor=DARK_PURPLE, spaceBefore=8,
            spaceAfter=4, fontName="Helvetica-Bold",
        ),
        "body": ParagraphStyle(
            "Body", fontSize=9.5, leading=13.5, textColor=TEXT_DARK,
            spaceAfter=4, fontName="Helvetica", alignment=TA_JUSTIFY,
        ),
        "body_bold": ParagraphStyle(
            "BodyBold", fontSize=9.5, leading=13.5, textColor=TEXT_DARK,
            spaceAfter=4, fontName="Helvetica-Bold", alignment=TA_JUSTIFY,
        ),
        "small": ParagraphStyle(
            "Small", fontSize=8, leading=11, textColor=TEXT_LIGHT,
            spaceAfter=2, fontName="Helvetica",
        ),
        "small_center": ParagraphStyle(
            "SmallCenter", fontSize=8, leading=11, textColor=TEXT_LIGHT,
            spaceAfter=2, fontName="Helvetica", alignment=TA_CENTER,
        ),
        "table_header": ParagraphStyle(
            "TableHeader", fontSize=7.5, leading=10, textColor=WHITE,
            fontName="Helvetica-Bold", alignment=TA_CENTER,
        ),
        "table_cell": ParagraphStyle(
            "TableCell", fontSize=7.5, leading=10, textColor=TEXT_DARK,
            fontName="Helvetica", alignment=TA_LEFT,
        ),
        "table_cell_center": ParagraphStyle(
            "TableCellCenter", fontSize=7.5, leading=10, textColor=TEXT_DARK,
            fontName="Helvetica", alignment=TA_CENTER,
        ),
        "table_cell_right": ParagraphStyle(
            "TableCellRight", fontSize=7.5, leading=10, textColor=TEXT_DARK,
            fontName="Helvetica", alignment=TA_RIGHT,
        ),
        "badge_critical": ParagraphStyle(
            "BadgeCritical", fontSize=7, leading=9, textColor=WHITE,
            fontName="Helvetica-Bold", alignment=TA_CENTER, backColor=RED,
        ),
        "badge_high": ParagraphStyle(
            "BadgeHigh", fontSize=7, leading=9, textColor=WHITE,
            fontName="Helvetica-Bold", alignment=TA_CENTER, backColor=ORANGE,
        ),
        "badge_medium": ParagraphStyle(
            "BadgeMedium", fontSize=7, leading=9, textColor=DARK,
            fontName="Helvetica-Bold", alignment=TA_CENTER, backColor=YELLOW,
        ),
        "badge_low": ParagraphStyle(
            "BadgeLow", fontSize=7, leading=9, textColor=DARK,
            fontName="Helvetica-Bold", alignment=TA_CENTER, backColor=CYAN,
        ),
        "badge_safe": ParagraphStyle(
            "BadgeSafe", fontSize=7, leading=9, textColor=WHITE,
            fontName="Helvetica-Bold", alignment=TA_CENTER, backColor=GREEN,
        ),
    }


def _risk_badge(risk_level: str, styles):
    """Return a styled badge paragraph for risk level."""
    style_map = {
        "critical": styles["badge_critical"],
        "high": styles["badge_high"],
        "medium": styles["badge_medium"],
        "low": styles["badge_low"],
        "safe": styles["badge_safe"],
    }
    return Paragraph(risk_level.upper(), style_map.get(risk_level, styles["table_cell_center"]))


def _cover_page(scan, findings, risk_score, counts, styles):
    """Build cover page elements."""
    risk_label = "CRITICAL" if risk_score >= 80 else "HIGH" if risk_score >= 50 else "MEDIUM" if risk_score >= 25 else "LOW"
    risk_color = RED if risk_score >= 80 else ORANGE if risk_score >= 50 else YELLOW if risk_score >= 25 else GREEN

    elements = []
    # Top spacer to center vertically
    elements.append(Spacer(1, 60 * mm))

    # Logo / Brand
    elements.append(Paragraph("LATTICE", styles["cover_title"]))
    elements.append(Paragraph("Quantum Security Audit Report", styles["cover_subtitle"]))

    elements.append(Spacer(1, 15 * mm))

    # Domain
    elements.append(Paragraph(f"<font size='14' color='#FFFFFF'>{scan.domain}</font>", styles["cover_meta"]))
    elements.append(Spacer(1, 8 * mm))

    # Risk Score Circle (visual)
    risk_display = f"""
    <para alignment="center">
    <font size='48' color='#{risk_color.hexval()[2:]}'><b>{risk_score}</b></font>
    <br/>
    <font size='14' color='#94A3B8'>{risk_label} RISK</font>
    </para>
    """
    elements.append(Paragraph(risk_display, styles["cover_meta"]))

    elements.append(Spacer(1, 15 * mm))

    # Metadata
    scan_date = scan.completed_at or scan.started_at
    elements.append(Paragraph(f"Scan ID: {str(scan.id)[:8]}...", styles["cover_meta"]))
    elements.append(Paragraph(f"Completed: {scan_date.strftime('%B %d, %Y %H:%M UTC') if scan_date else 'In Progress'}", styles["cover_meta"]))
    elements.append(Paragraph(f"Generated: {datetime.utcnow().strftime('%B %d, %Y %H:%M UTC')}", styles["cover_meta"]))
    elements.append(Paragraph("Classification: CONFIDENTIAL", styles["cover_meta"]))

    elements.append(Spacer(1, 30 * mm))
    elements.append(HRFlowable(width="40%", thickness=1, color=PURPLE))
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph("Prepared by Lattice Security · lattice.security", styles["small_center"]))

    return elements


def _executive_summary(scan, findings, risk_score, counts, styles):
    """Build executive summary section."""
    elements = []
    elements.append(Paragraph("1. Executive Summary", styles["h1"]))

    # Risk overview paragraph
    total_findings = len(findings)
    quantum_vuln = sum(1 for f in findings if getattr(f, "quantum_vulnerable", False))

    elements.append(Paragraph(
        f"This report presents results of a post-quantum cryptography (PQC) readiness assessment "
        f"for <b>{scan.domain}</b> (scan ID {str(scan.id)[:8]}…). Findings below are <b>what the automated scanners recorded</b> "
        f"for this run (TLS/certificate/network and any enabled modules); assets not observed by the scanners are not listed. "
        f"The scan recorded <b>{total_findings} finding row(s)</b>; <b>{quantum_vuln}</b> are flagged as quantum-vulnerable by the assessment logic "
        f"(Shor/Grover impact as modeled). The overall quantum-risk score is <b><font color='#{_risk_color(risk_score).hexval()[2:]}'>{risk_score} / 100</font></b> "
        f"({_risk_label(risk_score)}). This report is a point-in-time technical aid—not a formal certification—and should be validated against your full asset inventory.",
        styles["body"],
    ))

    elements.append(Spacer(1, 6))

    # Key metrics table
    metrics_data = [
        ["Metric", "Value", "Status"],
        ["Overall Risk Score", f"{risk_score} / 100", _risk_label(risk_score)],
        ["Total Cryptographic Assets", str(total_findings), ""],
        ["Quantum-Vulnerable Assets", str(quantum_vuln), "⚠️ Action Required" if quantum_vuln > 0 else "✅ Secure"],
        ["Critical Severity", str(counts["critical"]), "Immediate" if counts["critical"] > 0 else "—"],
        ["High Severity", str(counts["high"]), "Urgent" if counts["high"] > 0 else "—"],
        ["Medium Severity", str(counts["medium"]), "Planned" if counts["medium"] > 0 else "—"],
        ["Low Severity", str(counts["low"]), "Monitor" if counts["low"] > 0 else "—"],
        ["Quantum Safe", str(counts["safe"]), "✅ Compliant"],
    ]

    metrics_table = Table(metrics_data, colWidths=[70 * mm, 40 * mm, 50 * mm])
    metrics_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(metrics_table)

    elements.append(Spacer(1, 8))

    # Top 3 Risks
    critical_high = [f for f in findings if f.risk_level in ("critical", "high")]
    if critical_high:
        elements.append(Paragraph("Top Priority Risks", styles["h3"]))
        top_risks = sorted(critical_high, key=lambda x: 0 if x.risk_level == "critical" else 1)[:3]
        for i, f in enumerate(top_risks, 1):
            risk_badge_style = _severity_color(f.risk_level)
            elements.append(Paragraph(
                f"<b>{i}. {f.algorithm}</b> — {f.asset_type} at {f.location[:60]} "
                f"(<font color='#{risk_badge_style.hexval()[2:]}'><b>{f.risk_level.upper()}</b></font>)",
                styles["body"],
            ))

    # Compliance note
    elements.append(Spacer(1, 8))
    compliance_status = "NON_COMPLIANT" if counts["critical"] > 0 else "AT_RISK" if counts["high"] > 0 else "COMPLIANT"
    compliance_color = RED if compliance_status == "NON_COMPLIANT" else ORANGE if compliance_status == "AT_RISK" else GREEN
    elements.append(Paragraph(
        f"<b>Compliance Status: <font color='#{compliance_color.hexval()[2:]}'>{compliance_status}</font></b> — "
        f"NIST FIPS 203/204/205 migration recommended before 2030 deadline.",
        styles["body"],
    ))

    return elements


def _technical_findings(findings, styles):
    """Build technical findings table."""
    elements = []
    elements.append(Paragraph("2. Technical Findings", styles["h1"]))

    if not findings:
        elements.append(Paragraph(
            "No cryptographic findings were recorded for this scan. This does not prove absence of cryptography—"
            "it means the enabled scanners did not emit reportable items for the scanned target in this run "
            "(unreachable host, no exposed TLS details observed, or module not run). Re-run with Network/TLS and "
            "Certificate checks enabled against a reachable host, and complement with code/container/SBOM analysis as needed.",
            styles["body"],
        ))
        return elements

    headers = [
        Paragraph("Severity", styles["table_header"]),
        Paragraph("Algorithm", styles["table_header"]),
        Paragraph("Asset Type", styles["table_header"]),
        Paragraph("Location", styles["table_header"]),
        Paragraph("Quantum Risk", styles["table_header"]),
        Paragraph("Break Year", styles["table_header"]),
        Paragraph("Recommended Fix", styles["table_header"]),
        Paragraph("Effort", styles["table_header"]),
    ]

    rows = [headers]
    for f in findings:
        qv = getattr(f, "quantum_vulnerable", False)
        qa = getattr(f, "quantum_algorithm", None) or ("Yes" if qv else "No/assessed-safe per model")
        rows.append([
            _risk_badge(getattr(f, "risk_level", "low"), styles),
            Paragraph(getattr(f, "algorithm", None) or "Unknown", styles["table_cell"]),
            Paragraph(getattr(f, "asset_type", None) or "N/A", styles["table_cell"]),
            Paragraph((getattr(f, "location", None) or "N/A")[:50], styles["table_cell"]),
            Paragraph(qa, styles["table_cell_center"]),
            Paragraph(getattr(f, "break_year_estimate", None) or "Unknown", styles["table_cell_center"]),
            Paragraph(getattr(f, "recommended_fix", None) or "Migrate to PQC / review algorithm policy", styles["table_cell"]),
            Paragraph(f"{getattr(f, 'effort_days', None)}d" if getattr(f, "effort_days", None) else "TBD", styles["table_cell_center"]),
        ])

    col_widths = [18 * mm, 28 * mm, 22 * mm, 45 * mm, 22 * mm, 18 * mm, 45 * mm, 15 * mm]

    table = Table(rows, colWidths=col_widths, repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), DARK_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]

    for i, f in enumerate(findings, start=1):
        bg = _severity_bg(getattr(f, "risk_level", "low"))
        style_cmds.append(("BACKGROUND", (0, i), (-1, i), bg))

    table.setStyle(TableStyle(style_cmds))
    elements.append(table)
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(
        "Method note: classifications and quantum flags reflect the platform’s deterministic models and scanner outputs for this run. "
        "Validate against vendor docs and full protocol captures for compliance decisions.",
        styles["small"],
    ))
    return elements


def _cbom_summary(scan, findings, styles):
    """Build CBOM summary section."""
    elements = []
    elements.append(Paragraph("3. Cryptographic Bill of Materials (CBOM) Summary", styles["h1"]))

    cbom = generate_cbom(scan, findings)
    components = cbom.get("components", [])
    vulnerabilities = cbom.get("vulnerabilities", [])
    services = cbom.get("services", [])

    total_components = len(components)
    quantum_vuln_components = len(vulnerabilities)
    safe_components = total_components - quantum_vuln_components

    elements.append(Paragraph(
        f"This scan generated a CycloneDX 1.6 compliant Cryptographic Bill of Materials (CBOM) "
        f"containing <b>{total_components} cryptographic components</b>, "
        f"<b>{quantum_vuln_components} quantum-vulnerable vulnerabilities</b>, and "
        f"<b>1 service entry</b> (the scan metadata).",
        styles["body"],
    ))

    elements.append(Spacer(1, 6))

    # CBOM stats table
    cbom_data = [
        ["CBOM Element", "Count", "Details"],
        ["Cryptographic Components", str(total_components), "Each finding mapped to a component"],
        ["Quantum-Vulnerable Components", str(quantum_vuln_components), "Requires migration to PQC"],
        ["Quantum-Safe Components", str(safe_components), "Already compliant or not applicable"],
        ["Vulnerabilities Documented", str(len(vulnerabilities)), "Mapped to CWE-327 (Broken Crypto)"],
        ["Services Recorded", "1", "Scan metadata as a service"],
        ["CBOM Format", "CycloneDX 1.6", "Industry standard SBOM format"],
        ["Serial Number", cbom.get("metadata", {}).get("serialNumber", "N/A")[:50], "Unique identifier"],
    ]

    cbom_table = Table(cbom_data, colWidths=[65 * mm, 30 * mm, 70 * mm])
    cbom_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(cbom_table)

    return elements


def _remediation_roadmap(findings, styles):
    """Build remediation roadmap with prioritized fixes and effort estimates."""
    elements = []
    elements.append(Paragraph("4. Remediation Roadmap", styles["h1"]))

    # Group by severity
    phases = [
        ("Phase 1: Critical — Immediate (0–30 days)", [f for f in findings if f.risk_level == "critical"]),
        ("Phase 2: High — Urgent (30–90 days)", [f for f in findings if f.risk_level == "high"]),
        ("Phase 3: Medium — Planned (90–180 days)", [f for f in findings if f.risk_level == "medium"]),
        ("Phase 4: Low — Monitor (180+ days)", [f for f in findings if f.risk_level == "low"]),
    ]

    total_effort = sum(f.effort_days or 0 for f in findings if f.effort_days)

    elements.append(Paragraph(
        f"Total estimated remediation effort: <b>{total_effort} person-days</b> across all phases. "
        f"Prioritization follows NIST PQC migration guidance: asymmetric algorithms (RSA, ECC, DH) "
        f"first due to Shor's algorithm, then symmetric/hash with Grover's algorithm considerations.",
        styles["body"],
    ))

    elements.append(Spacer(1, 6))

    for phase_title, phase_findings in phases:
        if not phase_findings:
            continue

        elements.append(Paragraph(phase_title, styles["h2"]))

        phase_data = [["#", "Algorithm", "Location", "Fix Standard", "Effort", "Priority"]]
        for idx, f in enumerate(phase_findings, 1):
            phase_data.append([
                Paragraph(str(idx), styles["table_cell_center"]),
                Paragraph(f.algorithm or "N/A", styles["table_cell"]),
                Paragraph((f.location or "N/A")[:40], styles["table_cell"]),
                Paragraph(f.fix_standard or "ML-KEM-768 / ML-DSA-65", styles["table_cell"]),
                Paragraph(f"{f.effort_days}d" if f.effort_days else "TBD", styles["table_cell_center"]),
                Paragraph(f.risk_level.upper(), _risk_badge(f.risk_level, styles).style),
            ])

        phase_table = Table(phase_data, colWidths=[10 * mm, 30 * mm, 45 * mm, 40 * mm, 15 * mm, 20 * mm], repeatRows=1)
        phase_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), DARK_PURPLE),
            ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GREY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_BG]),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ]))
        # Color severity column
        for i, f in enumerate(phase_findings, start=1):
            bg = _severity_bg(f.risk_level)
            phase_table.setStyle(TableStyle([("BACKGROUND", (0, i), (-1, i), bg)]))

        elements.append(phase_table)
        elements.append(Spacer(1, 6))

    # Lattice Layer recommendations
    elements.append(Paragraph("Phase 5: Lattice Layer — Instant Protection", styles["h2"]))
    elements.append(Paragraph(
        "While code migration is in progress, Lattice Layer products provide immediate quantum-safe protection "
        "with zero code changes:",
        styles["body"],
    ))

    lattice_items = [
        "Lattice Proxy — Terminates TLS 1.3, upgrades to ML-KEM-768 + X25519 hybrid KEM in <10 minutes",
        "Lattice SDK — Single import replaces crypto primitives with FIPS 203/204/205 implementations",
        "Lattice KMS — Quantum-safe key management via API, FIPS 140-3 Level 3 compliant",
        "Lattice Certificates — ML-DSA-65 certificates, quantum-safe for 30+ years",
        "Lattice Zero Trust — Every internal connection quantum-safe, ML-DSA-65 identity",
        "Lattice Agility — Auto-updates to future PQC standards, crypto-agile by design",
    ]

    for item in lattice_items:
        elements.append(Paragraph(f"• {item}", styles["body"]))

    return elements


def _appendix_raw_findings(findings, styles):
    """Build appendix with raw findings JSON."""
    elements = []
    elements.append(PageBreak())
    elements.append(Paragraph("Appendix A: Raw Findings Data", styles["h1"]))

    elements.append(Paragraph(
        "The following is the complete raw findings data in JSON format for programmatic consumption "
        "and integration with SIEM/SOAR platforms.",
        styles["body"],
    ))

    elements.append(Spacer(1, 6))

    findings_json = []
    for f in findings:
        findings_json.append({
            "id": str(f.id),
            "asset_type": f.asset_type,
            "location": f.location,
            "algorithm": f.algorithm,
            "risk_level": f.risk_level,
            "quantum_vulnerable": f.quantum_vulnerable,
            "quantum_algorithm": f.quantum_algorithm,
            "primitive_family": f.primitive_family,
            "post_quantum_effective_bits": f.post_quantum_effective_bits,
            "classical_security_bits": f.classical_security_bits,
            "key_size_bits": f.key_size_bits,
            "break_year_estimate": f.break_year_estimate,
            "recommended_fix": f.recommended_fix,
            "fix_standard": f.fix_standard,
            "effort_days": f.effort_days,
            "details": f.details,
            "regulatory_impact": f.regulatory_impact,
            "components": f.components,
            "detected_by": f.detected_by,
            "inferred": f.inferred,
        })

    json_str = json.dumps(findings_json, indent=2)

    # Use a monospace style for JSON
    code_style = ParagraphStyle(
        "Code", fontSize=6.5, leading=8.5,
        fontName="Courier", alignment=TA_LEFT, backColor=colors.HexColor("#1E1E1E"),
        textColor=colors.HexColor("#D4D4D4"), leftIndent=4, rightIndent=4,
        spaceBefore=4, spaceAfter=4,
    )

    # Escape for ReportLab
    json_escaped = json_str.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    json_escaped = json_escaped.replace("\n", "<br/>").replace("  ", "&nbsp;&nbsp;")

    elements.append(Paragraph(f"<font face='Courier' size='6.5' color='#D4D4D4'>{json_escaped}</font>", code_style))

    return elements


def _risk_color(score):
    if score >= 80: return RED
    if score >= 50: return ORANGE
    if score >= 25: return YELLOW
    return GREEN


def _risk_label(score):
    if score >= 80: return "CRITICAL"
    if score >= 50: return "HIGH"
    if score >= 25: return "MEDIUM"
    return "LOW"


def _build_pdf(scan, findings):
    """Build the complete PDF document."""
    buf = io.BytesIO()
    styles = _build_styles()

    risk_score = scan.risk_score or 0
    counts = count_by_severity([{
        "risk_level": f.risk_level,
        "quantum_vulnerable": f.quantum_vulnerable,
    } for f in findings])

    # Create document with custom page templates
    doc = BaseDocTemplate(
        buf, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=MARGIN,
    )

    # Frame for cover page (full page)
    cover_frame = Frame(
        MARGIN, MARGIN, CONTENT_W, PAGE_H - 2 * MARGIN,
        id="cover_frame",
    )

    # Frame for content pages (with header/footer space)
    content_frame = Frame(
        MARGIN, MARGIN + 15 * mm, CONTENT_W, PAGE_H - 2 * MARGIN - 25 * mm,
        id="content_frame",
    )

    def cover_page_template(canvas, doc):
        """Draw cover page background."""
        canvas.saveState()
        # Dark gradient background
        canvas.setFillColor(DARK)
        canvas.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
        # Accent line
        canvas.setStrokeColor(CYAN)
        canvas.setLineWidth(2)
        canvas.line(MARGIN, PAGE_H - 80 * mm, MARGIN + 100 * mm, PAGE_H - 80 * mm)
        # Footer
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(MED_GREY)
        canvas.drawCentredString(PAGE_W / 2, 15 * mm, "Lattice Security — Confidential")
        canvas.restoreState()

    def content_page_template(canvas, doc):
        """Draw header/footer on content pages."""
        canvas.saveState()
        # Header line
        canvas.setStrokeColor(PURPLE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, PAGE_H - 12 * mm, PAGE_W - MARGIN, PAGE_H - 12 * mm)
        # Header text
        canvas.setFont("Helvetica-Bold", 7)
        canvas.setFillColor(PURPLE)
        canvas.drawString(MARGIN, PAGE_H - 10 * mm, "LATTICE QUANTUM SECURITY AUDIT")
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(TEXT_LIGHT)
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 10 * mm, f"{scan.domain} · {str(scan.id)[:8]}")
        # Footer
        canvas.setStrokeColor(LIGHT_GREY)
        canvas.setLineWidth(0.3)
        canvas.line(MARGIN, 15 * mm, PAGE_W - MARGIN, 15 * mm)
        canvas.setFont("Helvetica", 6)
        canvas.setFillColor(TEXT_LIGHT)
        canvas.drawString(MARGIN, 10 * mm, "CONFIDENTIAL")
        canvas.drawCentredString(PAGE_W / 2, 10 * mm, f"Page {doc.page}")
        canvas.drawRightString(PAGE_W - MARGIN, 10 * mm, datetime.utcnow().strftime("%Y-%m-%d"))
        canvas.restoreState()

    cover_template = PageTemplate(id="cover", frames=[cover_frame], onPage=cover_page_template)
    content_template = PageTemplate(id="content", frames=[content_frame], onPage=content_page_template)

    doc.addPageTemplates([cover_template, content_template])

    # Build story
    story = []

    # ===== COVER PAGE =====
    story.extend(_cover_page(scan, findings, risk_score, counts, styles))
    story.append(NextPageTemplate("content"))
    story.append(PageBreak())

    # ===== TABLE OF CONTENTS =====
    story.append(Paragraph("Table of Contents", styles["h1"]))
    story.append(Spacer(1, 4))
    toc_items = [
        ("1.", "Executive Summary"),
        ("2.", "Technical Findings"),
        ("3.", "Cryptographic Bill of Materials (CBOM) Summary"),
        ("4.", "Remediation Roadmap"),
        ("", "Appendix A: Raw Findings Data"),
    ]
    for num, title in toc_items:
        story.append(Paragraph(f"{num} &nbsp; {title}", styles["body"]))
    story.append(PageBreak())

    # ===== EXECUTIVE SUMMARY =====
    story.extend(_executive_summary(scan, findings, risk_score, counts, styles))
    story.append(PageBreak())

    # ===== TECHNICAL FINDINGS =====
    story.extend(_technical_findings(findings, styles))
    story.append(PageBreak())

    # ===== CBOM SUMMARY =====
    story.extend(_cbom_summary(scan, findings, styles))
    story.append(PageBreak())

    # ===== REMEDIATION ROADMAP =====
    story.extend(_remediation_roadmap(findings, styles))
    story.append(PageBreak())

    # ===== APPENDIX =====
    story.extend(_appendix_raw_findings(findings, styles))

    # Build
    doc.build(story)
    buf.seek(0)
    return buf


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

    buf = _build_pdf(scan, findings)
    logger.info("Professional PDF report generated for scan %s", scan_id)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="lattice-report-{scan_id}.pdf"'},
    )