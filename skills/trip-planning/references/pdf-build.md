# Building the trip PDF with reportlab

Use when the session has `terminal` (the trip-planner default since 8 Dec 2026). The artefact is a
real PDF with photos embedded — no Ctrl+P, no HTML.

## Skeleton

`build_pdf.py` in the trip folder, run with the plain `python3` that has reportlab (5.1 in the
image). Content as Python dicts, layout as Platypus flowables:

- `BaseDocTemplate(pagesize=A4, leftMargin=40, rightMargin=40, topMargin=42, bottomMargin=46)`,
  one `Frame`, one `PageTemplate` whose `onPage` draws the rule, the standing line and the page
  number. Usable height is 753 pt — every page budget below assumes that.
- Custom `Flowable` subclasses for anything the answer needs to *show*: the five-colour band, the
  pace (“rhythm”) bars as a row of `rect()` calls, the corridor map, the comparison bar chart.
- Paragraph styles carry the design: Helvetica-Bold for headings, Times-Roman for body
  (9.8/13.6), Times-Roman 8.5/11.6 for the small print. `ParagraphStyle` objects are cheap; make a
  new one for each distinct size instead of fighting inherited leading.

## Page budget (the thing that decides the page count)

One proposal page = header + tagline + a 4-line lede + pace bar + day table + two 76 pt photos +
commentary column beside a 206 pt cost table. That fits in 753 pt **only** with:

- day table 7.6 pt on 9.8 pt leading, 1.9 pt vertical padding, columns `[32, 330, 64, 89]`;
- `DRIVE` cells single-line — `km.replace("<br/>", " · ")`, never a hard break, because a second
  line in a 15-row table costs the page;
- photos at 76 pt tall, not 96.

Before that, the same content spilled to 14 pages with a half-empty second sheet per proposal.

## Photos

1. Get filenames from `https://en.wikipedia.org/w/api.php?action=query&format=json&prop=pageimages&piprop=original&titles=A|B|C`.
2. Thumb URL = `https://upload.wikimedia.org/wikipedia/commons/thumb/<a>/<ab>/<File>/960px-<File>`.
   Allowed widths are only **20/40/60/120/250/330/500/960/1280/1920/3840**; anything else is a 400
   with "Use thumbnail sizes listed". `900px` and `1024px` both fail.
3. Download with a browser UA **and a Referer**, or Wikimedia 429s after two files:
   `curl -sS -A "Mozilla/5.0 ... Chrome/124.0 Safari/537.36" -H "Referer: https://en.wikipedia.org/" -L`.
4. Crop to the target aspect with PIL before placing — `Image(path, w, h)` stretches. Crop
   centrally, biased to ~0.42 of the height for landscapes so skies survive; cache crops in `img/`.

## Verify by rendering, never by hoping

`pypdfium2` is not in the plain interpreter. Build the documents env once and reuse its path:

```bash
PY=$(hermes pm environment documents --extra documents --extra documents-pdf)
"$PY" -c "import pypdfium2 as p; d=p.PdfDocument('x.pdf'); d[i].render(scale=1.4).to_pil().save('render/p%02d.png'%(i+1))"
```

Then `vision_analyze` each page and look for the four failure modes seen so far:

- a 26–30 pt numeral in a table cell overlapping the heading beside it — give the numeral its own
  `ParagraphStyle` with an explicit `leading`;
- hand-drawn diagram labels colliding with boxes — shorten the label, not the box;
- text clipped by a `roundRect` whose bottom edge sits on the text baseline — the rect's `y` is its
  **bottom**, so leave 8–10 pt of slack below the last line;
- a page ending at 55% height — add substance (a booking-order table, an assumptions table, a bar
  chart), not padding.

## Numbers

Sum the cost column in Python, not in prose, and print the five totals into the text so the glance
table, the comparison table and the per-proposal pages can be diffed against them. A total that
disagrees with its own lines is the first thing a reader checks.

**Two versions, one source of truth.** "Also in Dutch" arrives sooner or later: the English plan
lives at `Australia_2027_five_proposals.pdf`, the Dutch copy at `build_pdf_nl.py` →
`Australie_2027_vijf_voorstellen.pdf`. Duplicating the builder is the fast route, but every later
change then exists twice — say so when handing both over, and prefer refactoring the content into a
dict with a `--lang` switch if a third rewrite is likely.

## Dutch specifics

- Longer strings break the tight layout. Real cases: the `VLUCHTEN`/`BEDDEN`/`NACHTEN` headers wrap
  into two lines (drop the header to 6.4 pt and give those columns 41/37/48 pt); the last row of the
  assumptions table spills to a 12th page (shave the bar chart from 132 to 106 pt and shorten one
  cell); the Brisbane sub-label runs into the legend box on the corridor map.
- Dutch number formatting: dot thousands, comma decimals — `€19.890`, `€2.200`, `A$1,65`. The bar
  chart needs `("€{:,.0f}".format(v)).replace(",", ".")`.
- WinAnsi fonts have no `→` and no `≈`: use `Brussel – Brisbane` and `ca.` instead, or the glyphs
  print as black boxes.
