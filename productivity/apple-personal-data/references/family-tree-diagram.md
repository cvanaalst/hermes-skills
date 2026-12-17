# People/agenda diagrams as a standalone HTML page

Chris wants graphical answers (family tree, org chart, timeline) as a page he
can look at, not as ASCII art in chat. Recipe that produced an accepted result:

## Build

1. Read the source note (vault markdown or Contacts dump) into plain data inside a
   Python generator in the scratch dir.
2. Emit an SVG with a fixed `viewBox`, then wrap it in a small HTML page (dark
   card, legend, one section "what changed vs. the previous version", one section
   "open data gaps"). Write with `write_file`.
3. Open beside the chat: `desktop_preview(action="open", url=<abs path>)`, and
   close the previous iteration's tab so the pane does not collect stale pages.
4. A small reusable pill row (people with no recorded relation) beats guessing
   parentage.

## Layout rules that read well

- Generations left→right as columns, people top→bottom inside the column; couples
  are two cards side by side joined by a short accent line; the children line
  drops from the *midpoint of the couple*, not from one parent.
- Connector = horizontal from the parent's right edge to a vertical bus just left
  of the children column, then short horizontals into each child. Give each family
  its own bus x (`X2 - 26 - gi*18`); sharing one x merges verticals and the tree
  becomes ambiguous.
- Card = name line + small line for dates/role. Shrink the name font in steps
  (<=15 chars 12.5 px, <=19 11.5 px, longer 10.6 px) instead of truncating — a
  clipped "…" on a family name is what the user notices first.
- Deceased: dates in the sub-line and a muted stroke; accent only the user's own
  direct line. Column headers as short letter-spaced SVG text that cannot
  overflow the viewBox.
- Sort siblings by birth date and say so; the vault's `## Open data gaps` list is
  reproduced, not invented.

## Verification (before answering)

- Load the page in the browser harness, widen the viewport to see everything at
  once (`cdp('Emulation.setDeviceMetricsOverride', width=1500, height=1150)`),
  screenshot, then scroll and screenshot the lower half; re-capture after each
  layout fix.
- Count programmatically: `grep -o '<rect' file | wc -l` must equal the number of
  people in the source note.

## Pitfalls

- In `execute_code`, `hermes_tools.read_file` returns content **with line-number
  prefixes** (`"12|text"`). Feeding that back into `write_file`, or patching it
  into another file, injects literal `1|`, `2|` text into the artefact. Generate
  and assemble in one script that reads files with plain
  `pathlib.Path.read_text()`.
- Duplicate contacts produce duplicate cards; dedupe by full name before counting.
- Never infer a relation from surname or age: gaps stay gaps, listed as open, with
  an offer to fill them from the user.
- When an earlier diagram was built from a weaker source, keep it and name the
  corrections in the new version — that is what makes v2 trustworthy.
- Labels drawn as SVG `<text>` get clipped at the viewBox edge; keep them short or
  anchor them to the card edge.
