---
name: weekly-plan
description: "Use when writing Chris's weekly training plan note."
version: 1.0.0
metadata: { "hermes": { "tags": ["coach", "training", "plan", "vault"] } }
---

# Weekly training plan

Builds one `plan-YYYY-Www.md` note for the coming ISO week from three inputs: what
Chris actually trained (Strava store), how his body responded (Apple Health store),
and his long-run weekly pattern. It proposes over the coach's schedule, never
replaces it.

```
S="$HERMES_HOME/skills/weekly-plan/scripts/plan_week.py"
$PY $S plan [--date YYYY-MM-DD] [--out DIR]   # render one week into DIR
$PY $S publish --out DIR                      # wrap as an inbox note
```

## When to Use

- The weekly plan note needs writing or refreshing (`plan-YYYY-Www.md`), including from the Sunday 18:00 job.
- Chris asks for the coming week, or why a session moved.
- A dated race is on the calendar and the generic weekly pattern has to bend around it.
- Pacing or total-time questions for a race: see `references/race-time-model.md` and `templates/race_simulator_builder.py`.

## Publishing into the vault

Never write `memory/` directly. `publish` renders `plan-YYYY-Www.md` into an inbox note carrying `## Proposed content for memory/sports-health/<file>`; commit `inbox/hermes/` only, apply with the coach-profile `apply_proposed_notes.py`, then add one line to the `## Weekly plans` block of `memory/sports-health/index.md` (the Sports & Health sub-index, not `memory/index.md`) — without it the index check reports the note as UNINDEXED. One note per ISO week means a missed week stays a visible gap instead of being silently overwritten.

## Race blocks

- **Store the standards before planning against them.** A race's movement standards go into the vault as `memory/sports-health/<race>-standards.md` (inbox note → applier), with the course order, every station's target for his division, the penalty list, and one line under `## Races & standards` in `memory/sports-health/index.md`. A weblink is not a plan input: the weights and rep counts have to be quotable offline months later. Record the event, division and key loads in memory too.
- **Check the division, not just the race.** Published standards are usually split by division (Scaled/Open/Pro) and often carry no age-group variant even when he enters a masters category. Use the division he actually entered, and say in the note that it is worth confirming at check-in rather than silently assuming.
- **Scan his own history for each station before prescribing.** Run `movement "<station keyword>" [--sessions]` against the exercise log for every station and report sessions, reps and the weights he has actually handled. That turns "you're strong at the sled" into cited evidence and names the real gap (for a machine-and-strength course it was running volume, not the stations).
- **A dated race overrides the pattern.** When Chris has one, the week is built around it: keep the inferred sessions, swap one for a race-specific session, and taper the final week. State the weeks-to-race in the note's context so a later reader knows why the block looks different.
- **Weight race work by the reference result, not by how hard a station feels.** On the TYRUN course three stations carried 42 % of the clock (devil press, sandbag over yoke, weighted step-ups) while the four machines together were under 30 %; a plan that spreads effort evenly across stations trains the wrong half of the race.
- **Arm the plan with measurable targets**: race weights, rep counts and machine distances come from the standards note in the vault, never from memory of the website.

- **Target load = 4-week mean weekly suffer score × factor**, where the factor is 0.80 with an ALERT flag, 0.95 with WATCH, 1.05 otherwise. Recovery signals set volume, not ambition.
- **Session count and weekdays come from real sessions** (modal weekdays per sport), so the plan lands on the days Chris already trains instead of an invented schedule. Compute the count from an 8-week window but **cross-check it against the 26-week mean and the current year**: an illness layoff or a deload inside the 8 weeks drags `round(sessions / 8)` down and silently proposes a lighter week than he actually lives (3 CrossFit + 1 row against a 4–5 + 1–2 habit). When the two disagree, use the longer-window figure and say in the note that the last 8 weeks were depressed.
- **No hard session on consecutive days**, and never the day after the longest session.
- **Run the plan script with `--clean` on a schedule.** `publish` globs `plan-*.md` out of the staging dir, so a file left from the previous week gets re-published as if it were this week's — `--clean` deletes stale plans first (the health renderer has the same flag, and a cron prompt that says `rm -rf` is rejected by the scheduler's guard).
- **Rowing is always easy** (Z2, HR ceiling from recent easy rows); CrossFit carries the intensity.
- The note states what would change it (HRV/RHR/sleep thresholds), so a bad week is visible without re-deriving the plan.

## Rules

- The coach's schedule wins. If Chris supplies it, the plan must be expressed as changes to that schedule, not as a replacement.
- **Say when the schedule is inferred.** With no coach schedule on file the note carries one sentence naming that the days and session count come from his last 8 weeks — otherwise the proposal looks authoritative and gets followed blindly.
- No medical claims: flags are numbers leaving a band, nothing more.
- One note per ISO week (`project: plan-YYYY-Www`) so weeks never overwrite each other.
- Every numeric claim in the note must be reproducible from the stores: load from `activities.jsonl`, recovery from the health store. If a number cannot be traced, drop it rather than estimating.
