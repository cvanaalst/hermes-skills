---
name: trip-archive
description: "Write the post-trip archive note from the trip workspace."
version: 1.0.0
author: Chris van Aalst (Hermes Agent)
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [travel, archive, vault, debrief, atlas]
    category: travel
---

# Trip archive

The trip workspace (`/opt/data/workspace/<slug>/`) is a live plan. When the trip is over
it becomes evidence: one archive note in the vault — what worked, what to avoid, actual
spend, addresses worth keeping, and the prefs that should shape the next trip. Without
this, a finished trip lives in session history and nothing is learned.

```bash
S="${HERMES_HOME}/skills/trip-archive/scripts/build_archive.py"
python3 $S --trip /opt/data/workspace/<slug> --slug <slug> \
           --destination "Stockholm" --start 2027-02-14 --end 2027-02-21
# skeleton goes to <vault>/inbox/hermes/YYYY-MM-DD-HHMM-<slug>-archive.md
# dry run to stdout:
python3 $S --trip /opt/data/workspace/<slug> --slug <slug> --stdout
```

The script fills the mechanical parts — frontmatter, dates, the budget table from
`budget.md`, the list of source files — and leaves four `TODO` sections for the parts
that need judgement: what worked, what to avoid, addresses worth keeping, preferences.

## When to use

- Chris says the trip is done, or asks to "close", "archive" or "debrief" a trip.
- The Monday after the return date of a booked trip (check the archive exists).

## Procedure

1. **Run the script** to write the skeleton into `inbox/hermes/`.
2. **Ask the judgement questions — once, together, max four**: what would you do again,
   what would you skip, which address do you want back, what should I remember for the
   next trip. One message, not a drip. If he answers in chat, put his words in, lightly
   edited; do not invent praise or blame.
3. **Spend: use the numbers in the files.** `budget.md` is the budget and `prices.md` is
   what was checked; if he told you what he actually paid, add it beside the budget line
   as "actual X". Never estimate actual spend.
4. **Preferences go to memory too** — `mnemosyne_remember` for stable facts (airline he
   avoids, seat/room preference, hotel type). The archive note is the narrative; memory is
   the lookup.
5. **Commit and push** per the vault AGENTS.md: `git add inbox/hermes/ && git commit -m
   "chore(hermes): add inbox note" && git push`. The daily consolidation promotes it into
   `memory/trips/`; do not write `memory/` yourself.
6. **Tidy the workspace**: leave the files (they are the evidence), but note in the chat
   which folder it is. Do not delete anything.
7. **Retire the watch**: if a `fare-watch` watch exists for this trip, `retire` it with
   the price paid.

## Rules

- Dates and destination come from the workspace files, not from memory of the
  conversation.
- The note never contains booking references, card data or personal ID numbers —
  addresses and names only.
- One archive per trip (`project: <slug>-archive`). If an archive already exists in the
  inbox or in `memory/trips/`, update it there rather than creating a second.
- Dutch or English, matching the note language Chris used for that trip.
