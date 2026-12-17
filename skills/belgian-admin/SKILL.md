---
name: belgian-admin
description: "Track Belgian admin deadlines and document expiries."
version: 1.0.0
author: Chris van Aalst (Hermes Agent)
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [admin, belgium, deadlines, documents, reminders, ada]
    category: productivity
---

# Belgian admin

Ada's deadline book: the recurring Belgian obligations and personal document expiries
that nobody remembers until they are late — tax return, insurance renewals, mutualité
paperwork, vehicle inspection, ID/passport/driving-licence expiry.

The dates live in a small JSON store, not in memory: `$HERMES_HOME/data/admin/deadlines.json`
(assistant profile). The script is the only writer.

```bash
S="${HERMES_HOME}/skills/belgian-admin/scripts/admin_due.py"
python3 $S list [--days 90] [--json]              # what is due in the window
python3 $S add --name "Tax return 2026" --due 2027-06-30 --recur yearly \
    --category tax --note "aanslagjaar 2026, online" --source "tax-on-web letter 2027-04"
python3 $S done --id tax-return-2026              # recurring items roll to the next date
python3 $S remove --id <id>
```

## When to use

- Chris mentions a letter, a deadline, a renewal, an inspection or a document that expires.
- A weekly or monthly check asks "anything coming up in the next 60 days".
- He asks "when is my X due / does my passport still cover the trip".

## Rules

- **Never invent a date.** A date enters the store only from a document, an official page
  read at that moment, or what Chris says — and the `--source` field records which. If the
  date is unknown, add nothing and say what you need (the letter, the card, the site).
- **Typical patterns are not deadlines.** See `references/obligations-be.md` for what
  exists and where its date comes from. Belgium changes them (tax deadline moves between
  June and July, inspection interval depends on the car's age); quote only what a source
  says today.
- **One line per obligation**, `--recur yearly` for anything that repeats on a fixed day
  and rolls itself on `done`. A one-off (`--recur none`) stays visible until removed.
- Check the store before answering a "when is …" question — do not answer from the
  conversation or from memory slots.
- Adding to this store is bookkeeping, not a calendar change. Putting a deadline in the
  Apple calendar is a calendar write: propose the slot, wait for his yes (§ Ada's rules).
- Personal data stays in the store and the vault; do not paste ID numbers or policy
  numbers into chat or into the vault note. Record *what* and *when*, not the number.

## Report shape

```
Due in the next 60 days
  2027-01-15  in 29d   Autoverzekering <policy> renewal  [yearly]  source: policy 2026
  2027-02-01  in 46d   Belgische eID <name> expires      [none]    source: card
1 overdue
  2026-12-01  OVERDUE  Doktersattest mutualité ...
```
If the window is empty: `nothing due in the next 60 days` — and say when the store was
last changed, so an empty answer is distinguishable from a stale store.
