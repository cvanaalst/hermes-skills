---
name: hyrox-block
description: "Plot a race block: phases, weekly load, key sessions."
version: 1.0.0
author: Chris van Aalst (Hermes Agent)
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [coach, hyrox, training, periodisation, race, block]
    category: health
---

# Race block (Hyrox / endurance)

`weekly-plan` plans **one week**. This skill plots the **block** between today and a dated
race: which phases the weeks fall in, what load factor each week is allowed, and which
single key session carries it. The two work together — the block sets the frame, the
weekly plan fills it with real sessions from Strava and the health store.

```bash
S="${HERMES_HOME}/skills/hyrox-block/scripts/block_plan.py"
python3 $S --race 2027-05-16 --title "Hyrox Antwerp"
python3 $S --race 2027-05-16 --today 2027-01-05 --out /tmp/block.md
```

## When to use

- Chris names a race with a date ("Hyrox in May", "the half in March") and wants to know
  how to get there — not what to do tomorrow.
- A weekly plan needs to know which phase it is in and the week's load ceiling.
- Chris asks "how many weeks out am I / when does the taper start".

Not for: writing one week (that is `weekly-plan`), or the race's movement standards
(those belong in the vault as `memory/sports-health/<race>-standards.md` first —
see weekly-plan's "Race blocks" rules).

## What the script decides

| Weeks to race | Phases |
|---|---|
| 1 | race |
| 2 | taper, race |
| 3–4 | peak × (n−2), taper, race |
| 5–7 | build × (n−3), peak, taper, race |
| 8–12 | build × (n−4), peak × 2, taper, race |
| 13+ | base × (n−8), build × 4, peak × 2, taper, race |

Load factor = multiplier on the 4-week mean weekly suffer score (the weekly-plan rule):
Base 1.00, Build 1.10, Peak 1.15, Taper 0.60, Race week 0.35; every 4th Base/Build week
is a deload at 0.80. Key session per phase: long Z2 row + station circuit (Base);
race-pace station circuit + threshold row (Build); race simulation (Peak); one short
sharpener then rest (Taper).

## Rules

- **The coach's schedule still wins.** If a coach-set session conflicts with a block week,
  the block bends around the coach, not the reverse — say so in the note.
- **Gates override the factor.** Resting HR +3/+5 bpm, HRV −10/−20 %, sleep <6 h, load
  ratio 7d/28d >1.35 watch / >1.6 alert: when one fires, the week drops to a deload even
  if the block says Build or Peak. Name the rule that fired.
- **Never plan the race week hard.** Race week is sharpening and rest only.
- **Rowing is easy (Z2), CrossFit carries intensity**, never the day after the longest
  session, no hard sessions on consecutive days.
- **Confirmed race details before the block is published**: date, division (Scaled/Open/
  Pro), course order and station weights from the standards note in the vault. If the
  date is a guess, say "assuming <date>" and do not write the block into the vault.
- Publish only through the inbox-note path (as `weekly-plan` does): the block note goes to
  `inbox/hermes/`, never straight into `memory/`.

## Report shape

One line with the runway and phase split ("12 weeks: build 8 · peak 2 · taper → race,
deload weeks 4 and 8"), the table, and the one sentence on what the first week's ceiling
is. Do not narrate every row.
