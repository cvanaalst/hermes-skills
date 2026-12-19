#!/usr/bin/env python3
"""Build the printable trip PDF from the vault note (or workspace files) and rotate versions.

Usage:
  build_trip_pdf.py <slug> [--keep 5] [--outdir DIR] [--source FILE] [--dry-run]

Writes /opt/data/workspace/<slug>/pdf/<slug>-<UTC timestamp>.pdf, points latest.pdf at it,
and keeps only the newest N pdfs (default 5), deleting the older ones.
"""
import argparse
import glob
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
FONT = "DejaVu"
FONT_B = "DejaVu-Bold"
FONT_I = "DejaVu"  # no DejaVuSans-Oblique in this image; italic renders upright
MONO = "DejaVuSansMono"


def register_fonts():
    pdfmetrics.registerFont(TTFont(FONT, str(FONT_DIR / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_B, str(FONT_DIR / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont(MONO, str(FONT_DIR / "DejaVuSansMono.ttf")))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=FONT_B, italic=FONT_I, boldItalic=FONT_B)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def inline(md):
    """Markdown inline -> reportlab paragraph markup (already escaped)."""
    s = esc(md)
    s = re.sub(r"`([^`]+)`", r'<font name="%s">\1</font>' % MONO, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", lambda m: m.group(1).split("/")[-1], s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return s


def build_styles():
    base = dict(fontName=FONT, leading=12.6, fontSize=9.6, textColor=colors.HexColor("#1c2430"))
    return {
        "title": ParagraphStyle("title", fontName=FONT_B, fontSize=19, leading=23,
                                spaceAfter=4, textColor=colors.HexColor("#0f1720")),
        "sub": ParagraphStyle("sub", fontName=FONT, fontSize=8.5, leading=11,
                              textColor=colors.HexColor("#5a6572"), spaceAfter=10),
        "h2": ParagraphStyle("h2", fontName=FONT_B, fontSize=12.5, leading=15,
                             spaceBefore=11, spaceAfter=5, textColor=colors.HexColor("#0f1720")),
        "h3": ParagraphStyle("h3", fontName=FONT_B, fontSize=10.3, leading=13,
                             spaceBefore=8, spaceAfter=3, textColor=colors.HexColor("#0f1720")),
        "body": ParagraphStyle("body", spaceAfter=5, **base),
        "bullet": ParagraphStyle("bullet", leftIndent=12, bulletIndent=2, spaceAfter=2, **base),
        "cell": ParagraphStyle("cell", fontName=FONT, fontSize=7.9, leading=9.7,
                               textColor=colors.HexColor("#1c2430")),
        "cellh": ParagraphStyle("cellh", fontName=FONT_B, fontSize=7.9, leading=9.7,
                                textColor=colors.HexColor("#0f1720")),
    }


def split_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if m:
        return text[m.end():], m.group(1)
    return text, ""


def column_widths(rows, avail):
    n = len(rows[0])
    weights = []
    for i in range(n):
        longest = max((len(r[i]) if i < len(r) else 0) for r in rows)
        weights.append(max(6, min(longest, 70)))
    total = sum(weights)
    ws = [avail * w / total for w in weights]
    # keep narrow columns readable
    minw = avail * 0.11
    for i in range(n):
        if ws[i] < minw:
            deficit = minw - ws[i]
            ws[i] = minw
            big = max(range(n), key=lambda j: ws[j])
            ws[big] -= deficit
    return ws


def make_table(rows, styles, avail):
    data = []
    for ri, row in enumerate(rows):
        cells = []
        for c in row:
            st = styles["cellh"] if ri == 0 else styles["cell"]
            cells.append(Paragraph(inline(c.strip()), st))
        data.append(cells)
    t = Table(data, colWidths=column_widths(rows, avail), repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EDF3")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F9FB")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C1CC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    return t


def parse_markdown(text):
    """Yield blocks: ('h1'|'h2'|'h3'|'p'|'bullet'|'num'|'table'|'rule', payload)."""
    body, _fm = split_frontmatter(text)
    lines = body.splitlines()
    i, buf = 0, []

    def flush_buf():
        nonlocal buf
        if buf:
            yield ("p", " ".join(x.strip() for x in buf))
            buf = []

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            yield from flush_buf()
            i += 1
            continue
        if stripped.startswith("# "):
            yield from flush_buf()
            yield ("h1", stripped[2:].strip())
        elif stripped.startswith("## "):
            yield from flush_buf()
            yield ("h2", stripped[3:].strip())
        elif stripped.startswith("### "):
            yield from flush_buf()
            yield ("h3", stripped[4:].strip())
        elif stripped.startswith("|") and stripped.endswith("|"):
            yield from flush_buf()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            yield ("table", rows)
            continue
        elif stripped.startswith("- "):
            yield from flush_buf()
            yield ("bullet", stripped[2:].strip())
        elif re.match(r"^\d+\.\s", stripped):
            yield from flush_buf()
            yield ("num", stripped)
        elif stripped in ("---", "***"):
            yield from flush_buf()
            yield ("rule", "")
        else:
            buf.append(line)
        i += 1
    yield from flush_buf()


def build_pdf(source: Path, out_path: Path, slug: str):
    register_fonts()
    text = source.read_text()
    blocks = list(parse_markdown(text))
    styles = build_styles()
    title = slug
    first_meta = []
    for kind, payload in blocks:
        if kind == "h1":
            title = payload.replace(" — ", " – ")
            break
    # render

    doc_title = title
    M = 15 * mm
    page_w, page_h = A4
    avail = page_w - 2 * M
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    slug_safe = esc(slug)

    def on_page(canv, doc):
        canv.saveState()
        canv.setFont(FONT, 7.5)
        canv.setFillColor(colors.HexColor("#5a6572"))
        canv.drawString(M, page_h - 9 * mm, "Atlas — trip plan · %s" % slug_safe)
        canv.drawRightString(page_w - M, page_h - 9 * mm, "generated %s" % generated)
        canv.setStrokeColor(colors.HexColor("#c4ccd6"))
        canv.setLineWidth(0.5)
        canv.line(M, page_h - 11 * mm, page_w - M, page_h - 11 * mm)
        canv.drawCentredString(page_w / 2, 8 * mm, "Page %d" % doc.page)
        canv.restoreState()

    doc = BaseDocTemplate(str(out_path), pagesize=A4, leftMargin=M, rightMargin=M,
                          topMargin=15 * mm, bottomMargin=14 * mm,
                          title=doc_title, author="Atlas (trip-planner)")
    frame = Frame(M, 14 * mm, avail, page_h - 15 * mm - 14 * mm, id="main")
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=on_page)])

    story = []
    h1_emitted = False
    for kind, payload in blocks:
        if kind == "h1":
            if not h1_emitted:
                story.append(Paragraph(inline(payload), styles["title"]))
                story.append(Paragraph("Working copy: /opt/data/workspace/%s/ · source: %s" %
                                       (esc(slug), esc("working folder" if source.name.startswith(".pdf-source") else source.name)), styles["sub"]))
                h1_emitted = True
            else:
                story.append(Paragraph(inline(payload), styles["h2"]))
        elif kind == "h2":
            story.append(Paragraph(inline(payload), styles["h2"]))
        elif kind == "h3":
            story.append(Paragraph(inline(payload), styles["h3"]))
        elif kind == "table":
            rows = payload
            if not rows:
                continue
            # pad ragged rows
            ncol = max(len(r) for r in rows)
            rows = [r + [""] * (ncol - len(r)) for r in rows]
            story.append(Spacer(1, 2))
            story.append(make_table(rows, styles, avail))
            story.append(Spacer(1, 7))
        elif kind == "bullet":
            story.append(Paragraph(inline(payload), styles["bullet"], bulletText="•"))
        elif kind == "num":
            m = re.match(r"^(\d+)\.\s+(.*)$", payload)
            story.append(Paragraph(inline(m.group(2)), styles["bullet"], bulletText=m.group(1) + "."))
        elif kind == "rule":
            story.append(Spacer(1, 5))
        else:
            story.append(Paragraph(inline(payload), styles["body"]))
    if not h1_emitted:
        story.insert(0, Paragraph(esc(slug), styles["title"]))
    doc.build(story)


def rotate(pdf_dir: Path, keep: int):
    files = sorted([p for p in pdf_dir.glob("*.pdf") if p.name != "latest.pdf"], key=lambda p: p.name)
    deleted = []
    while len(files) > keep:
        old = files.pop(0)
        old.unlink()
        deleted.append(old.name)
    return deleted, files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--keep", type=int, default=5)
    ap.add_argument("--outdir", default="")
    ap.add_argument("--source", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    slug = a.slug
    ws = Path("/opt/data/workspace") / slug
    default_src = Path("/opt/data/obsidian-vault/memory/trips") / f"{slug}.md"
    ws_files = [ws / name for name in ("brief.md", "flights.md", "itinerary.md", "shortlist.md",
                                        "budget.md", "open-questions.md", "prices.md") if (ws / name).exists()]
    # Prefer the working folder when it is newer than the vault note (the vault note is the
    # consolidated record and may lag until the next consolidation run).
    use_ws = bool(ws_files) and (not default_src.exists() or
                                 max(f.stat().st_mtime for f in ws_files) > default_src.stat().st_mtime)
    if a.source:
        source = Path(a.source)
        if not source.exists():
            print(f"source not found: {source}", file=sys.stderr); sys.exit(2)
    elif use_ws:
        tmp = ws / ".pdf-source.tmp.md"
        tmp.write_text("\n\n".join(f.read_text() for f in ws_files))
        source = tmp
    else:
        source = default_src
        if not source.exists():
            print(f"no source note at {default_src} and no workspace files under {ws}", file=sys.stderr)
            sys.exit(2)

    pdf_dir = Path(a.outdir) if a.outdir else ws / "pdf"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
    out_name = f"{slug}-{stamp}.pdf"
    out_path = pdf_dir / out_name
    if a.dry_run:
        print(f"would write {out_path} from {source}")
        return
    build_pdf(source, out_path, slug)
    if source.name.startswith(".pdf-source"):
        try:
            source.unlink()
        except OSError:
            pass
    latest = pdf_dir / "latest.pdf"
    if latest.is_symlink() or latest.exists():
        latest.unlink()
    latest.symlink_to(out_name)
    deleted, files = rotate(pdf_dir, a.keep)
    size = out_path.stat().st_size
    print(f"built {out_path} ({size} bytes) from {source}")
    print(f"versions kept: {len(files)} (keep={a.keep}); deleted: {', '.join(deleted) if deleted else 'none'}")
    print(f"latest: {latest}")


if __name__ == "__main__":
    main()
