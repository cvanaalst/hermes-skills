# Operations reference — be-tv-price-watch

Schema, output contract, scheduling and layout rules, moved out of SKILL.md on 2026-11-28.

Read this before changing `history.json`, the renderer or the cron wiring.

## Output contract (user-decided 2026-11-20)

| Aspect | Value |
|---|---|
| Format | **HTML page on the reports site** (superseded the markdown note on 2026-11-22 at the user's request) |
| Location | `/opt/data/reports/tv/index.html`, served at `https://cvanaalst.github.io/hermes-reports/tv/index.html` |
| Retention | **One page, overwritten every run** — the site always shows the current week only |
| Durability | `assets/history.json` keeps every week's price; the reports repo's git history keeps every rendered page |
| Dashboard | `update_index` replaces the row `TV price watch (<ISO week>)`, so the site index never lists two TV entries |
| Commit | whole site repo, message `tv: <ISO week> <timestamp>`, then push and verify the page shows the current week |
| Legacy | `publish_vault.py` is **retired** — the vault channel belongs to `product-buying-research`; do not write to `/opt/data/obsidian-vault` from this skill |

The rendered page is a per-week snapshot: it carries the last 6 week-columns, so the recent series
is always on the page even before older weeks age out of it.

**Retired vault channel (documentation only).** `publish_vault.py` used to write
`inbox/hermes/<UTC>-be-tv-price-watch.md`, which `consolidate-vault` merged into
`memory/<folder>/<project>.md`. It is not run any more: the vault channel belongs to
`product-buying-research` (`vault_note.py`), which writes the research report. The slug rule below is
kept only so the old notes stay findable — never drop the ISO-week suffix, never re-slug an existing
week; the ISO week is part of the file's identity.


## `history.json` schema (do not improvise around it)

```json
{"meta": {"title": "...", "note": "...",
          "recommendation": {"overall": {"model_id": "lg-g6-65", "why": "Dolby Vision, 4x HDMI 2.1"},
                             "value":   {"model_id": "lg-c6-65", "why": "..."},
                             "budget":  {"model_id": "tcl-c8l-65", "why": "..."}}},
 "models": [{"id": "lg-g6-65", "rank": 2, "name": "LG G6 65\"", "panel": "WOLED",
             "shop": "Coolblue", "url": "https://...", "why": "one auditable line",
             "status": "active|new|dropped", "added_week": "2026-W47",
             "dropped_week": "2026-W45", "drop_reason": "no stock for 2 consecutive runs",
             "history": {"2026-W45": 2199, "2026-W46": 2199}}]}
```

- `recommendation` holds a **model id plus the reason**, never a price. The renderer looks the
  price up in `history[current]`, so a recommendation can't go stale after a price move.
  A plain string is accepted for compatibility, but it will drift — use the object form.
- `rank` is an ordering hint only; the renderer renumbers active rows 1..N every run. Do not
  hand-maintain numbers when an entrant lands mid-list, or two rows will share a rank.
- `history` values are numbers or `null`. `null` means "not on sale / not tracked that week"
  and renders as `–`; it is not zero and must never be read as a price drop.
- Each model also carries `availability: {"2026-W47": "InStock"|"OutOfStock"}` (additive; the
  renderer ignores it). Without it the "OutOfStock two runs in a row" rule cannot be checked on
  the next run — a price alone does not tell you stock.
- `status: new` only prints `NEW` in the week equal to `added_week`; after that the row is normal.
- `meta.recommendation_week` is the ISO week the ranking was last **re-derived** from evidence.
  The renderers compare it with `current_run.week` **ordinally** — ISO week keys sort
  lexicographically, so `2026-W47 < 2026-W48`. A ranking derived *ahead* of the page's week is
  fresh (the research pass legitimately lands before the week's publish); an older one prints a
  `WARNING` to stderr and a `ranking NOT re-derived this week` line on the page. Compare ordinally,
  not equal-only, or every Saturday-derived ranking flags itself on Sunday. That line is the guard against the report
  quietly re-serving an old ranking — never hand-set it to the current week without doing step 2.
- `meta.recommendation_history` holds one entry per week the ranking was derived
  (`{"2026-W48": {"overall": {...}, "value": {...}, "budget": {...}, "derived_utc": "...",
  "basis": "one line: what evidence was checked"}}`). It is the audit trail of ranking changes;
  append, never rewrite an earlier week.
- `meta.scan` records the last scan file and week so the summary can name what was enumerated.


## Table rules (grows one column per week)

- Columns are ISO weeks, oldest → newest, **the current week's column is appended every run**
  and highlighted. The rendered page and the terminal table both show the last 6 weeks; the
  optional local HTML keeps all of them.
- Every row keeps: rank, model, panel type, price per week, 1-week delta, trend sparkline,
  status. Price format is Belgian: `€ 1.099` (dot thousands, no decimals).
- Status vocabulary: `●` normal, `NEW` (entered this run), `OUT` (dropped, greyed + reason),
  `▼`/`▲` move over €50. No emoji beyond these — they survive every gateway.
- The recommendation line is regenerated each week but only changes when the ranking logic
  changes: best overall, best value, budget. Never silently re-rank on a €20 wobble.


## Building or changing the report (review-first)

When the layout changes — new column, new badge, new chart — **render a dummy first**:
copy the production history to the scratch dir, invent 5–6 weeks that exercise every state
(a price cut, an entrant, two drop-outs, a flat line), and show the user that table for
review before touching `assets/history.json`. Production data is the audit trail; never use
it as the renderer's test fixture, and never schedule a job on a layout the user has not seen.

Dummy data must be labelled as invented in `meta.note` so it can't be mistaken for observed
prices later.


## Scheduling (verified commands)

> **Status 2026-12-07: both jobs were deleted at the user's request.** The commands below are the
> verified way to recreate them; the deleted definitions (prompts included) are archived in
> `/opt/data/profiles/research/cron/backups/tv-jobs-2026-12-07T2206.json`. Do not re-create either
> job without being asked — an unscheduled `be-tv-price-watch` is the current intended state.

```bash
hermes cron create "0 12 * * 6" "<Saturday research prompt>" \
  --name "TV shortlist research - BE 65 inch" \
  --skill be-tv-price-watch --skill product-buying-research \
  --timezone Europe/Brussels --deliver local --catch-up on

hermes cron create "0 12 * * 0" "<Sunday price+publish prompt>" \
  --name "TV price watch - BE 65 inch" \
  --skill be-tv-price-watch --skill product-buying-research \
  --timezone Europe/Brussels --deliver local --catch-up on
hermes cron status     # confirms the gateway ticker is alive and shows the next run
hermes cron list       # confirms the job landed in the ACTIVE profile
```

- `create` has no `--add-skill`; pass `--skill` once **per** skill. `edit` is where `--add-skill`
  exists. Both jobs must load both skills: the watch alone cannot do step 2.
- Edit an existing job's prompt with `hermes cron edit <job_id> --prompt "$(cat prompt.txt)"` — pass a
  file, not an inline quoted string, so the numbered steps survive quoting.

- Run these from the active profile's environment; `HERMES_HOME` already points at it, so no
  `--profile` flag is needed and the job must not be created in another profile.
- The cron prompt must be self-contained: it runs in a fresh session that does not see this
  conversation. Name both skills, the three script commands (`scan_market.py`, `collect.py`,
  `publish_site.py`), the history file, and the site path — and state the phase order explicitly.
- `--deliver local` keeps output in the job history; the HTML file is the durable artifact.
  Only switch delivery when the user names a channel.
- A weekly report job is not an alert job: no "still watching" messages, and silence is not a
  valid outcome — every run renders a table, even when nothing moved.
- A job created after its scheduled time today starts **next** week; use `hermes cron run <job_id>`
  when this week's research still has to land before Sunday's publish.


## User-confirmed preferences

- Drop-outs **stay in the main table** (greyed, struck through, with a dated reason) — no separate
  archive table.
- Terminal window / rendered page: **last 6 weeks** (the site keeps 8).
- Cron delivery: **local** (job history); the report itself is the published page.
  Do not push to messaging without asking.
- Output format: **HTML page on the reports site**, and nothing in the vault — `publish_site.py`
  (decided 2026-11-22; vault routing moved to `product-buying-research` on 2026-11-28).


## Where the report lands

The report is a page on the reports site — no delivery step, no file copying:

1. `publish_site.py` writes `/opt/data/reports/tv/index.html` (current week), `tv/<ISO week>.html`
   archives (last 8), updates the site index row `TV price watch (<ISO week>)`, commits the site
   repo as `tv: <ISO week> <timestamp>` and pushes.
2. It is served at `https://cvanaalst.github.io/hermes-reports/tv/index.html`.
3. The page is overwritten every run by design; `assets/history.json` keeps the full series and the
   site repo's git history keeps every rendered week.

Verify after a push: fetch the URL, confirm 200 and that it names the current ISO week.

Legacy: `publish_vault.py` is retired and must not be run. The vault note you may remember for this watch is gone by design — vault delivery now belongs to the research half (`product-buying-research`, `vault_note.py`), which writes the research report, not the price table. Nothing is written to `Research TV/` any more; that folder holds the retired HTML output
(`TV price watch.md`, `report-*.html`, `chart-latest.svg`) — deleting it is the user's call, and the
skill must not touch it.

If the user asks to *see* the chart mid-conversation, `render.py` to
`/opt/data/profiles/research/reports/tv-price-watch/` and hand over the path. Never commit that
file. `references/delivery-to-mac.md` is kept only for the retired workflow.

