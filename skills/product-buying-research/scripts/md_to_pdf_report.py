#!/usr/bin/env python3
"""Render a finished markdown research report to A4 PDF with reportlab.

Usage:
    python scripts/md_to_pdf_report.py report.md report.pdf \
        [--title "Title"] [--footer "left footer text"]

Subset of markdown the research reports use: # / ## / ### headings, "- " bullets,
"| a | b |" tables (first row = header, separator row skipped), **bold**, *italic*,
`code`, and a "## Sources" section whose "- " / "[n] ..." lines are set small.
Tables get content-proportional column widths so 6-8 column comparison tables fit
the text width; every cell is a Paragraph and wraps.
"""
from __future__ import annotations

import argparse
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TEXT_WIDTH = A4[0] - 4 * cm


def inline(s: str) -> str:
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<i>\1</i>", s)
    s = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", s)
    return s


def visible_len(s: str) -> int:
    return len(re.sub(r"[*`]", "", s))


def widths_for(rows: list[list[str]]) -> list[float]:
    ncol = max(len(r) for r in rows)
    weights = []
    for ci in range(ncol):
        m = max((visible_len(r[ci]) for r in rows if ci < len(r)), default=8)
        weights.append(min(max(m, 6), 60))
    tot = sum(weights) or 1
    return [TEXT_WIDTH * w / tot for w in weights]


def is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c or "-") for c in cells)


def main() -> int:
    ap = argparse.ArgumentParser(description="Markdown report -> A4 PDF (reportlab).")
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--title", default="")
    ap.add_argument("--footer", default="")
    args = ap.parse_args()

    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=13, spaceAfter=5)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=10, bulletIndent=0, spaceAfter=3)
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=17, leading=21, spaceAfter=8)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=13, leading=16, spaceBefore=12, spaceAfter=5)
    h3 = ParagraphStyle("h3", parent=styles["Heading3"], fontSize=10.5, leading=13, spaceBefore=8, spaceAfter=3)
    small = ParagraphStyle("small", parent=body, fontSize=7.8, leading=9.6, spaceAfter=0)
    src_style = ParagraphStyle("src", parent=body, fontSize=7.4, leading=9.4, spaceAfter=1.5)

    lines = open(args.src, encoding="utf-8").read().splitlines()
    story = []
    in_sources = False
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("|"):
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not is_separator(cells):
                    rows.append(cells)
                i += 1
            if not rows:
                continue
            ncol = max(len(r) for r in rows)
            data = [[Paragraph(inline(c), small) for c in (r + [""] * ncol)[:ncol]] for r in rows]
            t = Table(data, colWidths=widths_for(rows), repeatRows=1)
            t.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            story.append(t)
            story.append(Spacer(1, 8))
            continue
        if ln.startswith("# "):
            story.append(Paragraph(inline(ln[2:]), h1)); i += 1; continue
        if ln.startswith("## "):
            in_sources = ln.strip() == "## Sources"
            story.append(Paragraph(inline(ln[3:]), h2)); i += 1; continue
        if ln.startswith("### "):
            story.append(Paragraph(inline(ln[4:]), h3)); i += 1; continue
        if ln.startswith("- "):
            if in_sources:
                story.append(Paragraph(inline(ln[2:]), src_style))
            else:
                story.append(Paragraph(inline(ln[2:]), bullet, bulletText="\u2022"))
            i += 1; continue
        if in_sources and re.match(r"^\[\d+\] ", ln):
            story.append(Paragraph(inline(ln), src_style)); i += 1; continue
        if not ln.strip():
            i += 1; continue
        story.append(Paragraph(inline(ln.strip()), body))
        i += 1

    def page_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        if args.footer:
            canvas.drawString(2 * cm, 1.1 * cm, args.footer)
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"p. {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        args.out, pagesize=A4, title=args.title, author="Hermes Research",
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
    )
    doc.build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    print(f"ok {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
