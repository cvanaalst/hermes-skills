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
   To keep the index readable while satisfying the checker, group bulky families on one line per year (`- Health 2026 (12 months): [[…-01]] [[…-02]] …`) instead of one line per note.
6. **Commit, then rebase, then push — in that order.**
   ```
   git -C <vault> status --porcelain        # empty → nothing to do, stop here
   git -C <vault> add -A
   git -C <vault> commit -m "chore(memory): consolidate and reconcile vault"
   git -C <vault> pull --rebase --autostash
   git -C <vault> push
   ```
7. **Verify locally, then prove the push landed.** `git -C <vault> status --porcelain` (clean), `git -C <vault> log --oneline -1`, then `git -C <vault> fetch -q origin && git -C <vault> rev-parse HEAD origin/<branch>` — equal shas are the only proof. A commit can succeed locally while the push fails (missing git identity, expired deploy key, rejected ref) and the local log looks identical either way. If the push was rejected, pull --rebase --autostash again and retry once before reporting failure.

## Splitting a growing section into a folder sub-index

When a section of `memory/index.md` grows past a screenful or two (Sports & Health reached ~210 lines of a 280-line file), move it to `memory/<folder>/index.md` instead of thinning summaries:

1. **Classify, do not rewrite.** Bucket the section's bullet lines by link target (`sports-health/labs/…` → Labs, year/month/hub → Activity log, `exercises-*` → Exercises, `tyrun-*` → Races & standards, `health-*` → Health & recovery, `plan-*` → Weekly plans) and carry each summary line verbatim into the sub-index.
2. **Master index keeps one pointer line:** `- [[sports-health/index]] — Sports & Health sub-index: …`. The sub-index is itself a note, so it must stay linked from the master index; the master no longer lists its children.
3. **Teach the checkers that `*/index.md` is an index file.** `check-index.sh` and `vault_health.py` pool the wikilinks of every `index.md` under `memory/` and count a sub-index as a linked note. Two traps bite the moment you do:
   - `find . -name '*.md' ! -name 'index.md'` also drops the sub-index from the "files" list (the name matches at any depth), so the pointer link `[[sports-health/index]]` is reported DEAD — exclude only the root index (`! -path './index.md'`, or `p != mem / 'index.md'` in Python).
   - a wikilink back to `[[index]]` inside the sub-index is DEAD too, because the root index is not in the note set — write that backlink as plain text (`memory/index.md`) instead.
4. **Repoint the writers.** Any skill or AGENTS.md line that says "add a line to `## Sports & Health` in `memory/index.md`" (labs, Strava log, weekly plans, races) must name the sub-index and its section instead — grep `memory/index.md` across the profile skills and the vault's own AGENTS.md, don't assume the consolidation skill is the only place.
5. **Verify before committing:** `bash <skill_dir>/scripts/check-index.sh <vault>` prints `index is current` and `vault_health.py` prints `vault is healthy`.

**The vault's AGENTS.md is a protected agent-instruction file.** Editing it raises an approval prompt; a prompt that times out is NOT consent — do not retry the same edit through a terminal heredoc, and do not treat it as done. Do the rest of the split first, then state the exact pending AGENTS.md line to the user and apply it once they approve.

**macOS portability:** keep `check-index.sh` sed expressions free of `#` delimiters (`s/|.*$//`, not `s#|.*$##`) — BSD sed rejects an empty pattern/odd delimiter with `bad flag in substitute command`. On a case-insensitive Mac volume the vault folder on disk may be `memory/Sports-Health/` while git stores `memory/sports-health/`; rename it to lowercase (two-step `mv` via a temp name) so `find` output matches the wikilinks.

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
- The regenerated CSVs also change formatting without changing data: `strava-all.csv` masks the id column to `708****9836` and empties `description`/`calories`, and `health-daily.csv` rounds `rhr` from `59.0` to `59` on 3,308 rows. Keep the current file's id/description/precision and take only the new rows and the genuinely revised values (in the latest run: one updated row plus six appended days). After any patch to a CSV row, re-parse both CSVs with `csv.reader` and check every row has the header's field count — a fuzzy `patch` on a row with several empty fields once ate one comma of a neighbouring row.
- Do not "fix" a note by applying a whole inbox block verbatim; empty headings in an inbox block are usually a sloppy editor, not a decision to delete facts.
- Wikilinks in the index files (`memory/index.md`, and sub-indexes such as `memory/sports-health/index.md`) are memory-relative paths without `.md` (`[[projects/hermes-v1-rebuild]]`), not bare titles.
- Never touch `.obsidian/`, `attachments/`, another agent's unprocessed inbox notes, or the Mnemosyne store.
- Inbox filenames are UTC (`YYYY-MM-DD-HHMM-slug.md`) but frontmatter `date` is the local date; use in-file dates for ordering.

## Report

Final response states: commit hash (or that nothing changed), which notes were merged into which memory files, conflicts/ambiguities needing the user's decision, and any dead wikilinks found or fixed. Back the index claim with the `check-index.sh` counts. If inboxes are empty and the index is current, say exactly that and change nothing.
