---
name: vault-health
description: "Audit the shared Obsidian vault for drift."
version: 1.0.0
author: Chris van Aalst (Hermes Agent)
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [obsidian, vault, health, audit, git, memory, james]
    category: note-taking
---

# Vault health

Read-only audit of `/opt/data/obsidian-vault` — the shared memory vault. Answers "is the
vault in a fit state to trust?" in one command, with exit code.

Run it when:

- the Sunday ops review asks for vault state, or Chris asks "is the vault healthy / in sync";
- before relying on `memory/index.md` for an answer (a stale index means wrong pointers);
- after a consolidation run (did it leave drift? did it push?);
- after any vault write from any agent (did the working tree get left dirty?).

## Run

```bash
python3 ${HERMES_HOME}/skills/vault-health/scripts/vault_health.py
python3 ${HERMES_HOME}/skills/vault-health/scripts/vault_health.py --json
python3 ${HERMES_HOME}/skills/vault-health/scripts/vault_health.py --fetch   # git fetch first
python3 ${HERMES_HOME}/skills/vault-health/scripts/vault_health.py --vault /path/to/vault
```

The script is stdlib-only and resolves the vault from `--vault`, else
`$OBSIDIAN_VAULT_PATH`, else `/opt/data/obsidian-vault`.

## What it checks

| Check | Meaning when it fires |
|---|---|
| `DEAD` (index link, no file) | `memory/index.md` or a sub-index (`memory/*/index.md`, e.g. `memory/sports-health/index.md`) links `[[x]]` but `memory/x.md` is gone — fix the index entry or restore the note |
| `UNINDEXED` (file, no link) | a note exists that no index file mentions — it will never be found by an agent reading the index (the checker pools `memory/index.md` + every `*/index.md` sub-index) |
| `BROKEN` wikilinks inside notes | a note links `[[y]]` and no such note exists — usually a renamed note |
| inbox backlog | notes older than `--stale-days` (default 3) in `inbox/{claude,hermes,kilo}` — consolidation is not keeping up |
| `dirty_files` | uncommitted changes in the vault working tree — an agent wrote and did not commit |
| `ahead` / `behind` | local branch diverged from `origin/main` — push or pull before anyone else reads |
| `last consolidation` | most recent commit whose message contains `consolidat`, with its age |

Exit codes: **0** healthy, **1** drift/backlog found, **2** vault or index missing.

## What to do about findings

- **DEAD / BROKEN** — the index and the links belong to the `consolidate-vault` skill,
  not to this one. Report the finding; the fix happens in the daily consolidation (or run
  `consolidate-vault` deliberately).
- **UNINDEXED** — same: consolidation adds the index line. Never hand-edit `memory/` from
  a normal session (vault AGENTS.md: memory is read-only outside consolidation).
- **Inbox backlog** — check `hermes cron list` for the 08:00 Daily vault consolidation
  run (job `75ba00493db4`, default profile); read its last output in
  `cron/output/75ba00493db4/`. If it is failing, fix the job; if the run is fine and the
  inboxes stay non-empty, the notes are unmergeable (read the run output for the reason).
- **dirty working tree** — inspect with `git -C /opt/data/obsidian-vault status`; an
  interrupted session left edits. Do not `git checkout --` anything (could be someone's
  note); report what is dirty and ask.
- **ahead / behind** — `git -C /opt/data/obsidian-vault pull --rebase` when behind and
  clean; when ahead and behind, stop and report — someone edited on two machines.

## Rules

- Read-only: the script never writes to the vault, the index or git. Do not add write
  behaviour to it.
- Do not run `git pull`, `commit` or `push` from inside this skill as a side effect of a
  check. If a pull is needed, run it explicitly (see the vault AGENTS.md order: pull
  first, commit, pull --rebase --autostash, push).
- Report facts: counts, file names, the command output. "Vault is healthy" is a claim —
  back it with the script's last line and exit code.

## Report shape

```
Vault: 376 notes, index matches (376 links) · git 0 ahead / 0 behind, tree clean
Last consolidation: 2026-12-14 07:01 · inbox empty
→ healthy
```
or, when not healthy, the one-line verdict plus each problem from the `problems:` list,
and for each the next action above.
