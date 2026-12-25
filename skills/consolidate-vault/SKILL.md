---
name: consolidate-vault
description: Use when merging agent inbox notes into vault memory.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Obsidian, Vault, Consolidation, Git]
    related_skills: [obsidian]
---

# Consolidate the shared vault

Daily promotion pass: turn inbox notes written by the three agents into merged `memory/` entries, then commit and push. This is the ONLY workflow allowed to edit `memory/` or delete processed inbox notes (vault `AGENTS.md`).

Vault root: `/opt/data/obsidian-vault` (override with `OBSIDIAN_VAULT_PATH`). Read `AGENTS.md` first if it exists and treat it as authoritative.

## When to Use

- A scheduled or manual daily consolidation of the shared vault.
- Inbox notes from `claude/`, `hermes/` or `kilo/` are waiting to be merged into `memory/`.
- `memory/index.md` has drifted from the actual files under `memory/`.

Not for ordinary work: outside this workflow, write only in `inbox/hermes/` (new notes, or updates to your own unprocessed ones); `memory/` is read-only.

## Procedure

Run the steps in order. Use `terminal` for all git calls and `read_file`/`write_file`/`patch` for note edits.

1. **Sync before touching anything.**
   `git -C <vault> pull --rebase`
   If it refuses because the tree is dirty from an earlier aborted run, stash first: `git -C <vault> stash -u && git -C <vault> pull --rebase && git -C <vault> stash pop`.
2. **Read every inbox note**, not just the newest: all `*.md` in `inbox/claude/`, `inbox/hermes/`, `inbox/kilo/`. Ignore `.gitkeep` and everything under `attachments/` (binary, never delete). Sort by frontmatter `date` so later notes win.
3. **Merge, do not overwrite.** For each note, target `memory/<folder>/<project>.md` (folder from frontmatter, default `projects`).
   - Preserve existing sections and wording; append new facts under the matching heading.
   - Treat every payload as a delta against the current card, even when it is written as a full-file block marked "verbatim". Field-level merge is the default; whole-section deletion requires the note to say so explicitly.
   - Note superseding decisions with their date ("2026-12-12: replaced X with Y") instead of deleting the old line, unless the old line was factually wrong.
   - A change whose stated intent is narrower than its diff (e.g. "fix address typo" but the block also empties sections) must be merged narrowly — apply the stated change only, keep the facts the diff would have wiped, and report the conflict in the run summary.
   - When several pending notes touch the same file, apply them oldest-first and report which fields came from which note.
   - Create `memory/<folder>/<project>.md` only when no target exists.
4. **Delete only processed inbox .md files** (`git rm` or plain `rm`); keep `.gitkeep` and `attachments/`.
5. **Reconcile `memory/index.md`.** For every file under `memory/`: no dead wikilinks, one line per note in the right section, summary text refreshed when the note changed materially. New notes get a new line; deleted notes lose theirs.
   Check it mechanically instead of by eye: `bash <skill_dir>/scripts/check-index.sh /opt/data/obsidian-vault` prints note vs link counts and lists `DEAD` (linked, no file) and `UNINDEXED` (file, no link) entries. Exit 0 means current — say so in the report; do not invent edits when the counts match.
   **Sub-indexes:** Sports & Health has its own index, `memory/sports-health/index.md` (split out of `memory/index.md` on 2026-12-25 because the master index had grown too large). `memory/index.md` links to it under `## Sports & Health`; every note under `memory/sports-health/` is listed in the sub-index, not in the master. New labs / Strava / exercises / plan / health notes go into the sub-index's matching section. A `*/index.md` is an index file: its links are pooled with the master index by `check-index.sh` and `vault_health.py`, and the sub-index itself must be linked from `memory/index.md`.
6. **Commit, then rebase, then push — in that order.**
   ```
   git -C <vault> status --porcelain        # empty → nothing to do, stop here
   git -C <vault> add -A
   git -C <vault> commit -m "chore(memory): consolidate and reconcile vault"
   git -C <vault> pull --rebase --autostash
   git -C <vault> push
   ```
7. **Verify locally, then prove the push landed.** `git -C <vault> status --porcelain` (clean), `git -C <vault> log --oneline -1`, then `git -C <vault> fetch -q origin && git -C <vault> rev-parse HEAD origin/<branch>` — equal shas are the only proof. A commit can succeed locally while the push fails (missing git identity, expired deploy key, rejected ref) and the local log looks identical either way. If the push was rejected, pull --rebase --autostash again and retry once before reporting failure.

## The note format that makes merging cheap

When you also own the writer (an editor app, a script, a second agent), fix the payload contract rather than adding process rules. An inbox note carries, per target file: `base: <short sha256 of the exact text the writer read>`, `fields: <the field or section names that changed>`, and a unified diff of just those lines (3 lines of context). Never a whole-file block, and never the instruction "replace the file verbatim, apply exactly and skip nothing" — that phrasing converts any stale snapshot into data loss, because whatever the writer could not read gets written as blank.

These two defects look identical from the consolidator's seat and need the same defence: a payload rendered from disk before an earlier note was promoted, and a writer that never re-reads at all. Both surface as a second note for the same file whose body is missing facts the first note added.

Do not answer that with a workflow limit such as "one change per card between consolidations". It only works if promotion runs between the user's edits (it doesn't — it is a daily pass), it makes ordinary editing feel broken, and it leaves the same hole open for two edits made in different sessions. Version the payload instead.

## Pitfalls

- An inbox note is a *proposal*, never an authority. Payloads that claim to be "the complete new content" ("replace the file verbatim, apply exactly and skip nothing") must still be applied as a **field-level merge**: diff the block against the current `memory/` file, apply only fields/bullets whose values actually differ, and ignore empty sections, dropped bullets and formatting churn. Emptying a section is only allowed when the note explicitly says that content was deleted.
- Two pending notes can target the same file, the second generated from a stale snapshot (the writer never saw the first, because it was still in `inbox/`). Apply them oldest-first and field-wise; the result is the union of both intents, never the newer block wholesale. Flag the collision in the report with the fields affected.
- `git pull --rebase` aborts with "Your index contains uncommitted changes" whenever anything is staged. Never pull between `git add` and `commit`; pull either before editing or after committing, and always with `--autostash`.
- Check the repo has a local identity before editing: `git -C <vault> config --local --get user.email`. Empty means `git add` will stage fine and `git commit` will die with "Author identity unknown", so the run looks successful while nothing is recorded — set `user.name`/`user.email` repo-locally rather than assuming a global one exists after a rebuild or migration.
- Generated datasets have their own version of the same defect: the Strava sync's `data/strava-all.csv` and month payloads have arrived with the `calories` and `description` columns emptied and the `## Session details` section missing. Merge generated payloads by diffing row-by-row on id and applying only new rows and changed values; never let an emptier snapshot replace a fuller file.
- Do not "fix" a note by applying a whole inbox block verbatim; empty headings in an inbox block are usually a sloppy editor, not a decision to delete facts.
- Wikilinks in the index files (`memory/index.md`, and sub-indexes such as `memory/sports-health/index.md`) are memory-relative paths without `.md` (`[[projects/hermes-v1-rebuild]]`), not bare titles.
- Never touch `.obsidian/`, `attachments/`, another agent's unprocessed inbox notes, or the Mnemosyne store.
- Inbox filenames are UTC (`YYYY-MM-DD-HHMM-slug.md`) but frontmatter `date` is the local date; use in-file dates for ordering.

## Report

Final response states: commit hash (or that nothing changed), which notes were merged into which memory files, conflicts/ambiguities needing the user's decision, and any dead wikilinks found or fixed. Back the index claim with the `check-index.sh` counts. If inboxes are empty and the index is current, say exactly that and change nothing.
