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
`memory/sports-health/data/health-daily.csv`. The weekly refresh job (Sunday 18:00
Europe/Brussels) imports the newest `attachments/health_export*.json`, renders, publishes
and consolidates; it no-ops when no newer export exists.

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
- **`wake_time` repeats `bedtime` on days with two sleep records.** Detect it as an impossible window (measured sleep+awake exceeding wake−bed by >2 h), then blank the wake time and set `sleep_window_flag: ambiguous` — print the flag in the CSV, never invent a time. Without this the note claims a 22-hour night.
- **Sleep hours are not "in bed" hours.** `in_bed_hours` arrives null; `asleep_hours` is already net of awake time, so do not subtract `awake_hours` again.

Full JSON shape, per-section field map and the quirks of each section: `references/export-schema.md`.

## Ingest mechanics

- Drop the file anywhere readable and import it from there; `attachments/` under the profile and `data/health/incoming/` both work.
- **A file saved by `root` is fine.** Ownership does not block a read at mode 644, and a `hermes`-owned directory lets you unlink it. Do not ask Chris to re-do the download as another user; check mode and directory first.
- Render to a staging directory and show the user the rendered month note before publishing into `memory/sports-health/` — this pipeline goes through inbox notes and `consolidate-vault`'s applier, exactly like the Strava log, so a layout veto is cheap before the first push.
- When editing `scripts/health_import.py`, follow the pipeline-edit rules in the `strava-metrics` skill (never rewrite a script with `open(p, "w").write(open(p).read())` — that empties it).

## Guardrail

HRV, resting HR and sleep are reported as trends and never interpreted as a diagnosis. Persistent multi-day shifts get flagged to Chris and referred to his doctor, with the numbers cited.
