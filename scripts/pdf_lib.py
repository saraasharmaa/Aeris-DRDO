"""ReportLab helpers: styles, TOC doc template, equations, code excerpts, tables."""
import ast
import io
import re
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate, Paragraph, Preformatted, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
NAVY = colors.HexColor("#16213a"); STEEL = colors.HexColor("#4b6aa6"); LIGHT = colors.HexColor("#eef3fb"); GREY = colors.HexColor("#6b7894")
W = A4[0] - 4.2 * cm  # text width

ss = getSampleStyleSheet()
S = {
    "body": ParagraphStyle("body", parent=ss["BodyText"], fontName="Helvetica", fontSize=9.6, leading=13.6, alignment=TA_JUSTIFY, spaceAfter=5),
    "bullet": ParagraphStyle("bullet", parent=ss["BodyText"], fontName="Helvetica", fontSize=9.6, leading=13.2, leftIndent=14, bulletIndent=3, spaceAfter=2),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=NAVY, spaceBefore=0, spaceAfter=12),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13.5, leading=17, textColor=STEEL, spaceBefore=12, spaceAfter=5),
    "h3": ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=10.8, leading=14, textColor=NAVY, spaceBefore=8, spaceAfter=3),
    "cap": ParagraphStyle("cap", fontName="Helvetica-Oblique", fontSize=8.2, leading=10.5, textColor=GREY, alignment=TA_CENTER, spaceAfter=9),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=7.1, leading=8.6, backColor=colors.HexColor("#f4f6fa"), borderColor=colors.HexColor("#d5dcea"), borderWidth=.5, borderPadding=4, spaceBefore=3, spaceAfter=8, leftIndent=3, rightIndent=3),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8, leading=10),
    "cellb": ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=colors.white),
    "note": ParagraphStyle("note", parent=ss["BodyText"], fontName="Helvetica", fontSize=9, leading=12.5, backColor=colors.HexColor("#fff6e5"), borderColor=colors.HexColor("#e2b765"), borderWidth=.6, borderPadding=6, spaceBefore=4, spaceAfter=10),
    "toc1": ParagraphStyle("toc1", fontName="Helvetica-Bold", fontSize=10.5, leading=15, leftIndent=0, spaceBefore=3),
    "toc2": ParagraphStyle("toc2", fontName="Helvetica", fontSize=9, leading=12, leftIndent=16),
}


def esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rich(t: str) -> str:
    """Minimal inline markup: **bold**, `code`, _italic_ (escaped otherwise)."""
    t = esc(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`(.+?)`", r'<font name="Courier" size="8.6">\1</font>', t)
    return t


class Doc(BaseDocTemplate):
    def __init__(self, path, **kw):
        super().__init__(str(path), pagesize=A4, leftMargin=2.1 * cm, rightMargin=2.1 * cm, topMargin=2.2 * cm, bottomMargin=2.0 * cm, title="AERIS — Complete Technical Documentation", author="AERIS project", **kw)
        self.addPageTemplates([PageTemplate("title", frames=[Frame(self.leftMargin, self.bottomMargin, W, A4[1] - 4.2 * cm, id="t")], onPage=lambda c, d: None),
                               PageTemplate("main", frames=[Frame(self.leftMargin, self.bottomMargin, W, A4[1] - 4.2 * cm, id="m")], onPage=self._decor)])
        self._k = 0

    def _decor(self, c, d):
        c.saveState(); c.setFont("Helvetica", 8); c.setFillColor(GREY)
        c.drawString(self.leftMargin, A4[1] - 1.4 * cm, "AERIS — Complete Technical Documentation")
        c.drawRightString(A4[0] - self.rightMargin, A4[1] - 1.4 * cm, "Bayesian multimodal perception research workstation")
        c.setStrokeColor(colors.HexColor("#c9d3e6")); c.line(self.leftMargin, A4[1] - 1.55 * cm, A4[0] - self.rightMargin, A4[1] - 1.55 * cm)
        c.drawCentredString(A4[0] / 2, 1.1 * cm, f"Page {d.page}"); c.restoreState()

    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            lvl = 0 if f.style.name == "h1" else 1
            key = "h%08x" % __import__("zlib").crc32(f.getPlainText().encode())
            self.canv.bookmarkPage(key); self.canv.addOutlineEntry(f.getPlainText(), key, lvl, 0)
            self.notify("TOCEntry", (lvl, f.getPlainText(), self.page, key))


def toc():
    t = TableOfContents(); t.levelStyles = [S["toc1"], S["toc2"]]; t.dotsMinLevel = 0
    return t


def P(t, st="body"): return Paragraph(rich(t), S[st])
def H1(t): return [PageBreak(), Paragraph(esc(t), S["h1"])]
def H2(t): return Paragraph(esc(t), S["h2"])
def H3(t): return Paragraph(esc(t), S["h3"])
def NOTE(t): return Paragraph(rich(t), S["note"])
def BUL(items): return [Paragraph(rich(i), S["bullet"], bulletText="•") for i in items]


def CODE(text: str, max_lines=60):
    lines = []
    for l in text.expandtabs(4).splitlines()[:max_lines]:
        if len(l) <= 108:
            lines.append(l)
        else:
            ind = len(l) - len(l.lstrip())
            w = textwrap.wrap(l.strip(), 108 - ind - 4) or [""]
            lines.append(" " * ind + w[0]); lines += [" " * (ind + 4) + x for x in w[1:]]
    if len(text.splitlines()) > max_lines:
        lines.append("    # … (excerpt truncated)")
    return Preformatted("\n".join(lines), S["code"])


def src(rel: str, name: str, max_lines=45) -> str:
    """Actual source of a top-level function/class (or method 'Class.method') from the repo."""
    code = (ROOT / rel).read_text()
    tree = ast.parse(code)
    parts = name.split(".")
    nodes = tree.body
    node = None
    for p in parts:
        node = next(n for n in nodes if getattr(n, "name", None) == p)
        nodes = getattr(node, "body", [])
    return "\n".join(code.splitlines()[node.lineno - 1:node.end_lineno])


def lines(rel: str, start_pat: str, n: int) -> str:
    L = (ROOT / rel).read_text().splitlines()
    i = next(k for k, l in enumerate(L) if start_pat in l)
    return "\n".join(L[i:i + n])


def EQ(latex: str, size=15):
    fig = plt.figure(figsize=(0.01, 0.01)); fig.text(0, 0, f"${latex}$", fontsize=size)
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=220, bbox_inches="tight", pad_inches=.05, transparent=True); plt.close(fig); buf.seek(0)
    from PIL import Image as PI
    w, h = PI.open(io.BytesIO(buf.getvalue())).size; buf.seek(0)
    sc = min(1.0, (W * .95) / (w * 72 / 220))
    im = Image(buf, width=w * 72 / 220 * sc, height=h * 72 / 220 * sc); im.hAlign = "CENTER"
    return KeepTogether([Spacer(1, 3), im, Spacer(1, 5)])


def FIG(path, caption, width=None, maxh=None):
    p = Path(path)
    if not p.exists():
        return [NOTE(f"[Figure missing: {p.name}]")]
    from PIL import Image as PI
    w, h = PI.open(p).size
    width = min(width or W, W); height = width * h / w
    if maxh and height > maxh:
        height = maxh; width = height * w / h
    im = Image(str(p), width=width, height=height); im.hAlign = "CENTER"
    return [KeepTogether([im, Paragraph(esc(caption), S["cap"])])]


def TABLE(rows, widths=None, header=True, font=8):
    data = [[Paragraph(rich(str(c)), S["cellb"] if (header and i == 0) else S["cell"]) for c in r] for i, r in enumerate(rows)]
    if widths:
        tot = sum(widths); widths = [w / tot * W for w in widths]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#c9d3e6")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), NAVY)] + [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(st))
    return [t, Spacer(1, 8)]
