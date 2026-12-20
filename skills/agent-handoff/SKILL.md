---
name: agent-handoff
description: "Hand work to another agent via the kanban board."
version: 1.0.0
author: Chris van Aalst (Hermes Agent)
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [kanban, handoff, coordination, profiles, routing, james]
    category: devops
---

# Agent handoff

The six agents on this box do not call each other directly. Cross-agent work goes through
the **kanban board**: a durable SQLite task queue shared by every profile, where each task
is assigned to one profile and executed in its own workspace.

Use this skill when:

- Chris asks for work that belongs to another agent (route it, do not do it yourself);
- work needs two agents in sequence (Research answers, Forge builds) and one of them must
  wait for the other;
- something should happen later without you holding the thread (a build, a re-check).

Do **not** use `delegate_task` for this — its children are not profiles, they have no
tools of their own, no memory and no identity. Do not create a cron job to fake a handoff.
A kanban task is the only mechanism with a durable record and a real worker.

## Roster — assign by profile id, never by persona name

| Profile id | Persona | Takes |
|---|---|---|
| `assistant` | Ada | agenda, mail, calendar proposals, drafts |
| `coach` | Coach | training plans, health data, Strava/Apple Health |
| `developer` | Forge | code, projects, scripts, deploys |
| `research` | Research | verification, prices, sources, watchlists |
| `trip-planner` | Atlas | trips, flights, hotels, itineraries |

`default` (James) is the board's owner and does not usually take assigned tasks.
`hermes kanban assignees` lists what the board will accept; `hermes kanban boards list`
shows the current board.

## 1. Write the spec first

A task is only as good as its spec. Put it in a file (heredoc, `hw`-style) and pass
`--body-file` so newlines and flag-like lines survive quoting. Template:
`references/task-spec-template.md`. Minimum content:

- **Goal** — one sentence, the deliverable.
- **Context** — what is known, where the files are, what was already tried.
- **Constraints** — the hard limits that apply (never send mail, never book, no push without
  asking, which directory to work in).
- **Done when** — the verification the worker must show (a passing run, a cited price, a
  file path).
- **Report back** — what you need in the answer.

One task = one deliverable. If it needs two days of work or two agents, split it: two
tasks, linked with `--parent` if one depends on the other.

## 2. Create, then dispatch

```bash
hermes kanban create "Build the family-tree export script" \
  --assignee developer \
  --workspace dir:/opt/data/workspace/family-tree-app \
  --priority 2 \
  --body-file /opt/data/cache/scratch/handoff-spec.md \
  --json
```
- `--assignee` is a profile id (`developer`), not "Forge".
- `--workspace`: `dir:<path>` for an existing project directory, `worktree:<path>` for a
  git checkout, or omit for a scratch workspace (default `scratch`). Pick `dir:` whenever
  the work touches an existing project; scratch throws the work away.
- `--priority` higher = sooner. `--skill <name>` preloads a skill for the worker.
- `--json` gives you the task id to quote back to Chris.

Dispatch runs ready tasks now (otherwise the daemon picks them up on its next tick):

```bash
hermes kanban dispatch --dry-run     # see what would be spawned
hermes kanban dispatch               # spawn workers for ready tasks
```
Check the daemon is alive before relying on the schedule: `hermes kanban stats` /
`ps -ef | grep "kanban daemon"`.

## 3. Watch it, do not poll forever

```bash
hermes kanban list --assignee developer            # their queue
hermes kanban list --status ready                  # waiting for a dispatch
hermes kanban show <task-id>                       # status, comments, events
hermes kanban tail <task-id>                       # follow progress
```
A task that stays `ready` after a dispatch pass means the dispatcher is not running (or
`--max` was hit); a task that stays `running` past `--max-runtime` will be reaped and
retried; two consecutive non-success attempts auto-block it (`--failure-limit 2`).

## 4. Talk on the task, close it properly

- Comment instead of re-creating: `hermes kanban comment <id> "context Chris added: …"`.
- Blocked on a decision: `hermes kanban block <id> "waiting on Chris: budget?"` — never
  guess and carry on.
- Reassign or re-prioritise: `hermes kanban reassign <id> developer`, `hermes kanban assign <id> research`.
- When the work is done the worker completes it. If you must close one yourself:
  `hermes kanban complete <id> --result "what happened" --summary "one line"`.
- Archive finished tasks so the board stays readable: `hermes kanban archive <id>`.

## 4b. Unblocking a `needs_input` worker

A worker that finishes its part but lacks one external thing ends `blocked`
(`kind: needs_input`, the full report is a comment; `hermes kanban show <id>` prints the
reason and how long it has sat). Plain `ls` shows only `blocked`, so a finished-but-blocked
task reads like nothing happened — sweep `hermes kanban ls` for `blocked` before telling
Chris there is no open work.

Resolve it by supplying what the worker asked for, then record it and close:

```bash
hermes kanban comment <id> --author default "Unblocked: <what was done, with handles>"
hermes kanban complete <id> --result "<what was done, where it landed>" --summary "<one line>"
```

- `complete` refuses a task with no evidence: `cannot complete <id>: completion blocked:
  t_… has no result or summary evidence`. A comment alone does not count — pass `--result`.
- Swallow neither half: verify the unblocked artifact yourself (push refs, tests, live
  endpoint) before completing, and say what you verified.
- Do not re-dispatch the worker cold for something you can supply; and if the missing
  input is one only Chris can give, hand him the single concrete step and leave it blocked.
- Common case — "repo has no git remote, branch committed but cannot push": see
  `references/unblocking-needs-input.md`.

## 5. Report to Chris

One line: what was handed to whom, the task id, and where it stands. Example:

> Handed to Forge: kanban `t_ab12cd` — family-tree export script, workspace
> `/opt/data/workspace/family-tree-app`. Dispatched; it will report on the task.

Do not re-run the work yourself while the task is open, and do not silently "fix" another
agent's task — comment on it or tell Chris.

## Pitfalls

- **`--body` vs `--body-file`**: inline `--body` breaks on shell quoting; always use a file
  for anything longer than a line.
- **Wrong assignee**: `--assignee Forge` is not a profile; the board rejects or misroutes
  it. Use the profile id.
- **Scratch workspace**: an omitted `--workspace` means `scratch` — a finished task whose
  work lived only there is gone. Use `dir:` for anything that must persist.
- **Creating a task is not doing it**: until `hermes kanban dispatch` runs (or the daemon
  ticks), the task sits in `ready`. Say "queued" honestly.
- **Never create a task for something a cron job already does** (vault consolidation,
  briefs) — those are scheduled in the owning profile; duplicating them double-runs.
- **Profiles need descriptions** (`hermes profile describe <p> --text "..."`) for the
  orchestrator to route well; they are set for all six — do not clear them.
