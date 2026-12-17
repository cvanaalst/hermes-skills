# Print-ready HTML: the document Chris keeps

The trip-planner profile ships without code execution, so a plan is delivered as one self-contained
HTML file laid out for A4 and saved as PDF from the print dialog. This is how to build one that
looks designed rather than exported.

## Page skeleton

```css
@page { size: A4; margin: 13mm 14mm 16mm 14mm; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { page-break-after: always; }
.page:last-child { page-break-after: auto; }
tr, figure, .card { page-break-inside: avoid; }
```

One `<section class="page">` per sheet. Content that overflows does not shrink — it spills onto a
near-empty second sheet, so keep each section to roughly what a screenful holds at 10 pt and check
the longest table (a 15-row day plan plus a photo strip plus a cost table fills a page exactly).

- Body 10.2 pt on 1.5 leading, serif for prose, sans for tables and kickers. Below ~8 pt loses
  legibility when printed at A4.
- **Tell the reader to tick "Background graphics"** in the print dialog (Chrome/Edge default is off).
  Without it every coloured panel, bar and tinted table prints white and the page breaks look broken.
- Give every `<figure>` a background tint so a blocked image becomes a captioned tile, not a hole.

## Photos from Wikimedia

Hotlink, never download — there is no file-writing path for binary content here.

1. **Resolve titles to files in one call.** Batch up to ~20 titles into a single API request:
   `https://en.wikipedia.org/w/api.php?action=query&format=json&prop=pageimages&piprop=original&titles=A%7CB%7CC`
   Each page returns `original.source`, which is the canonical upload URL. Titles with no lead image
   simply come back without the field — that is a miss, not an error; pick a different article
   (a national park rather than a landmark usually has one).
2. **Build the thumbnail URL from it**, do not link the original (5-6 MB each):
   `upload.wikimedia.org/wikipedia/commons/thumb/<a>/<ab>/<Filename>/960px-<Filename>`
   where `<a>/<ab>` is the first one and two hex characters of the path in `original.source` and
   `<Filename>` is its last segment. Keep `%28 %29 %26` encoded in both positions.
3. **Allowed widths are a closed set**: 20, 40, 60, 120, 250, 330, 500, 960, 1280, 1920, 3840.
   Anything else answers `400 Use thumbnail sizes listed` — 900 and 1024 both fail, 960 works.
4. `commons.wikimedia.org/wiki/Special:FilePath/...?width=N` is not a substitute: it redirects and
   the redirector rejects non-browser clients. Hotlinked `upload.wikimedia.org` thumbs are what a
   browser prints happily.
5. You cannot confirm the images visually before delivery — server-side fetchers get 429 from
   Wikimedia's bot policy while the browser does not. Ship the tinted-figure fallback, and tell him
   in one line that a blank tile can be swapped on request.

## Schematic route maps, not maps

A drawn coastline that is subtly wrong is worse than no coastline. Use a vertical spine of stops:

- One straight `<line>` at a fixed x, one `<circle>` per stop at that same x, labels at a fixed
  x to the right. **Do not let the circles follow a curved path** — labels are positioned
  absolutely, so a spine that drifts 50 px right puts the lower dots on top of their own text.
- Spacing between stops proportional to real distance makes the diagram informative without
  pretending to be geography; say so in the caption ("schematic, spacing follows driving distance").
- Branches (an extension at either end) get a dashed short path in the proposal's own colour plus a
  labelled box, so the eye reads "not on the main line" instantly.
- A tinted vertical band on the left edge as sea, with one small caption, does most of the work of
  making it look like a map.

## Pace bars

A flex row of `<span>`s, one per stop, width % = nights / total nights, shade by intensity (long
stays darker). Set the percentages so they sum to 100 and match the night counts in the table below
them — the bar is the single most-read element on the page and a mismatch is visible at a glance.

## Cost tables

- One row per line, `tfoot` for the total, `th.num` / `td.num` right-aligned.
- Keep the same line order across every proposal so the columns compare horizontally.
- A figure that appears in three places (glance table, cost table, closing prose) is three chances
  to disagree: change all three in the same edit.
