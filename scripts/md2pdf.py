"""Regenerate pdfs_corrected/*.pdf from knowledge_base/*.md (the PDFs are what the RAG ingestion reads).

    pip install reportlab    # not in backend/requirements.txt
    python scripts/md2pdf.py

Uses Arial from the Windows fonts folder; change F below on another OS.
"""
import re, glob, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem

F = "C:/Windows/Fonts/"
pdfmetrics.registerFont(TTFont("Arial", F + "arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", F + "arialbd.ttf"))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial", boldItalic="Arial-Bold")

ACC = colors.HexColor("#1e3a8a")
body = ParagraphStyle("b", fontName="Arial", fontSize=9.5, leading=13.5, spaceAfter=4)
h1 = ParagraphStyle("h1", fontName="Arial-Bold", fontSize=18, leading=22, textColor=ACC, spaceAfter=6)
h2 = ParagraphStyle("h2", fontName="Arial-Bold", fontSize=11.5, leading=15, textColor=ACC, spaceBefore=10, spaceAfter=4)
h3 = ParagraphStyle("h3", fontName="Arial-Bold", fontSize=10, leading=14, spaceBefore=6, spaceAfter=3)
cell = ParagraphStyle("c", parent=body, fontSize=8.5, leading=11, spaceAfter=0)
cellh = ParagraphStyle("ch", parent=cell, fontName="Arial-Bold", textColor=colors.white)

def inline(t):
    t = escape(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return t

def build(md_path, pdf_path):
    lines = open(md_path, encoding="utf-8").read().split("\n")
    flow, i = [], 0
    while i < len(lines):
        l = lines[i].rstrip()
        if not l.strip():
            i += 1; continue
        if l.startswith("# "):
            flow.append(Paragraph(inline(l[2:]), h1))
        elif l.startswith("## "):
            flow.append(Paragraph(inline(l[3:]).upper(), h2))
        elif l.startswith("### "):
            flow.append(Paragraph(inline(l[4:]), h3))
        elif l.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.match(r"^\|[\s\-|]+\|$", lines[i]):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            data = [[Paragraph(inline(c), cellh if r == 0 else cell) for c in row] for r, row in enumerate(rows)]
            t = Table(data, repeatRows=1, colWidths=[(A4[0] - 40 * mm) / len(rows[0])] * len(rows[0]))
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), ACC),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#94a3b8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            flow += [t, Spacer(1, 6)]
            continue
        elif l.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(ListItem(Paragraph(inline(lines[i][2:]), body), leftIndent=12))
                i += 1
            flow.append(ListFlowable(items, bulletType="bullet", start="•", bulletFontName="Arial", leftIndent=12))
            continue
        else:
            flow.append(Paragraph(inline(l), body))
        i += 1
    title = open(md_path, encoding="utf-8").readline().lstrip("# ").strip()
    SimpleDocTemplate(pdf_path, pagesize=A4, leftMargin=20*mm, rightMargin=20*mm,
                      topMargin=18*mm, bottomMargin=18*mm, title=title, author="Ganesh Kambalapally").build(flow)

names = {
    "resume": "Agentic_AI_Engineer_Resume",
    "education": "Education_Details",
    "certifications": "Certifications_Details",
    "work_experience": "Work_Experience_Details",
    "projects": "Projects_Details",
    "recruiter_faq": "Recruiter_FAQ",
    "interview_availability": "Interview_Availability",
    "career_goals_and_achievements": "Career_Goals_and_Achievements",
}
out = str(ROOT / "pdfs_corrected")
os.makedirs(out, exist_ok=True)
for k, v in names.items():
    build(str(ROOT / "knowledge_base" / f"{k}.md"), f"{out}/Ganesh_Kambalapally_{v}.pdf")
    print("ok", v)
