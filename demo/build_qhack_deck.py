# -*- coding: utf-8 -*-
"""Build the Q-HACK INDIA 2026 submission deck for Lattice (10 slides, 16:9, dark theme).

All numbers come from README.md / AGENTS.md or live API verification (2026-10-06).
Run: python build_qhack_deck.py
"""
import shutil
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.oxml.ns import qn

OUT1 = r"C:\Users\Sanju\Downloads\Q-Hack_India26.pptx"
OUT2 = r"C:\Users\Sanju\lattice\demo\Q-Hack_India26.pptx"

BG      = RGBColor(0x08, 0x0C, 0x18)
CYAN    = RGBColor(0x00, 0xD4, 0xFF)
VIOLET  = RGBColor(0x7C, 0x3A, 0xED)
WHITE   = RGBColor(0xE2, 0xE8, 0xF0)
TITLE_C = RGBColor(0xF8, 0xFA, 0xFC)
MUTED   = RGBColor(0x94, 0xA3, 0xB8)
FOOT    = RGBColor(0x64, 0x74, 0x8B)
PANEL   = RGBColor(0x0E, 0x16, 0x26)
PANEL2  = RGBColor(0x0D, 0x14, 0x24)
PANEL3  = RGBColor(0x11, 0x1A, 0x2E)
HEADBG  = RGBColor(0x10, 0x2A, 0x44)
LINE    = RGBColor(0x1E, 0x29, 0x3B)
CALLOUT = RGBColor(0x14, 0x10, 0x2E)
FONT    = "Segoe UI"

FOOTER_TEXT = "Q-HACK INDIA 2026 | Quantum Security & Cryptography"
TOTAL = 10

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def new_slide():
    s = prs.slides.add_slide(BLANK)
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()
    bg.shadow.inherit = False
    return s


def textbox(slide, l, t, w, h):
    tb = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    return tf


def para(tf, text, size, color, bold=False, italic=False, align=PP_ALIGN.LEFT,
         first=False, space_after=8, space_before=0, line_spacing=1.05):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    p.space_after = Pt(space_after)
    p.space_before = Pt(space_before)
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return p


def add_title(slide, text):
    tf = textbox(slide, 0.6, 0.42, 12.13, 0.95)
    para(tf, text, 34, TITLE_C, bold=True, first=True, space_after=0)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.62), Inches(1.34),
                                 Inches(1.7), Inches(0.06))
    bar.fill.solid()
    bar.fill.fore_color.rgb = VIOLET
    bar.line.fill.background()
    bar.shadow.inherit = False


def add_footer(slide, idx):
    ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(6.86),
                                Inches(12.13), Inches(0.012))
    ln.fill.solid()
    ln.fill.fore_color.rgb = LINE
    ln.line.fill.background()
    ln.shadow.inherit = False
    tf = textbox(slide, 0.6, 6.95, 9.5, 0.35)
    para(tf, FOOTER_TEXT, 10, FOOT, first=True, space_after=0)
    tf2 = textbox(slide, 11.2, 6.95, 1.53, 0.35)
    para(tf2, f"{idx} / {TOTAL}", 10, FOOT, align=PP_ALIGN.RIGHT, first=True, space_after=0)


def bullets(slide, items, top, left=0.9, width=11.5, size=18, gap=12):
    tf = textbox(slide, left, top, width, 5.0 - (top - 1.9))
    for i, item in enumerate(items):
        para(tf, "\u2022  " + item, size, WHITE, first=(i == 0), space_after=gap)
    return tf


def panel(slide, l, t, w, h, fill=PANEL, border=LINE, border_pt=1.0, radius=0.06):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(l), Inches(t),
                                Inches(w), Inches(h))
    try:
        sh.adjustments[0] = radius
    except (IndexError, ValueError):
        pass
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    sh.shadow.inherit = False
    sh.text_frame.word_wrap = True
    return sh


def no_table_style(table):
    tbl = table._tbl
    tblPr = tbl.tblPr
    el = tblPr.find(qn("a:tableStyleId"))
    if el is None:
        el = tblPr.makeelement(qn("a:tableStyleId"), {})
        tblPr.append(el)
    el.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # No Style, No Grid


def add_table(slide, data, l, t, w, col_widths, head_h=0.36, row_h=0.34, size=16):
    rows, cols = len(data), len(data[0])
    shape = slide.shapes.add_table(rows, cols, Inches(l), Inches(t), Inches(w),
                                   Inches(head_h + row_h * (rows - 1)))
    table = shape.table
    no_table_style(table)
    for i, cw in enumerate(col_widths):
        table.columns[i].width = Inches(cw)
    for ri, row in enumerate(data):
        table.rows[ri].height = Inches(head_h if ri == 0 else row_h)
        for ci, val in enumerate(row):
            cell = table.cell(ri, ci)
            cell.margin_left = cell.margin_right = Inches(0.1)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if ri == 0:
                cell.fill.fore_color.rgb = HEADBG
            else:
                cell.fill.fore_color.rgb = PANEL2 if ri % 2 else PANEL3
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.bold = (ri == 0)
            r.font.color.rgb = CYAN if ri == 0 else WHITE
    return table


def note(slide, text, l, t, w, size=15, color=MUTED, italic=False):
    tf = textbox(slide, l, t, w, 0.7)
    para(tf, text, size, color, italic=italic, first=True, space_after=0)
    return tf


def callout(slide, l, t, w, h, lead, rest, size=17):
    sh = panel(slide, l, t, w, h, fill=CALLOUT, border=VIOLET, border_pt=1.25, radius=0.08)
    tf = sh.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.25)
    tf.margin_top = tf.margin_bottom = Inches(0.1)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.line_spacing = 1.1
    r1 = p.add_run()
    r1.text = lead
    r1.font.name = FONT
    r1.font.size = Pt(size)
    r1.font.bold = True
    r1.font.color.rgb = CYAN
    r2 = p.add_run()
    r2.text = rest
    r2.font.name = FONT
    r2.font.size = Pt(size)
    r2.font.color.rgb = WHITE
    return sh


# ---------------------------------------------------------------- slide 1: title
s = new_slide()
tf = textbox(s, 1.0, 2.05, 11.3, 0.4)
para(tf, "Q-HACK INDIA 2026  \u00b7  TRACK: QUANTUM SECURITY & CRYPTOGRAPHY",
     16, CYAN, bold=True, first=True, space_after=0)
tf = textbox(s, 1.0, 2.6, 11.3, 1.9)
p = tf.paragraphs[0]
p.line_spacing = 1.08
r = p.add_run(); r.text = "Lattice: "
r.font.name = FONT; r.font.size = Pt(40); r.font.bold = True; r.font.color.rgb = CYAN
r = p.add_run(); r.text = "Post-Quantum Risk Intelligence for Systems You Already Run"
r.font.name = FONT; r.font.size = Pt(40); r.font.bold = True; r.font.color.rgb = TITLE_C
bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.0), Inches(4.75),
                         Inches(2.2), Inches(0.06))
bar.fill.solid(); bar.fill.fore_color.rgb = VIOLET
bar.line.fill.background(); bar.shadow.inherit = False
tf = textbox(s, 1.0, 5.0, 11.3, 0.5)
para(tf, "Scan \u2192 quantum assessment \u2192 reasoned risk report", 20, MUTED,
     first=True, space_after=0)
tf = textbox(s, 1.0, 5.7, 11.3, 0.5)
para(tf, "Team: [TEAM NAME]  \u00b7  [member 1]  \u00b7  [member 2]  \u00b7  [member 3]",
     17, WHITE, first=True, space_after=0)
add_footer(s, 1)

# ---------------------------------------------------------------- slide 2: problem
s = new_slide()
add_title(s, "Problem: the crypto inventory blind spot")
bullets(s, [
    "Harvest now, decrypt later: adversaries store your ciphertext today.",
    "Crypto inventory is a blind spot for most security teams.",
    "RSA and ECDSA hide across certificates, TLS, images and code.",
    "Migration takes years \u2014 teams cannot plan what they cannot see.",
], top=1.95)
callout(s, 0.9, 5.15, 11.5, 1.0,
        "The question: ",
        "what inside my estate actually breaks when a quantum computer arrives?",
        size=19)
add_footer(s, 2)

# ---------------------------------------------------------------- slide 3: why quantum
s = new_slide()
add_title(s, "Why quantum analysis is required")
bullets(s, [
    "Shor breaks RSA, DH, ECDSA, EdDSA \u2014 they stop existing.",
    "Grover halves symmetric strength: AES-256 \u2248 128 effective bits.",
    "Classical scanners match algorithm names, not consequences.",
    "Severity must follow evidence, not labels.",
    "Scale requires quantum-derived verdicts, not manual checklists.",
], top=1.95, gap=14)
add_footer(s, 3)

# ---------------------------------------------------------------- slide 4: solution
s = new_slide()
add_title(s, "Solution: scan, assess, explain")
bullets(s, [
    "Scans certificates, networks, containers and source code.",
    "Assesses each primitive against Shor and Grover.",
    "Reports risk 0\u2013100 with reasoning and provenance attached.",
    "Unknown stays unknown \u2014 never rounded up to safe.",
], top=1.95, gap=14)
callout(s, 0.9, 5.3, 11.5, 1.0,
        "\u201cLattice refuses to claim protection ",
        "it has not demonstrated.\u201d", size=20)
add_footer(s, 4)

# ---------------------------------------------------------------- slide 5: how it works
s = new_slide()
add_title(s, "How it works")
boxes = [
    ("Scanners", "cert \u00b7 network \u00b7 container \u00b7 code"),
    ("Quantum Engine", "Shor / Grover circuits + published tables"),
    ("Risk Scorer", "0\u2013100, reasoning retained"),
    ("Products", "CBOM \u00b7 PDF \u00b7 dashboard \u2192 six layers"),
]
bt, bh, bw = 2.0, 1.9, 2.66
for i, (label, sub) in enumerate(boxes):
    l = 0.6 + i * (bw + 0.5)
    box = panel(s, l, bt, bw, bh, fill=PANEL, border=LINE, radius=0.07)
    if i == 1:
        box.line.color.rgb = VIOLET
        box.line.width = Pt(1.5)
    tfb = box.text_frame
    tfb.vertical_anchor = MSO_ANCHOR.MIDDLE
    tfb.margin_left = tfb.margin_right = Inches(0.12)
    para(tfb, label, 17, CYAN, bold=True, align=PP_ALIGN.CENTER, first=True,
         space_after=6)
    para(tfb, sub, 16, MUTED, align=PP_ALIGN.CENTER, space_after=0, line_spacing=1.0)
    if i < 3:
        ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(l + bw + 0.06),
                                Inches(bt + bh / 2 - 0.17), Inches(0.38), Inches(0.34))
        ar.fill.solid(); ar.fill.fore_color.rgb = VIOLET
        ar.line.fill.background(); ar.shadow.inherit = False
tf = textbox(s, 0.6, 4.5, 12.13, 1.0)
para(tf, "61 API routes \u2014 every severity ships with explanation, evidence and provenance.",
     17, WHITE, align=PP_ALIGN.CENTER, first=True, space_after=6)
para(tf, "Pure-Python FIPS 203 ML-KEM-768 and FIPS 204 ML-DSA-65 live in security/.",
     17, MUTED, align=PP_ALIGN.CENTER, space_after=0)
add_footer(s, 5)

# ---------------------------------------------------------------- slide 6: quantum engine
s = new_slide()
add_title(s, "The quantum engine: measured, not claimed")
note(s, "Qiskit-Aer runs Shor's period-finding circuit; periods verified classically.",
     0.6, 1.5, 6.0, size=15)
note(s, "Aer simulator, 4096 shots; \u03c0/4 fitted across all points.",
     6.9, 1.5, 5.85, size=15)
shor = [
    ["N", "Factor", "Verified period", "Circuit ran"],
    ["15", "3 \u00d7 5", "4", "true"],
    ["21", "3 \u00d7 7", "6", "true"],
    ["33", "3 \u00d7 11", "10", "true"],
    ["35", "5 \u00d7 7", "12", "true"],
    ["39", "3 \u00d7 13", "12", "true"],
    ["55", "5 \u00d7 11", "20", "true"],
]
add_table(s, shor, 0.6, 2.1, 6.0, [0.9, 1.5, 1.9, 1.7])
grover = [
    ["Qubits", "Iterations", "Theory", "Speed-up"],
    ["4", "3", "3.14", "5.3\u00d7"],
    ["5", "4", "4.44", "8.0\u00d7"],
    ["6", "6", "6.28", "10.7\u00d7"],
    ["7", "8", "8.89", "16.0\u00d7"],
    ["8", "12", "12.57", "21.3\u00d7"],
]
add_table(s, grover, 6.9, 2.1, 5.85, [1.0, 1.45, 1.5, 1.9])
note(s, "circuit_executed: true for every row \u2014 15\u21923\u00d75 through 55\u21925\u00d711.",
     0.6, 4.65, 6.0, size=15)
note(s, "Fitted 0.7328 vs \u03c0/4 = 0.7854 \u2014 6.7% error; peak success 1.000 at 8 qubits.",
     6.9, 4.65, 5.85, size=15)
callout(s, 0.6, 5.5, 12.13, 0.95,
        "HONEST LIMIT \u2014 ",
        "circuits run on small composites (15\u201355) to demonstrate the method, not against RSA-2048.",
        size=16)
add_footer(s, 6)

# ---------------------------------------------------------------- slide 7: six layers
s = new_slide()
add_title(s, "The six layers")
layers = [
    ("SDK", "Generated integration snippet per org.", "[SCREENSHOT: SDK snippet]"),
    ("KMS", "ML-KEM-768 keys, ML-DSA-65 signing, sealed at rest.", "[SCREENSHOT: KMS keys]"),
    ("Proxy", "Hybrid X25519MLKEM768 TLS domain registry.", "[SCREENSHOT: proxy registry]"),
    ("CA", "Real X.509 issuance + ML-DSA-65 attestation.", "[SCREENSHOT: cert + attestation]"),
    ("Zero Trust", "Signed policy decisions, ML-KEM session derivation.", "[SCREENSHOT: policy decision]"),
    ("Agility", "Classical \u2192 post-quantum migration sequencing.", "[SCREENSHOT: migration plan]"),
]
cw, ch, gap = 3.81, 2.15, 0.35
for i, (name, desc, shot) in enumerate(layers):
    col, row = i % 3, i // 3
    l = 0.6 + col * (cw + gap)
    t = 1.75 + row * (ch + gap)
    card = panel(s, l, t, cw, ch, fill=PANEL, border=LINE, radius=0.07)
    tfc = card.text_frame
    tfc.margin_left = tfc.margin_right = Inches(0.18)
    tfc.margin_top = Inches(0.16)
    para(tfc, name, 18, CYAN, bold=True, first=True, space_after=6)
    para(tfc, desc, 16, WHITE, space_after=8, line_spacing=1.0)
    para(tfc, shot, 13, FOOT, italic=True, space_after=0)
add_footer(s, 7)

# ---------------------------------------------------------------- slide 8: live demo
s = new_slide()
add_title(s, "Live demo results")
bullets(s, [
    "example.com \u2014 risk score 52 / 100.",
    "16 findings: 15 high, 1 medium.",
    "16 crypto assets enumerated.",
    "Second real scan: risk 65 / 100.",
    "Exports: CycloneDX CBOM + PDF report.",
    "Estate: 6 completed scans, average risk 26.2.",
], top=1.95, left=0.6, width=7.1, size=18, gap=13)
note(s, "Live API figures verified 2026-10-06.", 0.6, 5.75, 7.1, size=13,
     color=FOOT, italic=True)
ph1 = panel(s, 7.95, 1.95, 4.78, 2.25, fill=PANEL, border=LINE, radius=0.05)
ph1.line.dash_style = MSO_LINE_DASH_STYLE.DASH
ph1.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
para(ph1.text_frame, "[SCREENSHOT: results page \u2014 risk gauge + findings table]",
     14, FOOT, italic=True, align=PP_ALIGN.CENTER, first=True, space_after=0)
ph2 = panel(s, 7.95, 4.4, 4.78, 1.7, fill=PANEL, border=LINE, radius=0.05)
ph2.line.dash_style = MSO_LINE_DASH_STYLE.DASH
ph2.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
para(ph2.text_frame, "[SCREENSHOT: CBOM download + PDF report]",
     14, FOOT, italic=True, align=PP_ALIGN.CENTER, first=True, space_after=0)
add_footer(s, 8)

# ---------------------------------------------------------------- slide 9: originality
s = new_slide()
add_title(s, "Originality & impact")
bullets(s, [
    "Not a wrapper: scanners, quantum engine and scorer are ours.",
    "235 tests passing \u2014 213 suite + 22 Shor tests.",
    "61 API routes; six product layers.",
    "Real FIPS 203/204 crypto: ML-KEM-768, ML-DSA-65.",
    "Honest limits ship in the README, not buried.",
], top=1.95, gap=13)
callout(s, 0.9, 5.15, 11.5, 1.1,
        "Migration insight: ",
        "112-bit security needs \u2248 2^56 logical qubits \u2014 migration is a schedule problem, not an algorithm problem.",
        size=17)
add_footer(s, 9)

# ---------------------------------------------------------------- slide 10: roadmap + ask
s = new_slide()
add_title(s, "Roadmap & the ask")
tf = textbox(s, 0.6, 1.75, 6.4, 0.5)
para(tf, "ROADMAP", 18, CYAN, bold=True, first=True, space_after=0)
bullets(s, [
    "liboqs native backend for production speed.",
    "Live TLS termination proof in the proxy.",
    "HSM integration and master-key rotation.",
    "Cloud deploy and design-partner pilots.",
], top=2.35, left=0.6, width=6.4, size=17, gap=13)
ask = panel(s, 7.3, 1.75, 5.43, 4.5, fill=CALLOUT, border=VIOLET, border_pt=1.5, radius=0.06)
tfa = ask.text_frame
tfa.margin_left = tfa.margin_right = Inches(0.3)
tfa.margin_top = Inches(0.35)
para(tfa, "THE ASK", 18, CYAN, bold=True, first=True, space_after=14)
para(tfa, "[INSERT ASK \u2014 pilot, mentorship or votes]", 17, WHITE, space_after=22)
para(tfa, "Contact", 15, CYAN, bold=True, space_after=8)
para(tfa, "[team email]", 16, MUTED, space_after=6)
para(tfa, "[GitHub repo URL]", 16, MUTED, space_after=0)
add_footer(s, 10)

# ---------------------------------------------------------------- save both
prs.save(OUT1)
shutil.copyfile(OUT1, OUT2)
check = Presentation(OUT1)
print(f"slides: {len(check.slides)}")
print(OUT1)
print(OUT2)
