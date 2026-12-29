# Turning an approved shortlist into a weekly watch (Hermes reports site)

When the user says "this format is good — put it on Hermes reports and run it every Wednesday, with the
price evolution". The one-off report is already delivered (vault note + `reports/<slug>-<date>.md`); this
is the recurring deliverable.

## What gets created

| Path | Role |
|---|---|
| `watches/<slug>.json` | Registry: brief, budget, threshold, `ranking_week`, `models[]` (rank, name, cls, interface, cooling, claim, value, verdict, pros, cons, `offers[]` with `kind` = amazon/shopify/axitech), `alternates[]`, `weeks[]` (history), `snapshot` (last run), `recommendation` |
| `scripts/<slug>_watch.py` | The whole weekly job: collect → snapshot → alerts → append ISO-week record → render page → update hub → git publish → verify. Stdout = the alert only (empty = silent) |
| `/opt/data/reports/<slug>/index.html` | The published page |
| `/opt/data/reports/index.json` + `index.html` | Hub: insert the entry at the top in both, same run |
| cron | `hermes -p research cron create "30 9 * * 3" "<prompt>" --name "<name>" --script <script>.py --no-agent --timezone Europe/Brussels --deliver telegram` |

Pick a minute that does not collide with the other job sharing `/opt/data/reports` (it rewrites the whole
hub from `index.json` at 09:00) — e.g. Wednesday 09:30.

## Script shape (order matters)

1. Collect every offer in retry **rounds**: 4 s gap in round 1, then (after 45–90 s) 8 s, then 12 s.
   A blocked/captcha page must not kill the run: carry the previous price forward with `stale: true`
   and list it under `errors`.
2. Per model: cheapest **in-stock** offer → `{price, shop, offer, avail, url}`; else the cheapest offer
   with its real stock flag; else `None`.
3. Alerts vs the previous snapshot: per-model move ≥ max(€ 5, 5 %), stock flip, budget crossing, change
   of the cheapest in-budget pick, an offer that moved but is not the model's best, an alternate that now
   qualifies, newly broken sources. Nothing = print nothing (the cron stays silent).
4. Week record: one per ISO week, appended; a second run in the same week replaces that week's record,
   older weeks are never touched. Store prices, shops, availability, per-offer prices, alternates.
5. Render from the stored snapshot + `weeks[]`: chips (best in budget, best TB5 from
   `recommendation.best_tb5_model_id`), ranking table, price-evolution matrix, sparkline per model, line
   chart only with ≥ 2 weeks, change list, per-model cards, alternates table, method/gaps, sources.
6. Publish: `git -C /opt/data/reports add <page> index.html index.json` → commit → `pull --rebase
   --autostash` → `push` → `fetch` and compare `rev-parse HEAD` with `rev-parse origin/main`. Any non-zero
   rc = non-zero exit, so the cron record shows it.
7. Verify the public URL: cache-buster fetch, assert **this render's** build marker (see pitfalls).
8. Write the watch JSON last, so a failed publish still keeps the week.

## Pitfalls that cost a run

- **The live check needs a unique marker.** GitHub Pages serves the previous build for 30–90 s after a
  push. A string that repeats between builds ("gecheckt 21:01") matches the stale page and reports
  "live" when it is not. Put `<!-- hermes-build YYYY-MM-DD HH:MM:SS -->` in the page head and assert that,
  retrying ~8 × 15 s.
- **`hermes cron run <id>` blocks for the whole job.** A foreground timeout kills the child mid-run and
  leaves a `running` → `unknown` execution row. Launch it with `background=true` (or wait for the
  schedule); a no_agent script may take minutes (script timeout 1 h).
- **Do not edit the registry JSON or the script while a run is in flight.** The process writes its
  in-memory copy back at the end (your edit is lost) and tracebacks point at old line numbers. Patch
  after it exits, then `--render-only`.
- **`--render-only`** is worth building in: re-render page + hub + publish from the stored snapshot with
  no fetching, for template fixes (do not hit the retailer again to fix an HTML cell).
- **Aggregates over partial reads are not changes.** If half the sources failed, "cheapest under budget"
  is computed over a different set — never emit that alert from an incomplete snapshot.
- **Check the rendered table in a browser, not only `innerText`.** A stock pill written outside its `<td>`
  (missing `<td>` wrapper) is hoisted out of the table while the text looks fine; screenshot the published
  page.
- **Hub writes race**: several jobs rewrite the whole hub from `index.json`; write both files in the same
  run and `pull --rebase` before pushing, or the other job's row is reverted.
- **Fields the renderer reads must exist from the first run**: `ranking_week` (printed on the page) and
  `recommendation.best_tb5_model_id` (without it the chip falls back to the first TB5 by rank — which can
  be the under-budget gamble the report did not recommend).
