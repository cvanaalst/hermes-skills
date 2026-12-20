---
name: strava-metrics
description: "Use when reading or publishing Chris's Strava data."
version: 1.0.0
metadata: { "hermes": { "tags": ["strava", "training", "health", "coach"] } }
---

# Strava metrics

Pulls actual training data for the coach bot. Everything goes through one stdlib-only script so no dependencies are needed.

## When to Use

- Chris asks what he actually trained, how load moved across weeks, or a weekly plan needs his real numbers before it is written.
- Session **descriptions** matter: WOD contents, sets/reps/weights, exercise history per year.
- The vault `Sports & Health` log needs a backfill, a re-render, or the daily job changed.
- The Strava OAuth setup is discussed or credentials look missing.

Not for medical interpretation: `suffer_score`, HR and HRV are load proxies. Flag an observation, send a symptom to his doctor.

```
S="$HERMES_HOME/skills/strava-metrics/scripts/strava.py"
PY=${PYTHON:-python3}
```

## Credentials

The script reads `STRAVA_CLIENT_ID`, `STRAVA_CLIENT_SECRET` and `STRAVA_REFRESH_TOKEN` from `$HERMES_HOME/.env` (this profile's `.env`). It parses that file itself — Hermes does not export profile `.env` values into subprocesses, so `python3 strava.py` inherits no `STRAVA_*` vars. If a call ever reports a missing credential, check the file, not `env | grep STRAVA`.

Check whether a value is present without ever printing it — measure lengths: `awk -F= '/^STRAVA_/{print $1, length($2)}' $HERMES_HOME/.env` (client id ~6 digits, secret 40 chars, refresh token non-zero once exchanged). `0` means the key exists and is empty, which is the state before the hand-off — not a broken file.

Setup, only if `$PY $S athlete` fails with a missing-credential error. Three legs, and the split of who does what is the whole trick:

1. **Strava API app — Chris, ~2 min.** `strava.com/settings/api` → Create Application. Authorization Callback Domain must be exactly `localhost` (the script's `REDIRECT` is `http://localhost/exchange_token`); category Data Importer. Gives a Client ID (~6 digits) and Client Secret (40 chars).
2. **Credentials into the env file — Chris, in the file.** He fills `STRAVA_CLIENT_ID` / `STRAVA_CLIENT_SECRET` in `$HERMES_HOME/.env` himself; only the Client ID may come through chat. From the host that is `docker exec -it -u hermes <container> ...` — the file is `-rw------- hermes:hermes`, so it has to be edited as `hermes` (uid 10000). A `python3 -c` snippet using `getpass` keeps the secret out of shell history.
3. **`$PY $S auth-url`** — prints the authorize URL; hand it over as a URL, not as prose. Chris approves and lands on `http://localhost/exchange_token?...` which fails to load; the `code=` parameter in that address bar (about 40 hex chars) is what you need. Then `$PY $S exchange <code>` writes `STRAVA_REFRESH_TOKEN` into the `.env` and prints the athlete's name.

OAuth flow pitfalls, all of which cost a round-trip when missed:

- **Do not do the approve leg in the container browser.** Strava requires a login there and the vault starts empty, so it dead-ends on `strava.com/login`. State plainly that Chris has to approve on a device where he is logged into Strava. Offer the masked-login route (save the login through `browser_vault`, then you click Authorize and read `code` off the redirect yourself) only as a fallback if he cannot reach the address bar.
- **When he sends back a URL, check which URL it is before acting.** He will paste the authorize URL, or the consent page's cookie-policy text, instead of the post-redirect code. The tell: no `code=` parameter. Say what is missing and what the code looks like; do not re-run `auth-url` or assume approval happened.
- **Codes are single-use and die within minutes** — never re-run `exchange` with an old code; get a fresh one via `auth-url`.
- **Never paste the client secret or refresh token into chat**, and never ask for the password of his Strava account.
- **After `exchange` succeeds, verify with `athlete`, then `activities --days 28`** — a stored refresh token with a failed API call looks identical to a working setup until you read data.
- **Only re-run the setup if a credential is actually missing.** A "not set in this profile's .env" message after Chris has written the values means the *script* is not reading the file, not that he typed it wrong — fix the loader, never ask him to re-enter the secret.

## Reading the data

```
$PY $S athlete                       # who is connected
$PY $S activities --days 28          # recent sessions: date, type, name, distance, moving time, avg HR
$PY $S activities --days 28 --type Rowing
$PY $S activity <id>                 # one session in detail
$PY $S stats                         # totals + recent totals per sport
```

Always pull `activities` before writing or adjusting a training week. Compare planned vs actual, and look at load across weeks, not a single session.

### History and paging

`activities` returns **one page** (max 200) and has no range flag beyond `--days`, so multi-year history needs a paging loop: `GET /athlete/activities?after=<unix>&before=<unix>&page=N&per_page=200`, incrementing until a short page comes back (an empty list terminates; cap the page counter). Limits are 200 requests / 15 min and 2000 / day, reported in `x-ratelimit-usage` and `x-ratelimit-limit` headers — a full year is ~2 calls, so budget by pages returned, not by days requested. Probe an unknown history with `before=<date>&per_page=200&page=1`: a full page proves more history exists, and the last row dates the boundary.

### Parsing rules that silently corrupt the data

- **`start_date_local` ends in `Z` but is local wall-clock time.** Strava leaves the literal `Z` on the local timestamp, so `2026-11-24T10:16:00Z` is 10:16 in Brussels, not UTC. Read the date straight off it (strip the `Z`); converting it shifts every session by the UTC offset and breaks day/week grouping for rows near midnight. `utc_offset` is supplied separately if a true UTC instant is needed.
- **Absent metrics come back `null`, not `0`** (watts, elevation, cadence, `suffer_score`), and coverage varies by device: HR on nearly every session, `suffer_score` nearly everywhere, watts only from the Concept2 and the bike. Rendering a missing value as `0` invents a session that scored nothing; render `—`.
- **Summary records are the index, not the detail.** Store `id, name, sport_type, start_date_local, moving_time, elapsed_time, distance, average_heartrate, max_heartrate, suffer_score, total_elevation_gain, average_watts, kilojoules, device_name, gear_id, private, manual`. Splits and per-km data only exist on `activity <id>` (`/activities/<id>`), so keep deep detail in Strava rather than copying it.

See `references/vault-sports-log.md` for the agreed layout, schema and daily-sync mechanism when history is published into Chris's Obsidian vault.

`stats` is the weakest command: his CrossFit and rowing barely register in Strava's run/ride/swim totals, so they read as zero sessions. Use `activities` (all types, no `--type` filter) as the source of truth for load, and treat a zero in `stats` as a tagging artefact rather than evidence he did not train. His profile also carries no weight and no FTP — body-composition questions have to go to his scale data, not Strava.

## Sports-health vault log (daily job)

A daily job (`30 5 * * *` Europe/Brussels, job id `1e62667f894f`, **no_agent** script job:
`$HERMES_HOME/scripts/strava_incremental.py`) mirrors new sessions into the Obsidian vault. It runs
`sync --days 7` → if `changed > 0` renders → `publish --only <changed months> <years> overview`;
no change = no stdout = nothing delivered. `scripts/strava_sync.py` is the whole pipeline; it never
writes the vault directly.

**Incremental only.** The 2016→ store seed (`backfill`, `seed_from_vault.py`, the vault CSV) was a
one-off and must not be run again — it costs a full-history API sweep and a full re-render.
`sync --days N` never looks further back than newest-in-store minus (N+3) days.

**Never pass `--prune` to `sync` in the daily job.** In `strava_sync.py` `--prune` is not "also drop
deleted activities": it re-points the window at the OLDEST record in the store, i.e. a full-history
re-fetch (3334 activities, 17 pages, 3306 `changed`). The daily script therefore calls plain
`sync --days 7`.

After a sync that adds a session on a day already in the health store, the health notes'
`Sessions / Load` columns go stale until the next health export is imported and re-rendered
(`health_trends.py render` + filtered `publish`).

```
S="$HERMES_HOME/skills/strava-metrics/scripts/strava_sync.py"
$PY $S sync                            # delta fetch -> local store, prints changed periods
$PY $S details --budget 200            # per-activity description (text under the title)
$PY $S render                          # store -> staging markdown + csv
$PY $S publish --only 2026-11 2026 overview   # staging -> inbox/hermes notes
$PY $S backfill --from 2024-01-01 --to ...    # one-off history load
```

**Descriptions cost one API call per activity.** The list endpoint has no `description`; only `/activities/{id}` does. The real read limit is **100 per 15 min / 1000 per day** (`x-readratelimit-limit`), not the 200/2000 in `x-ratelimit-limit` — check the `x-read*` headers, and pace `details` at `--sleep 9.5`. A full historical description backfill over the API therefore takes days: prefer Strava's account export (`activities.csv`, which carries the Description column) and load it in one pass. `details` is for new sessions only — but it walks *every* activity that still lacks a description (1484 on Chris's account, and most genuinely have none: a 100-activity run returned 0 with text). At `--sleep 9.5` a `--budget 100` run takes ~18 min and blows the 600 s foreground cap (the runner actually cuts foreground calls at ~420 s even when `timeout=600` is passed), so start it with `terminal(background=True)` and poll; a foreground `details` run therefore dies mid-walk — check the new session's `description` in the store before assuming it landed, since it walks newest-first and usually does. the read budget is otherwise spent on a backlog that never clears. `upsert` merges rather than replaces for this reason: a summary-only sync must not wipe stored descriptions.

**Exercise analysis:** `scripts/strava_exercises.py` parses set/rep/weight/distance out of descriptions (`summary`, `report`, `pivot`, `movement "wallball" [--sessions]`, `unparsed`, `render --out DIR`, `publish --out DIR`). It is heuristic: a bare leading number counts as reps, `4x20` as sets×reps, `(9/6)` style brackets are stripped as movement standards, a separate `6kg wallball` line loads the other wallball lines in the same activity, and names containing digits are rejected (they are result lines like `0 1 50 0avg 26sr 135hr`). Name variants are merged by `SYNONYMS` plus a singular/plural pass. **Counting rule (Chris's call): one line in the description = one occurrence** — a line inside a `4 rounds` block counts once, never multiplied by rounds. **Report the long tail honestly:** a full-history parse yields ~6,000 exercise rows but only a few hundred movements that repeat, and roughly two thirds of the keys are variants or fused quantities (`12 cal row 16cal`, `db bench press` vs `dumbbell bench press`). Present the repeated movements and label the rest as a long tail; never quote the raw key count as "distinct exercises", and offer a synonym-curation pass instead of pretending the parse is clean.

**Description source: the account export, not the API.** `strava_sync.py export --path <export.zip|activities.csv>` loads every description in one pass and needs no quota. The export CSV is **localised** (on Chris's account the columns are Dutch: `Beschrijving van activiteit`, `Activiteits-ID`), so match columns by prefix and read it with a real CSV parser — descriptions contain newlines. Roughly half of Chris's sessions carry a description, and the 2022–2023 ones are mostly WHOOP auto-posts (`This amounts to moderate cardiovascular exertion`, `Based on N% Recovery today`): both the month notes and the exercise parser filter that boilerplate out, so raw descriptions must stay unfiltered in the store while rendering filters.

Layers: raw `$HERMES_HOME/data/strava/activities.jsonl` (+ `state.json`) is the source of truth; `$HERMES_HOME/cache/strava-render/` is disposable; the vault gets only `memory/sports-health/{YYYY-MM,YYYY,overview}.md` and one `memory/sports-health/data/strava-all.csv` (every session, all years, one row each), applied by `consolidate-vault`'s `apply_proposed_notes.py` from inbox notes. Keep the data file single: Chris asked for one file for all years, not one per year — data/ files are exempt from `publish --only` so they travel with any changed period.

Rules that keep it correct:

- **`start_date_local` ends in a bogus `Z`** — it is local wall-clock. Strip it; never convert to UTC or sessions shift by 1–2 h around midnight rows.
- **No-op means no writes.** If `sync` reports `changed: 0` and `pruned: 0`, stop before render/publish — otherwise the job rewrites 40 files and commits noise every morning.
- **Publish reuses the existing inbox note** for the same target instead of adding a new stamped one, so an unconsumed note from a failed run cannot pile up. `skipped_identical` is the expected second-run output.
- **CSV targets need the patched applier.** `apply_proposed_notes.py` refuses bodies that do not look like a note; the coach-profile copy accepts non-`.md` targets (data files). The default profile's copy at `/opt/data/skills/` is unpatched. The applier is not a script you run yourself from the coach profile: `publish` writes dated notes into `/opt/data/obsidian-vault/inbox/hermes/` (untracked in the vault repo) and the daily `Daily vault consolidation` cron job in `/opt/data/cron/jobs.json` (08:00 Europe/Brussels) reads them and merges — so after publish, verify the files are there and tell Chris the notes land at the next consolidation run instead of writing `memory/` directly or committing the vault.
- **`## Notes` is preserved.** Renderers read the existing vault note and re-emit that section verbatim; put any hand-written text there, never in the tables.
- Verify a backfill against the API's own count and against the sum of the month-note `sessions:` frontmatter values — both must match the store's record count.
- **Grep the rendered file for its section headings after editing the renderer.** A stray string literal left by a patch (`"", "## Data files", ""` as loose expression statements instead of `lines += [...]`) is valid Python, passes lint and exits 0, yet silently drops a whole section from every note. Read the staged note, do not trust the exit code.
- **Never "edit" a script with `open(p, "w").write(open(p).read())`.** Python evaluates `open(p, "w")` first, which truncates the file, then reads nothing — the script is left empty and still exits 0 when run. Use `patch` for targeted edits or `write_file` with the full content; to transform a file in code, bind the read to a variable before opening for write.
- **Flatten embedded newlines in CSV cells.** Descriptions and WOD text contain line breaks; the `csv` module quotes them correctly but the file then has multi-line records, so `wc -l`, `grep -c` and any line-oriented check report the wrong row count. Join them with ` | ` before writing.
- **A new source or a changed layout goes to staging first.** Render into a scratch directory, show Chris the rendered note, and only then publish through inbox notes — the vault push is a git commit, and a layout veto is nearly free before it.
- **`--to` is inclusive of the whole day**, and `fetch_range` pages until a short page. History is not capped at 2000 rows, but a hand-rolled probe with a `page <= 10` guard silently truncates at 2000 and invents an account start date — page until an empty page instead.
- Full history from 2016-03-22 is loaded (3319 sessions); re-running `backfill` for an overlapping range is safe, it upserts by activity id.

## Rules

- **Check the newest row's date before answering "last N activities".** `activities --days N` does not always return the newest sessions on the first call — the same command can come back with a shorter, older tail and still print a full count line. Re-run (a `--days 7` call is cheap) and cross-check the days against the Apple Health export's `workouts` list, which is an independent second witness of the same sessions; if they disagree Strava is authority.
- **`activities` reads live and does not write the local store — seed it before anything that joins against it.** `$HERMES_HOME/data/strava/activities.jsonl` exists only after `strava_sync.py` has run, and in this profile it is absent by default, so `health_trends.py report`'s sess/load columns and its load-ratio flag read 0 for every day and no load gate can fire. Fix it once: `$PY $HERMES_HOME/skills/strava-metrics/scripts/strava_sync.py backfill --from <first day needed> --to <today>` (one API call per ~200 activities, upserts by id, safe to re-run), then the health join works and a published note no longer contradicts the training log. Fall back to summing minutes from `activities --days 28` (7-day minutes / (28-day total / 4)) only if the sync cannot run, and say the note's load columns are empty.
- **Read the activity titles, not just the columns.** Chris labels sessions with context the numbers cannot carry — illness gaps, "first session back", which coach's block it belongs to. Those words are the only illness/injury signal Strava holds, so quote them when they explain a gap or an HR outlier.
- Cite the numbers you used (dates, distances, HR) so Chris can check them.
- Strava `suffer_score` / relative effort is a load proxy, not a medical measurement.
- Never write to Strava (no uploads, no kudos, no comments) — this skill is read-only.
- If a call fails, report the HTTP status and message; do not estimate the missing numbers.
