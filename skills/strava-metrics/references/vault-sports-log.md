# Publishing Strava history into the Obsidian vault (Sports & Health)

Status: **built and verified.** 3,319 sessions (2016-03-22 onward), 124 month notes, 11 year rollups, one combined CSV, plus the yearly exercise analysis. Every number below came from a real run; re-verify counts after any change to the renderer.

## Vault rules that constrain the whole design

`/opt/data/obsidian-vault/AGENTS.md` forbids writing `memory/` outside the `consolidate-vault` skill. A sync job may only:

1. write new notes into `inbox/hermes/`,
2. commit + push them (`git add inbox/hermes/`, not `-A`),
3. let the consolidation pass apply them.

The producer therefore never writes the vault's `memory/` tree. Content goes in under a trailing heading `## Proposed content for` + the target path in backticks; the applier overwrites the target deterministically (no LLM merge, so a 25-row table cannot lose rows). `--dry-run` before the real pass.

Delivery to the remote is only proven by `git ls-remote origin refs/heads/main` plus `git cat-file -e <sha>:<path>` for each file written — the Obsidian Git plugin pushes on its own timer, so a fetched `origin/main` can lag and read as a failed push.

## Actual layout

```
memory/sports-health/
  2016-03.md … 2026-11.md      # monthly log, one table row per session (generated)
  2016.md … 2026.md            # year rollup: by sport, by month, longest, fastest rowing, gaps
  overview.md                  # hub: query recipes, conventions, period + month index
  exercises-2016.md … 2026.md  # yearly exercise analysis parsed from descriptions
  exercises-all.md             # movement x year matrix (repeated movements; long-tail count)
  health-2014-12.md … 2026-11.md  # monthly health overview, Strava load column joined (apple-health-import)
  health-overview.md           # rolling 7/28-day recovery windows, flags, plan guidance (apple-health-import)
  plan-YYYY-Www.md             # one training plan per ISO week (weekly-plan)
  tyrun-hasselt-2027-standards.md  # dated race reference: course order, station standards, penalties
  data/strava-all.csv          # every session, all years, one row each
  data/health-daily.csv        # one row per day: RHR, HRV, sleep, steps, weight + joined load
```

Flat under one folder, routed as `folder: sports-health` + `project: <period>`; that pair is what makes consolidation update an existing note instead of creating a new one. `overview.md`, not `sports-health.md`. Months with no session simply have no note.

Grain: **monthly**, not per-activity. At ~275–600 sessions/year, per-activity notes would mean hundreds of files and commits a year; a month note is 25–40 rows.

## Note schema (as built)

```markdown
---
type: sports-log
period: 2026-11
period_kind: month
sessions: 14
moving_hours: 24.1
distance_km: 40.0
load: 912
sports: [CrossFit, Rowing, Walk]
active_days: 14
sources: [strava]
generated: 2026-11-26
tags: [sports-health, strava, 2026]
---

# November 2026

## Sessions
| Date | Time | Sport | Session | Duration | Distance | Pace | Avg HR | Load | Strava |

## Weeks
| Week | Sessions | Hours | km | Load | Mix |

## Session details
> [!note]- 2026-11-25 · CrossFit · Crossfit: Tyrun training
> <the description text, verbatim>

## Notes
<!-- free text, preserved verbatim on every rebuild -->
```

Rules that make it queryable:

- **English headings**, activity names verbatim from Strava. Chris answered this explicitly; do not localise to Dutch.
- **ISO date first in every row** so `2026-11-24` and `2026-W48` work as plain search keys in Obsidian and as grep patterns — only `obsidian-git` and `print` plugins are installed, no Dataview.
- **Preserve the `## Notes` section verbatim on every rebuild** (read the existing vault note, re-emit that section). Without it the first regeneration eats whatever Chris typed.
- **Descriptions render as collapsible callouts** (`> [!note]-`) — the `>` prefix also neutralises any markdown heading inside his free text, and the collapsed form keeps a 40-row table readable.
- Aggregates live in the frontmatter so a period can be compared without parsing tables. `load` is Strava relative effort: label it a load proxy, never a health measurement.
- Pace column is unit-aware: `/500m` rowing, `km/h` rides, `/km` foot sports, `—` where it does not apply.

## Two layers

- **Raw, outside the vault:** `$HERMES_HOME/data/strava/activities.jsonl` — one merged object per activity keyed by `id`, tombstones for deleted ones, plus `state.json` (last sync, newest/oldest start, count). Rebuildable source of truth; the JSON does not belong in a git-synced vault.
- **Staging:** `$HERMES_HOME/cache/strava-render/` and `cache/exercise-render/`, wiped and rebuilt every run.
- **Rendered, in the vault:** the notes above. Never hand-edited, so a bad render is recoverable.

Descriptions and private notes come from the account export, not the API (`export --path <zip|csv>`), because the read quota (1000/day) makes 3,319 detail calls a multi-day job.

## Daily job (05:30 Europe/Brussels, this profile)

1. `git pull --rebase --autostash` in the vault
2. `strava_sync.py sync` — delta with a 3-day overlap so renames and late edits land
3. **`changed: 0` and `pruned: 0` → stop.** Silent no-op: no render, no note, no commit
4. `details --budget 100 --sleep 9.5` for new sessions only
5. `render`, then `publish --only <changed periods> <their years> overview`
6. `strava_exercises.py render` + `publish` (rebuilds the exercise analysis)
7. commit + push `inbox/hermes/`
8. apply with the **coach-profile** `apply_proposed_notes.py` (it accepts non-`.md` data targets; the default profile's copy does not)
9. add an index line for any new month/year/exercises note, then `check_links.py` must report 0 dead and 0 unindexed
10. commit, `pull --rebase --autostash`, push, verify remote paths

The job applies its own notes rather than waiting for the 07:00 consolidation in the default profile, because that copy would skip the CSV target and leave the note in the inbox. A second consolidation 90 minutes later is harmless (empty inbox = no-op).

## Index bookkeeping

The Sports & Health sub-index `memory/sports-health/index.md` (split out of `memory/index.md` on 2026-12-25) needs a line per generated note or the index check reports it `UNINDEXED`: hub, year rollups and every month under `## Activity log (Strava)`, then `## Exercises` (the analysis notes), `## Health & recovery` (health-overview plus the health months, one line per year) and `## Weekly plans` (plan notes, one line added per week). When a family of notes grows by the month (health months, ~144 of them), link a whole year on one line — `- Health 2026 (12 months): [[…-01]] [[…-02]] …` — otherwise the index becomes unreadable while still satisfying the checker. Add a `## Decisions` line recording that these notes are generated and that hand-written text belongs in `## Notes`. Derive each summary number from the note's frontmatter, never by hand.

## Verification checklist

- Sum of the `sessions:` frontmatter across month notes == the store's record count == the API's own count for the range (3,319 at full history).
- CSV line count == store count + 1 header line; more means an unescaped newline in a text field (join description lines before writing the row).
- `check_links.py`: 0 dead links, 0 unindexed.
- Spot-check two or three named sessions against Strava (date, distance, HR, duration).
- `git ls-remote` head == local HEAD, `git status --porcelain` empty, `git cat-file -e` for every written path.

## Deferred / open

- **Synonym curation of the exercise one-off tail.** ~1,300 movements appear once each, mostly spelling variants; the `SYNONYMS` table in `strava_exercises.py` is where merges go ("db = dumbbell", "wbs = wallball shots"). Chris has not reviewed a mapping list yet.
- **Health metrics** are built: `apple-health-import` owns `health-YYYY-MM.md`, `health-overview.md` and `data/health-daily.csv` on the same inbox/consolidation pipeline, refreshed weekly (Sunday 18:00) rather than daily.
- **Training plans** are built: `weekly-plan` writes `plan-YYYY-Www.md` from the Strava load and the health flags; the plan reads this log and the health overview, so keep the frontmatter field names stable (`load`, `sessions`, `rhr_7d`, `hrv_7d_ms`).
