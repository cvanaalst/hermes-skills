---
name: be-tv-price-watch
description: "Track BE 65-inch TV prices weekly; research-led ranking."
version: 1.5.0
author: Research (Hermes)
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [research, belgium, tv, price-tracking, weekly, report]
    created_by: agent
---

# Belgian 65" TV price watch

Weekly price + recommendation report for the 65-inch TV shortlist sold in Belgium.
Builds a growing week-by-week price history, flags models that drop out, and renders a
terminal table plus an HTML report with charts.

## When to use

- **On demand only.** The two weekly cron jobs (Saturday research `0aeaa02e1c4b`, Sunday publish
  `3c7819a59530`) were **deleted at the user's request on 2026-12-07**; nothing runs on a schedule.
  Their full definitions are archived in `/opt/data/profiles/research/cron/backups/tv-jobs-2026-12-07T2206.json`
  and the recreate commands are in `references/operations.md` — ask before re-creating either one.
- On demand: "run the TV price watch", "what changed in TV prices this week".
- The user asks to add, drop or re-rank a model in the shortlist.


## Files

| Path | Purpose |
|---|---|
| `assets/history.json` | Single source of truth: model registry + per-week prices. |
| `scripts/collect.py` | Fetch current price/availability for every tracked URL. |
| `scripts/render.py` | Terminal table + `report.html` from `history.json`. |
| `scripts/scan_market.py` | **Weekly market re-enumeration.** Walks the Coolblue brand×year listings, filters 65" sets above the price bar, diffs against the previous scan → `new_since_last_scan` / `pending_untracked`. Read-only on `history.json`; state in `assets/scans/<UTC timestamp>.json`. |
| `scripts/publish_site.py` | **Current publisher.** Renders `tv/index.html` on the reports site (`/opt/data/reports`), updates the site index, commits and pushes the reports repo (`--push`). The page is overwritten on every run; `assets/history.json` and the repo history keep the series. |
| `scripts/publish_vault.py` | **Retired.** Legacy markdown publisher into `<vault>/inbox/hermes/`. Do not run it — vault delivery belongs to `product-buying-research` (see "Delivery routing"). |
| `references/sources.md` | Verified URLs, product IDs, scraping method, pitfalls. |
| `references/delivery-to-mac.md` | Legacy: only relevant if the user asks for the optional local HTML dashboard. |

Working copy lives in `assets/history.json` inside the skill dir. The **published artifact is the
HTML page on the reports site**; a local HTML preview goes to
`/opt/data/profiles/research/reports/tv-price-watch/report-<ISOweek>.html` and is never committed.


## Delivery routing: reports site only (user-decided 2026-11-28)

| Deliverable | Goes to | Never |
|---|---|---|
| `be-tv-price-watch` (this skill) | the reports site, `/opt/data/reports/tv/index.html` | the Obsidian vault |
| `product-buying-research` | the Obsidian vault, `inbox/hermes/` | the reports site |

- This skill publishes **only** through `publish_site.py`. `publish_vault.py` is retired: do not run
  it, and do not hand-write a note into `/opt/data/obsidian-vault`. The weekly research report is
  delivered to the vault by the Saturday research job via `product-buying-research`'s
  `vault_note.py` — if the vault note is missing, the research job did not run; report that, do not
  write the note yourself.
- One artifact per channel: the site carries prices, stock and the ranking; the vault carries the
  research report. Never duplicate the report onto the page or the table into the vault.


## Weekly workflow (two jobs)

The order matters: **research first, price second.** A run that starts at `collect.py` can only
re-price what the first research pass found, which is exactly the staleness this order prevents.
Since 2026-11-28 the two halves are separate cron jobs so neither can eat the other's runtime:

| Job | When | Steps | Owns |
|---|---|---|---|
| `TV shortlist research - BE 65 inch` | Sat 12:00 Brussels | 1–2 | `meta.recommendation*`, new admissions, `why` evidence |
| `TV price watch - BE 65 inch` | Sun 12:00 Brussels | 3–8 | prices, `availability`, drop-outs, the published page |

They run a day apart inside the **same ISO week** (ISO weeks end on Sunday), so both write the
same week key and the freshness guard lines up. The split is a runtime budget, not a licence for
the Sunday job to skip the research: if Saturday did not land, Sunday publishes the prices **and
reports the warning** — it never sets `recommendation_week` itself.

### Saturday — research

1. **Re-enumerate the market.** `python scripts/scan_market.py` — prints JSON: how many products
   were seen, how many are 65" above the bar, which tracked ids are still in the listing, and
   `new_since_last_scan` / `pending_untracked` / `disappeared_since_last_scan`. Quote the counts;
   a scan that returns `error` is reported, never treated as "no new models".
2. **Re-derive the shortlist and the ranking** with the `product-buying-research` skill — full
   research, not a re-read of old notes:
   - the three models the recommendation rests on: re-verify the measured review evidence
     (nits at the size being bought, dimming zones, input lag, HDMI bandwidth) and the platform
     facts (OS, Dolby Vision, size availability);
   - every `new_since_last_scan` candidate and every `pending_untracked` carry-over: apply
     `product-buying-research` steps 5–7 (stock, measured review, alias reconciliation); one with
     no independent measured review stays out and is named in the summary as unranked;
   - if a tracked model's evidence has changed (a review landed, the measured figure was for a
     larger size), re-rank it — a stale `why` line is a stale ranking.
   Record the outcome as `meta.recommendation` **and** `meta.recommendation_history[<current week>]`,
   and set `meta.recommendation_week` to the current ISO week. If the ranking genuinely did not
   change, that is a result: write the same ids with today's basis and say "unchanged, re-checked".
### Sunday — price and publish

3. **Collect.** `python scripts/collect.py` — one JSON line per model with `price`,
   `availability`, `http_status`. Never invent a price: a failed fetch is `null`. Admission is
   Saturday's job: do not add models here, and never set `recommendation_week`.
4. **Update history.** One entry per model under the current ISO week key in `assets/history.json`.
   Keep every older week untouched.
5. **Detect drops.** A model leaves the list when any of:
   - product page 404 / delisted → `status: dropped`, `dropped_week: <week>`;
   - `OutOfStock` two runs in a row → dropped with reason `no stock`;
   - superseded by a newer model at the same tier (step 2, note it).
   Dropped models are **never deleted** — they stay in history and render greyed out with
   their last price, so the report shows what left and when.
   A model present in the listing but out of stock is *not* a market exit: check a second retailer
   before writing a drop, and say so in `drop_reason`.
6. **Render (optional).** `python scripts/render.py --history assets/history.json --out <html path>`
   prints the terminal table and writes a local HTML dashboard for an in-chat preview. Skip it
   unless the user asks to see the chart.
7. **Publish.** `python scripts/publish_site.py --history assets/history.json --push` renders
   `tv/index.html`, updates the site index, commits and pushes the reports repo. Quote the git
   result and the page verification; a failed push is reported, never retried blindly. If it
   prints `WARNING: ranking not re-derived for <week>`, step 2 did not happen — fix step 2, do not
   ship a report that implies the ranking is current.
8. **Write the summary.** Only what changed: price moves ≥ € 50, new/dropped models, entrants
   considered and rejected (with the reason), and whether the ranking changed or held. Cap at
   ~10 lines; the table carries the rest.


## Ranking logic (re-derived every run)

Rank by measured picture quality first (independent lab numbers), then price at the same
size, then Dolby Vision support, then gaming/connectivity. Keep a one-line reason per model
in `history.json` (`why`) so the ranking is auditable week to week.

The ranking is **not** stored opinion. Each run re-derives it via `product-buying-research`
(weekly workflow step 2) from that week's evidence and records the week in
`meta.recommendation_week`. Rules:

- A `why` line carrying a measurement (`3.106 nits`, `1.530 zones`) is a claim with a date. If the
  run did not re-check it, the ranking is stale and the publisher says so — fix step 2 rather than
  editing `recommendation_week`.
- Changing a recommendation needs a reason that would survive a challenge: new measured evidence, a
  model leaving/entering the market, or a price move large enough to change who wins the tier.
- An entrant needs **both** a cited independent measured review **and** a verified buyable price.
  Neither alone admits a model; rejected candidates are named in the summary with the reason.
- Sibling trims of one panel (art frame, one-connect box, TV+bar bundle) are one contender, not two.

### Using the registry outside the weekly run

A buying-research question ("what is the best 65-inch TV available here now") can reuse this
registry as its shortlist spine: run `python scripts/scan_market.py --no-write` and
`python scripts/collect.py` read-only, quote today's readings in the answer, and skip the history
write entirely — the Sunday run owns the week key. Say in the answer that the figures are a
mid-week read of the tracked models, and that the ranking is the one last re-derived in
`meta.recommendation_week`.


## Pitfalls (always on)

- **Starting the run at `collect.py`.** `collect.py` only knows the models already in
  `history.json`; without `scan_market.py` + `product-buying-research` the report re-prices a frozen
  shortlist and calls it the market.
- **Serving a stored ranking as this week's verdict.** `meta.recommendation` is data; the verdict is
  `meta.recommendation_week >= current_run.week`. The publisher warns on a mismatch — treat that
  warning as a failed run, not a formatting quirk, and never hand-set `recommendation_week`.
- **Writing to the vault from this skill.** Vault delivery belongs to `product-buying-research`;
  `publish_vault.py` is retired.
- **Never state a price without a fetch in the same run.** `null` + "could not verify" beats a guess.
- **Citing a size you did not buy.** Vendor measurements quoted in a review are often from the
  77/83-inch unit; a 65-inch ranking must rest on 65-inch figures.
- **Coolblue `OutOfStock` is not a market exit.** Check a second retailer before writing a drop, and
  name where it is still listed in `drop_reason`.

Everything else — parser quirks, Coolblue decimal commas, `?page=N`, f-string/HTML traps, the
ISO-week collision on Sunday runs, retailer-specific fetch methods — is in
`references/pitfalls.md`. Read it before touching `collect.py`, `render.py` or `scan_market.py`.

## Operations reference

`references/operations.md` holds the `history.json` schema and its invariants, the output contract,
the table rules, the review-first rule for layout changes, the cron wiring (two jobs) and the
user-confirmed preferences. Read it before changing data, layout or scheduling. Read
`references/pitfalls.md` before touching the collector or the renderer.

