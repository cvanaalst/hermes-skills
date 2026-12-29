---
name: watchers-recipes
description: Watchers plus silent no_agent cron and report-publishing recipes.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [cron, polling, rss, github, http, automation, monitoring]
    category: devops
    requires_toolsets: [terminal]
    related_skills: [watchers]
---

# Watchers

Poll external sources on an interval and react only to new items. Three ready-made scripts plus a shared watermark helper; wire them into a cron job (or run them ad-hoc from the terminal).

## When to Use

- User wants to watch an RSS/Atom feed and be notified of new entries
- User wants to watch a GitHub repo's issues / pulls / releases / commits
- User wants to poll an arbitrary JSON endpoint and get notified on new items
- User asks for "a watcher for X" or "notify me when X changes"

## Mental model

A watcher is just a script that:

1. Fetches data from the external source
2. Compares against a watermark file of previously-seen IDs
3. Writes the new watermark back
4. Prints new items to stdout (or nothing on no-change)

The scripts below handle all three. The agent runs them via the terminal tool — from a cron job, a webhook, or an interactive chat — and reports what's new.

## Ready-made scripts

All three live in `$HERMES_HOME/skills/devops/watchers/scripts/` once the skill is installed. Each reads `WATCHER_STATE_DIR` (defaults to `$HERMES_HOME/watcher-state/`) for its state file, keyed by the `--name` argument.

| Script | What it watches | Dedup key |
|---|---|---|
| `watch_rss.py` | RSS 2.0 or Atom feed URL | `<guid>` / `<id>` |
| `watch_http_json.py` | Any JSON endpoint returning a list of objects | Configurable id field |
| `watch_github.py` | GitHub issues / pulls / releases / commits for a repo | `id` / `sha` |

All three:

- First run records a baseline — never replays existing feed
- Watermark is a bounded ID set (max 500) to cap memory
- Output format: `## <title>\n<url>\n\n<optional body>` per item
- Empty stdout on no-new — the caller treats that as silent
- Non-zero exit on fetch errors

## Usage

Run a watcher directly from the terminal tool:

```bash
python $HERMES_HOME/skills/devops/watchers/scripts/watch_rss.py \
  --name hn --url https://news.ycombinator.com/rss --max 5
```

Watch a GitHub repo (set `GITHUB_TOKEN` in `${HERMES_HOME:-~/.hermes}/.env` to avoid the 60 req/hr anonymous rate limit):

```bash
python $HERMES_HOME/skills/devops/watchers/scripts/watch_github.py \
  --name hermes-issues --repo NousResearch/hermes-agent --scope issues
```

Poll an arbitrary JSON API:

```bash
python $HERMES_HOME/skills/devops/watchers/scripts/watch_http_json.py \
  --name api --url https://api.example.com/events \
  --id-field event_id --items-path data.events
```

## Wiring into cron

Ask the agent to schedule a cron job with a prompt like:

> Every 15 minutes, run `watch_rss.py --name hn --url https://news.ycombinator.com/rss`. If it prints anything, summarize the headlines and deliver them. If it prints nothing, stay silent.

The agent invokes the script via the terminal tool inside the cron job's agent loop; no changes to cron's built-in `--script` flag are needed.

## State files

Every watcher writes `$HERMES_HOME/watcher-state/<name>.json`. Inspect it with
`read_file` (e.g. `$HERMES_HOME/watcher-state/hn.json`).

Force a replay (next run treated as first poll):

```bash
rm $HERMES_HOME/watcher-state/hn.json
```

## Silent scheduled watch (no_agent cron)

For a recurring single-item check (a price/stock watch, a release watch) the least fragile shape is a
self-contained script plus a `no_agent` cron job: the script does the fetch, diff, file update and
report publish; empty stdout means nothing is sent.

1. Put the script at `$HERMES_HOME/scripts/<slug>.py`. Keep the script's snapshot inside the watch
   JSON (`watches/<slug>.json` -> `snapshot` + capped `history[]`) so baseline, state and the report
   share one file. The first run writes the snapshot and prints nothing; later runs compare against it.
2. Alert only on material change: availability strings flipping (`BackOrder`/`OutOfStock` -> `InStock`),
   or a price move above `max(€20, 1%)`. Compare exact availability strings, never booleans.
3. On a fetch failure, carry the previous snapshot values forward and record the error in the report —
   never treat a 403/captcha as "no change" or as `0`. Keep the comparison key names identical to the
   snapshot keys; renaming one silently stops that alert from firing on the next run.
4. Cron wiring: `cronjob_manage(action="create", schedule="0 9 * * *", timezone="Europe/Brussels",
   script="<slug>.py", no_agent=True, deliver="telegram", enabled_toolsets=[])`. In `no_agent` mode
   the prompt is ignored and stdout is delivered verbatim; empty stdout sends nothing at all. Test with
   `action="run"` and confirm `last_status: ok` without a delivery.
5. Verify delivery from the databases, not the async result text: a cron run's completion notice says
   "Delivery target: telegram (output was delivered there by the job itself)" even when nothing was
   sent. Check `cron/executions.db` -> `delivery_outcome` (`suppressed` when stdout was empty,
   `delivered` when a message went out), `cron/deliveries.db` for a row, and
   `cron/output/<job_id>/<timestamp>.md` (`Status: silent (empty output)`). A silent `no_agent` run
   with `delivery_outcome: suppressed` is a correct no-change run, not a failed delivery.
6. One-off Telegram test for a silent watch: put `"test_alert": true` in the watch JSON, make the
   script pop the flag and print a test message (carrying the normal status snapshot), then call
   `cronjob_manage(action="run", job_id=...)`. The flag is consumed, so the next scheduled run is silent
   again. Do not fake a price change in the snapshot to force an alert — that corrupts the history/report
   and produces a second reverse alert when the real value is restored.
7. An agent-mode cron job has no script: end its final response with the cron quiet marker `[SILENT]` to
   suppress delivery when nothing changed. `no_agent` scripts do not need it — empty stdout is the rule.
8. If the job also publishes an HTML page to the shared reports repo (`/opt/data/reports`): regenerate
   the page each run, upsert the row in `index.json` and rebuild `index.html` from it, then `git add`
   only those paths, commit and push. **Treat `git commit` exiting non-zero with `nothing to commit` /
   `working tree clean` as success** — a publish helper that returns an error for a no-op commit makes
   the watch emit a false "report publish failed" Telegram alert on same-minute reruns. GitHub Pages
   serves the new page 1–3 minutes after the push; verify the live URL after a short delay, not
   immediately (a 404 right after a successful push is normally deploy lag).
9. Removing a report entry from the site index: delete its object from `index.json` and regenerate
   `index.html` from that list — do not hand-edit only `index.html`; the next publisher rebuilds the
   page from `index.json` and the entry comes back. A watch script that upserts only its own row leaves
   other entries untouched, so the removal persists.

## Writing your own

All three scripts use the same template: load watermark, fetch, diff, save, emit. `scripts/_watermark.py` is the shared helper; import it to get atomic writes + bounded ID set + first-run baseline for free. See any of the three reference scripts for how little boilerplate it takes.

## Common Pitfalls

1. **Printing a "no new items" header every tick.** Callers rely on empty stdout = silent. If you print anything on an empty delta, you spam the channel. The shipped scripts handle this; custom scripts must too.
2. **Expecting the first run to emit items.** For an initial digest, fetch and summarize the current items separately. Keep the watcher's state intact so subsequent polls report only new items.
3. **Unbounded watermark growth.** The shared helper caps at 500 IDs. Raise it for high-churn feeds; lower it on constrained filesystems.
4. **Putting the state dir where the agent's sandbox can't write.** `$HERMES_HOME/watcher-state/` is always writable. Docker/Modal backends may not see arbitrary host paths.

