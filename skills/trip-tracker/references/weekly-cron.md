# Weekly trip review — cron job

Scheduled job in the trip-planner profile:

| Field | Value |
|---|---|
| name | `weekly-trip-review` |
| job_id | `285a472cfc4e` |
| schedule | `every monday 8am` |
| timezone | `Europe/Brussels` |
| next run | first Monday after creation |
| deliver | origin chat (this desktop session) |
| continuity | true (each run sees its own previous output) |
| attach_to_session | true (Chris can reply to the briefing) |
| skills | `trip-tracker`, `travel/trip-planning` |
| workdir | `/opt/data/profiles/trip-planner` |

The prompt is stored in `/opt/data/profiles/trip-planner/cron/jobs.json` (profile-local, not in this repo).
It runs the weekly procedure in `SKILL.md` → "Weekly review (Monday cron)".

## What the job creates on its own

- One-shot cron jobs `deadline-<slug>-<what>` for dated booking windows in the next 45 days.
- One-shot cron jobs `checkin-<slug>-out` / `checkin-<slug>-ret` 24 h before each departure once departure is within 60 days.
- Checks `cronjob_manage list` first so a Monday run never duplicates an existing reminder.

## Recreating the job in a fresh profile

Use `cronjob_manage action=create` with the name, schedule and timezone above, skills
`["trip-tracker", "travel/trip-planning"]`, continuity + attach_to_session true, workdir
`/opt/data/profiles/trip-planner`, and a prompt that points at this skill's weekly procedure.
