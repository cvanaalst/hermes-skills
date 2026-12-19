---
name: trip-tracker
description: "Track all trips: register, status, gaps, deadlines."
version: 1.0.0
author: Atlas (trip-planner profile)
license: MIT
metadata:
  hermes:
    tags: [travel, trips, register, status, deadlines, atlas]
    related_skills: [trip-planning, trip-archive, fare-watch]
---

# Trip tracker

`trip-planning` builds one trip; this keeps **all** trips visible at once: which exist, what state each is in, which folder and vault note belong to it, what is missing, and which booking deadline is next. Without it a trip can lose its workspace folder (Stockholm did), two folders can disagree, or a city-tour booking window can pass unnoticed.

## When to use

- "What trips do we have / what's next / which trips are still open?"
- At the start of any session that touches a trip: run the sync first so you know the real state before planning or answering.
- After creating, renaming or finishing a trip folder, and after any change to a vault trip note.
- In the weekly review, and whenever a booking deadline could be near.

## The register

`/opt/data/workspace/trips.md` — generated, one row per trip: slug, destination, dates, status, phase, next action, workspace path, vault note. The trip folders and vault notes are the source; the register is a view. Never edit the register by hand — fix the trip folder or the vault note and re-run.

## Procedure

1. **Run the sync** (from the skill directory, or absolute path):

   ```bash
   python3 /opt/data/profiles/trip-planner/skills/trip-tracker/scripts/sync_trips.py
   # options: --write (default) | --stdout (dry run) | --json
   ```

   It scans every folder in `/opt/data/workspace/` that holds at least one standard trip file (`brief.md`, `shortlist.md`, `itinerary.md`, `budget.md`, `prices.md`, `open-questions.md`), pairs each with `/opt/data/obsidian-vault/memory/trips/<slug>.md`, reads `start` / `end` / `status` / `updated` from that note's frontmatter, computes the phase against today, and pulls the first unresolved item from `open-questions.md` as the next action. It writes the register and prints flags.
2. **Act on the flags, don't just report them:**
   - *vault note without workspace folder* → rebuild the folder from the note (as was done for `stockholm-2027-02`) instead of leaving a hole.
   - *workspace folder without vault note* → write the inbox note per `trip-planning` (never into `memory/` directly).
   - *missing standard file* → create it or note why it is absent.
   - *past return date, no archive note* → run `trip-archive` for that trip.
   - *start within 14 days with unresolved items* → say so plainly and list them.
3. **Check deadlines against files, not memory.** Each trip's `open-questions.md` carries the booking order and the windows (e.g. a tour released 7 days ahead, a restaurant needing 5 days' notice). Convert every relative window to a concrete date for the actual trip dates before quoting it.
4. **Folders are `<destination>-<YYYY-MM>`**, lowercase. If a folder is named otherwise (e.g. `brussels-stockholm-2027-02`), rename it; one trip = one folder. `travellers/` is the shared traveller card, not a trip.
5. **Quote the register, not an improvisation.** In chat give the compact table (slug · dates · phase · next action) plus the flags that need a decision, and name the file path.

## Register columns

| Column | Source |
|---|---|
| Slug | folder name |
| Destination | frontmatter `destination` or the slug |
| Dates | frontmatter `start` / `end` |
| Status | frontmatter `status` (free text, e.g. "flights and hotel booked, nothing else booked") |
| Phase | derived: `upcoming` / `underway` / `archive due` / `no dates` / `archived` |
| Next action | first numbered item under `## Unresolved` in `open-questions.md` (truncated) |
| Workspace | folder path |
| Vault | vault note path or `—` |

## Rules

- The sync never modifies trip folders or vault notes — read-only on sources, writes only `trips.md`.
- Don't carry a stale register in chat: re-run the sync in the same turn you answer a status question.
- A trip whose return date has passed stays in the register until its archive note exists (in `inbox/hermes/` or `memory/trips/`).
- Keep the register free of prices, booking references and personal data; it is an index, not a plan.

## Weekly review (Monday cron)

The Monday-morning job `weekly-trip-review` runs this routine. Load `travel/trip-planning` too.

1. `python3 <skill>/scripts/sync_trips.py` → refreshes `trips.md` and flags drift.
2. `python3 <skill>/scripts/weekly_prep.py` → prints the briefing: active trips, status lines, files changed since the previous review (sha256 snapshot in `/opt/data/workspace/.weekly-review-state.json`), unresolved items, the booking/deadline plan, and returned trips whose archive note is missing. It updates the snapshot; pass `--no-update` to peek without consuming the diff.
3. **What changed** — read the flagged files for each active trip and report the substantive changes only (a changed price line, a decided option, new flights). Nothing changed → one line.
4. **Price checks only for unbooked, unpaid components.** The status line ("flights and hotel booked … nothing else booked") and the Booked table decide it: never re-search the price of a flight or hotel that is booked and paid (say so in one line: "booked & paid, price not rechecked"). Check live prices only for open components (tours, tickets, an option still being chosen), cite amount + currency + site + date checked, label estimates, update `prices.md` and `budget.md`.
5. **New possibilities** — for trips with room to change, research 1–2 fresh ideas (visit, day trip, restaurant) with a live price and why it fits; never re-list shortlist.md without a new angle. Keep the 2–3-option shortlist format with a stated pick.
6. **Reminders** — list concrete decisions and bookings due in the next 14 days, converting relative windows ("7 days ahead") to real dates for the trip. Bold the urgent ones. Chris books; never book, pay or create accounts.
7. **One-shot deadline reminders.** When the deadline table gives a concrete date (e.g. "7 days ahead → Thu 11 Feb 2027") in the next 45 days, schedule a one-shot cron reminder: `cronjob_manage action=list` first, skip if a job named `deadline-<slug>-<what>` already exists; else `action=create` with `schedule` = ISO local datetime (the opening/booking moment, 09:00 Europe/Brussels if only a date is known), `timezone="Europe/Brussels"`, a short self-contained prompt (which trip, which decision/booking, why now, that Atlas will not book), `continuity=true`. Report the reminder date in the briefing.
8. **Check-in & seat alerts.** When departure is within 60 days and no job `checkin-<slug>-out` / `checkin-<slug>-ret` exists, create two one-shot reminders 24 h before the outbound and return departure times from `flights.md` (Europe/Brussels local; if a departure time is missing use 09:00 the previous day). Prompt: which flight, online check-in is open, check seats against saved preferences, confirm hold bags are tagged through; never check in on Chris's behalf.
9. **Actual spend.** If a booked flight/hotel has no amount paid in `budget.md` (the Booked table / amounts notes), include one line in the briefing asking Chris to reply with the amounts paid. When an amount is given, write it into `budget.md` as `actual X` beside the line and refresh the total; never estimate actual spend. Track which booked items still lack an actual.
10. **Opening hours & holidays** (with the season check, within 21 days): verify every planned restaurant and museum is open on the planned weekday (web check, date-stamped), and check public/school holidays and major events in the destination that week. Flag closures or clashes with an alternative from `shortlist.md`/the food list; record the checks in `final-checks.md` in the trip folder (what, result, date checked).
11. **PDF rebuild + rotation** — `python3 <skill>/scripts/build_trip_pdf.py <slug> --keep 5`. It builds from the working folder when that is newer than the vault note, writes `<workspace>/<slug>/pdf/<slug>-<UTC stamp>.pdf`, points `latest.pdf` at it, keeps the newest 5 and deletes older ones. Run it when trip files changed or departure is within 30 days. The vault attachment `attachments/<slug>.pdf` is not touched (vault `attachments/` is read-only to agents) — the current PDF is the workspace `latest.pdf`.
12. **Document check** every run: passport / ID expiry vs the return date — flag anything expiring within 9 months of return, and the 6-month validity rule for routes outside the Schengen area. Read from `travellers/<party>.md`.
13. **Season & packing** when departure is ≤21 days: check sunrise/sunset and the forecast trend; note ice/snow needs and start `packing-list.md` in the trip folder if absent.
14. **Archive returned trips** — when weekly_prep lists a trip as returned with no archive note, run `trip-archive` (via inbox note) instead of leaving it.
15. **Write** the weekly review record to `/opt/data/workspace/reviews/<YYYY-MM-DD>.md` (changed files, price checks, reminders scheduled, one-shot jobs created, PDF path). Vault updates go through `inbox/hermes/` + commit/push as usual — never edit `memory/` directly.
16. **Final response** is the briefing itself: one line per trip (dates, days to go, status), what changed, price checks with dates, decisions/bookings due in bold, reminders scheduled, new ideas, PDF rebuilt. No active trips → say so in two lines and change nothing.

Rules: never book, pay, enter card details or create accounts; `cronjob_manage list` before creating any reminder so a Monday run never duplicates one a previous run made. One-shot reminders use absolute ISO timestamps with `timezone="Europe/Brussels"`.
