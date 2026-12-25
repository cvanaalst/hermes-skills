---
name: apple-health-import
description: "Use when importing Apple Health exports into Chris's vault."
version: 1.0.0
metadata: { "hermes": { "tags": ["health", "apple", "obsidian", "coach"] } }
---

# Apple Health import

Turns the iPhone "Health data" app export (JSON, `com.rumjahn.health.raw`) into the
same shape as the sports-health log: one row per day, monthly notes, one CSV.

```
S="$HERMES_HOME/skills/apple-health-import/scripts/health_import.py"
T="$HERMES_HOME/skills/apple-health-import/scripts/health_trends.py"
$PY $S import --path <export.json>     # merge into $HERMES_HOME/data/health/daily.jsonl
$PY $S report [--from D --to D]        # terminal table, joined with Strava load
$PY $T flags                           # active flags + plan guidance
$PY $T render --clean --out DIR        # health-YYYY-MM.md, health-overview.md, data/health-daily.csv
$PY $T publish --out DIR               # wrap as inbox notes (folder: sports-health)
```

The vault gets `memory/sports-health/health-overview.md`, `health-YYYY-MM.md` and one
`memory/sports-health/data/health-daily.csv`. In the coach profile **the import is manual**:
Chris sends the JSON (the "Claude Research" preset, weekly since 20 Dec 2026), you run
`import` → `render` → filtered `publish`. A reminder job `4ea81c9f5f35` (sundays 09:00
Europe/Brussels, no_agent, script `$HERMES_HOME/scripts/health_export_reminder.py`,
delivers to telegram) asks him for the export each week. There is no health-export
refresh job in this install — do not assume an `attachments/health_export*.json` gets
imported on its own.

Trend rules (declared in `RULES` in `health_trends.py` and printed into the note):
resting HR +3/+5 bpm week over week, HRV −10/−20 %, sleep −0.75 h vs 28-day or <6.0 h,
weight ±1.5 kg in 7 days, **load ratio 7d/28d flagged upward only (>1.35 watch, >1.6 alert)**, steps −30 %. Two rules that
matter: the **combination flag** requires load *ramping* (ratio >1.3) **and** HRV dropping —
a load drop plus low HRV is detraining, not overreach, and firing on it reads as a false
alarm; and a **slow slope** line reports first-year→last-year deltas because a gradual
multi-year drift never trips a weekly band. Yearly means require ≥10 readings of a metric
so a single weigh-in cannot become a yearly average.

The skill directory is `apple-health-import`; the script is `health_import.py` inside it.

## When to Use

- Chris sends an Apple Health export (JSON from the "Health data" app, or an `export.zip` from the Health app) and wants it in the vault.
- Health questions need real numbers: resting HR, HRV, sleep, weight, VO2max trends across weeks, or recovery compared against training load.
- The daily or monthly health sync needs a re-render, a parser fix, or a new metric.
- "Can you read my iPhone's health data?" — answer with the export route, never with a claim of direct device access.

## Which export to ask for

JSON, **daily aggregate**, widest preset that covers HRV + sleep. Say this explicitly, because the app offers XML/CSV/per-sample alternatives that are all worse here:

- JSON over CSV: units and metadata travel with each metric, so nothing has to be guessed (`hrv` ms vs `weight` kg).
- Daily aggregate over per-sample: 14,000 HR samples a month add nothing a trend needs, and they bloat the vault.
- Keep local timestamps **with their UTC offset** in the request, then strip the offset on import (see the `+0000` rule below).
- Ask for the full range in one file — a month is ~11 KB, so four years is a couple of MB. Overlapping ranges are harmless because import merges by date.
- Say which metrics are missing from a given preset rather than silently accepting them: the "Claude Research" preset carries HR, HRV, RHR, sleep, steps, weight, workouts but **no VO2max, active energy, body fat, SpO2 or respiratory rate**.

## Facts that decide correctness

- **The sleep row is dated on the WAKE-UP day.** `bedtime` belongs to the previous evening; do not bucket it by `date` for "went to bed on" questions.
- **Timestamps carry a `+0000` suffix but are local wall clock** in the export's `timeZone` (Europe/Brussels). Strip the offset, never convert, or sleep shifts an hour and lands on the wrong day.
- **Daily aggregates only.** `heart_rate.value` is the day's mean, `min`/`max` its extremes; HRV is `HKQuantityTypeIdentifierHeartRateVariabilitySDNN` in ms. `sample_count` is not a sample count in the usual sense (it is 1 even with thousands of readings).
- **`workouts.types` may be opaque** (`Activity 11` is a generic Apple activity type, not a name). Named types (Rowing, Walking) are reliable; anything else must be joined from Strava instead of trusted.
- Import is idempotent by date: re-importing a wider range merges, and a later non-null value wins.
- **Changing the parser requires deleting the store first.** Because the merge only overwrites non-null values, a re-import after a parse fix keeps the old wrong value and the fix looks like it did nothing. `rm $HERMES_HOME/data/health/daily.jsonl` and re-import from the export.
- **An export's first day can be a fragment cut by the range start.** The exporter begins mid-day: the leading date arrives with a sliver of sleep (bedtime and wake 16 min apart), a collapsed HRV spread (min≈max) and a fraction of the day's steps. Non-null merge overwrites the full record an earlier export already stored for that date. `cmd_import` now skips that leading date when `_lead_clipped()` matches (sleep <1 h vs stored >3 h, HRV spread <1 ms vs stored >5 ms, or steps <0.5× stored) and reports it as `skipped_leading_partial`. Do not "fix" this by deleting the guard — the clipped 13 Dec row was 0.28 h of sleep against the stored 6.28 h.
- **`wake_time` repeats `bedtime` on days with two sleep records.** Detect it as an impossible window (measured sleep+awake exceeding wake−bed by >2 h), then blank the wake time and set `sleep_window_flag: ambiguous` — print the flag in the CSV, never invent a time. Without this the note claims a 22-hour night.
- **Sleep hours are not "in bed" hours.** `in_bed_hours` arrives null; `asleep_hours` is already net of awake time, so do not subtract `awake_hours` again.

- **The store uses abbreviated keys — a guessed one returns `None` silently.** Read the mapping table in `references/export-schema.md` before hand-reading `daily.jsonl`: `rhr`, `hrv_ms`, `sleep_asleep_h`, `weight_kg`. A week-mean over a wrong key looks like a missing metric, not like a bug.

Full JSON shape, per-section field map and the quirks of each section: `references/export-schema.md`.

## Fresh-profile / history guard (check before every render)

The local stores (`$HERMES_HOME/data/health/daily.jsonl`, `$HERMES_HOME/data/strava/activities.jsonl`)
are not backed up from the vault. In a profile where they are missing, importing one
31-day export and rendering will rebuild every month note from 31 days and shrink the
9-year vault history. Before the first render in a profile, or whenever the vault CSV
is longer than the store:

```
$PY $HERMES_HOME/skills/apple-health-import/scripts/seed_from_vault.py   # idempotent: fills gaps from vault CSVs
$PY $S import --path <export.json>    # then the new export (non-null wins)
```

- **Verify the totals, not the exit code.** `health-overview.md` must say `N days stored`
  equal to vault days + new days (e.g. 4366 → 4386), and the year-by-year table must
  still hold all years; a single-year table means the store was too short.
- **Steps/rhr must stay ints.** The CSV round-trip yields `12858.0` in every day row,
  which diffs the whole vault for a formatting change only. `seed_from_vault.py` casts
  integral floats for `steps`/`rhr`; if you seed by hand, normalise those keys.
- **An empty Strava store renders `Sessions 0 / Load 0` on every row with no error.**
  Backfill `strava_sync.py backfill --from <store start> --to today` (one API call) or
  seed from the vault's `strava-all.csv`, then re-render and confirm the weekly table has
  sessions/load before publishing.
- **Rendering all months then `publish` emits one inbox note per month (145) even though
  only 2 differ** (the rest differ only in `generated:`). Publish from a filtered staging
  dir holding only the changed months + `health-overview.md` + `data/health-daily.csv`;
  `publish` reuses the existing inbox note by slug, so a corrected re-run overwrites
  rather than adding a new stamped note.
- **Publishing is not landing.** The inbox notes are applied by the daily consolidation
  job (08:00 Europe/Brussels, `/opt/data/cron/jobs.json` `Daily vault consolidation`);
  until then `memory/sports-health/` still holds the previous version and the notes are
  untracked in the vault repo. Nothing in the coach profile consolidates them on demand.

## Ingest mechanics

- **A bare export with no question is a full pass.** Chris sending only the file means: import it, run `report` and `flags`, then answer with week-mean trends across the exported window, the gate verdict, which metrics the preset left out, and an offer to render/publish — do not ask what he wants first.
- **A "0 sessions / 0 load" column or `flags` showing no load flag means the join is empty, not that training was absent.** `report`'s sess/load/min columns, the weekly table in the rendered note and `flags`' load-ratio check all join against `$HERMES_HOME/data/strava/activities.jsonl`, which does not exist in this profile until the Strava sync has run; the join then reads 0 for every day and the load flag can never fire. Fix it before trusting or publishing anything: `$PY $HERMES_HOME/skills/strava-metrics/scripts/strava_sync.py backfill --from <export start> --to <export end>` (one API call per ~200 activities), then re-run `render`. Check the rendered month note's Weekly table shows non-zero Sessions/Load before showing it to Chris — a published note claiming 0 sessions contradicts the Strava log. If backfill is unavailable, fall back to summing minutes from `strava.py activities --days 28` (7-day minutes / (28-day total / 4), >1.35 watch, >1.6 alert) and say the note's load columns are empty. Reconcile the export's `workouts` list against Strava by date as well — the two can disagree and Strava is authority.
- Drop the file anywhere readable and import it from there; `attachments/` under the profile, `data/health/incoming/` and a Telegram document attachment path all work.
- **A file saved by `root` is fine.** Ownership does not block a read at mode 644, and a `hermes`-owned directory lets you unlink it. Do not ask Chris to re-do the download as another user; check mode and directory first.
- Render to a staging directory and show the user the rendered month note before publishing into `memory/sports-health/` — this pipeline goes through inbox notes and `consolidate-vault`'s applier, exactly like the Strava log, so a layout veto is cheap before the first push.
- **`publish --out DIR` is the end of the job, not the middle of it.** It writes four dated notes into `/opt/data/obsidian-vault/inbox/hermes/` (one per target: month notes, `health-overview.md`, `data/health-daily.csv`) and prints `published` / `skipped_identical`. Those files are *untracked* in the vault repo and nothing applies them during your turn: no applier script exists in the coach profile; the daily `Daily vault consolidation` cron job (08:00 Europe/Brussels) reads the inbox and merges. So after publishing: confirm the four files exist with `git status --short` in the vault (they should show as `??`), do NOT write `memory/sports-health/` directly and do NOT commit the vault, and tell Chris the notes land at the next consolidation run while `memory/` still holds the previous version until then.
- When editing `scripts/health_import.py`, follow the pipeline-edit rules in the `strava-metrics` skill (never rewrite a script with `open(p, "w").write(open(p).read())` — that empties it).

## Guardrail

HRV, resting HR and sleep are reported as trends and never interpreted as a diagnosis. Persistent multi-day shifts get flagged to Chris and referred to his doctor, with the numbers cited.
