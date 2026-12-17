---
name: static-report-publishing
description: Use when publishing or verifying a generated static report.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [publishing, github-pages, git, cron, verification]
    related_skills: [product-price-monitor, hermes-agent]
---

# Static report publishing

A build script (often a `no_agent` cron job) renders HTML reports into a git repo that a static host serves, plus a hub page that lists them with dates. This skill is the pipeline and the proof that the pipeline worked.

## When to Use

- A scheduled or manual build writes pages into a git-backed site and pushes it.
- The user says a report or the hub page is "not updated" / shows an old date.
- You are about to tell the user a publish is live.

## Pipeline, in this order

1. **Render into the site dir and update the hub index in the same run** — the machine-readable list (e.g. `index.json`) and the rendered hub (`index.html`) both, so the hub date and the page content can never disagree.
2. **Publish:**
   ```
   git -C <site> add -A
   git -C <site> commit -m "<report>: <when>"
   git -C <site> pull --rebase --autostash
   git -C <site> push
   ```
3. **Prove the remote moved, not just the local log:**
   `git -C <site> fetch -q origin && git -C <site> rev-parse HEAD origin/main` — equal shas are the only proof. Then fetch the public URL with a cache-buster (`?x=$(date +%s)`) and assert a marker you control: a count, a build stamp, a project total.
4. **Only then say it is live**, naming which layer you checked (remote ref / public URL / the user's browser).

`scripts/verify_publish.py <site-repo> <public-url> <marker>` does steps 3 in one command and prints one PASS/FAIL line per layer.

## Pitfalls

- **A repo with no local git identity fails at commit, not at add.** `git add -A` stages everything, `git commit` dies with `Author identity unknown`, `git push` then re-pushes the previous HEAD — the site keeps serving the old build and nothing looks broken. Before publishing into a repo you did not create, check `git -C <site> config --local --get user.email` and set `user.name`/`user.email` repo-locally if empty.
- **Never trust a script's own "pushed:" line.** `os.system(...)` or `subprocess.run(...)` without a return-code check exits 0 and prints success regardless of what git did; the job then reports ok. Make the script propagate the failing command's rc and exit non-zero.
- **Keep the human line clean.** Cron delivers the script's stdout, so stdout carries the summary (count + URL) only; push the git chatter to stderr or append it to a log file.
- **Status is not effect.** A `no_agent` cron job's `ok` is its script's exit code. "The job ran" and "the page is live" are separate claims; check the artifact before repeating either.
- **Hub shows an old date while the report page is fresh (or vice versa) = one failed publish, not two bugs.** Both are written by the same run, so if they disagree, the last run never committed. When several build scripts share one hub, each run rewrites the whole hub from the shared `index.json`, so a single failure leaves exactly that one row stale while the others keep moving — check every row's date, not just the report the user complained about, and diff the hub's rows against `git log` for each page.
- **Stale view separates into two layers.** Server: fetch with a cache-buster and compare content. Client: a `cache-control: no-store` HTML shell with content-hashed assets means the browser cache cannot be the culprit for the shell — but an iOS home-screen icon keeps its own copy and will not refresh on its own, so version its URL (`…/index.html?v=<stamp>`) or tell the user to clear it. Static hosts also lag a deploy by roughly 30–60 s; re-check before declaring failure.
- **Don't fix a publish by re-running only the failing half.** Re-run the build, so page and hub index are written from the same data and timestamp.

## Report to the user

Commit sha, whether `HEAD == origin/<branch>`, the marker you read from the public URL, and — if they still see an old page — which layer that points at (host cache, browser cache, home-screen icon) and the one action that resolves it.
