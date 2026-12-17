# "Health data" app export — JSON schema

Contract `com.rumjahn.health.raw`, `formatVersion: ai-preset-v1`, produced by the iOS app "Health data". One file, daily aggregates, `timeZone` at the top (Europe/Brussels for Chris).

## Top level

```json
{
  "contract": "com.rumjahn.health.raw",
  "exportDate": "2026-11-28 10:11:08 +0000",
  "formatVersion": "ai-preset-v1",
  "preset": { "id": "claude_research", "name": "Claude Research" },
  "range": { "start": "2026-10-29", "end": "2026-11-28" },
  "recordCount": 178,
  "schemaVersion": "3.0",
  "timeZone": "Europe/Brussels",
  "sections": { "<name>": { … } }
}
```

## Sections

Sections the app can emit: `blood_glucose`, `heart_rate`, `hrv`, `mood`, `resting_heart_rate`, `sleep`, `steps`, `weight`, `workouts`. A section that has no data still appears, with `"available": false` and optionally a `diagnostics` list — treat it as "not exported", never as zero.

Quantity sections share this shape:

```json
"hrv": {
  "available": true,
  "metric": "HKQuantityTypeIdentifierHeartRateVariabilitySDNN",
  "unit": "ms",
  "days": [ { "date": "2026-10-29", "value": 19.12, "min": 12.46, "max": 27.98, "sample_count": 1, "unit": "ms" } ],
  "summary": { "average": 29.96, "minimum": 19.12, "maximum": 46.11, "days": 31, "total": null },
  "diagnostics": []
}
```

`value` is the day's mean, `min`/`max` its extremes. `sample_count` is 1 even with thousands of underlying readings — do not use it as a volume or confidence measure. `total` is null for averages.

Sleep and workouts are shaped differently:

```json
"sleep": { "days": [ {
  "date": "2026-11-02", "bedtime": "2026-11-01 23:20:47 +0000", "wake_time": "2026-11-02 06:35:58 +0000",
  "asleep_hours": 7.13, "core_hours": 5.73, "deep_hours": 0.28, "rem_hours": 1.12,
  "awake_hours": 0.125, "in_bed_hours": null } ],
  "summary": { "average_asleep_hours": 6.53, "average_deep_hours": 0.37, … } }

"workouts": { "days": [ { "date": "2026-11-03", "count": 1,
  "total_minutes": 55, "types": ["Rowing"] } ],
  "summary": { "count": 17, "total_minutes": 1803.97, "by_type": { "Activity 11": 13 } } }
```

## Mapping used by `scripts/health_import.py`

| export path | store field |
|---|---|
| `heart_rate.days[].value/min/max` | `hr_avg`, `hr_min`, `hr_max` |
| `hrv.days[].value/min/max` | `hrv_ms`, `hrv_min`, `hrv_max` |
| `resting_heart_rate.days[].value` | `rhr` |
| `steps.days[].value` | `steps` (int) |
| `weight.days[].value` | `weight_kg` |
| `sleep.days[]` hours | `sleep_asleep_h`, `_core_h`, `_deep_h`, `_rem_h`, `_awake_h` |
| `sleep.days[].bedtime/wake_time` | `sleep_bedtime`, `sleep_wake` as `HH:MM`, offset dropped |
| `workouts.days[]` | `workouts`, `workout_minutes`, `workout_types` |

## Quirks worth remembering

- Every timestamp ends in `+0000` while the payload declares `timeZone: Europe/Brussels` — the values are local wall clock with a wrong offset. Slice the time, never apply the offset.
- `sleep.date` is the wake-up day; `bedtime` is the previous evening.
- On days with two sleep records `wake_time` repeats `bedtime`. Detect via the impossible window and blank it (`sleep_window_flag: ambiguous`).
- `workouts.types` often reads `Activity 11`, a generic Apple activity kind. Only named types are usable; join training detail from Strava.
- A month of this export is ~11 KB, so a multi-year export is small enough to send as a file (Telegram bot limit is 50 MB).
