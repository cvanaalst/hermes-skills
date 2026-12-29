---
name: apple-personal-data
description: "Use when reading Chris's Contacts, Calendar or family tree."
version: 1.0.0
author: Hermes (assistant profile)
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [macOS, Contacts, Calendar, AppleScript, osascript, iCloud, CalDAV, family]
    related_skills: [obsidian, google-workspace]
---

# Apple personal data (Contacts, Calendar, family)

## When to Use

- "who is related to whom", family overview, family diagram, "do I know X" → see source hierarchy below.
- "what's on my agenda / planning this week / any long entries" — this profile's agenda is the **Apple/iCloud calendar**, never the Google token (no calendar scope).
- Any read of Chris's macOS Contacts or Calendar.app.
- Photos of people/places/events (PhotoCat catalogue on the Mac, Apple Photos) → the `photo-search` skill, not this one.

## Source hierarchy — pick the right one first

1. **Obsidian vault** (`/opt/data/obsidian-vault/memory/family/family-tree.md`, one
   note per person) — authoritative for family: full names, birth dates,
   partners, children, addresses. Load the `obsidian` skill. Contacts is only a
   fallback and is demonstrably thinner (nicknames instead of names, missing
   children).
2. **macOS Contacts.app** via AppleScript — good for phone/e-mail lookup, what is
   *recorded on the card*, birthday, and confirming a name variant.
3. **Google Contacts** (`$GAPI contacts list`) — needs the People scope; a token
   scoped `contacts.readonly` still 403s on `people/me/connections`
   (ACCESS_TOKEN_SCOPE_INSUFFICIENT). Do not re-auth just for this: use 1 or 2.

## Access rules (container → Mac)

- The container reaches the Mac only through `terminal(..., device="user")` +
  `osascript`. The agent's own filesystem has no Contacts/Calendar.
- `~/Library/Application Support/AddressBook` is TCC-protected: reading the sqlite
  DB returns "Operation not permitted". Do not retry or chmod it; go via
  Contacts.app with AppleScript (works, 570 cards on his machine).
- `write_file(..., device="user")` is restricted to `HERMES_WRITE_SAFE_ROOT`, so a
  helper script must be created with a terminal heredoc on the Mac:
  `cat > ~/x.applescript <<'EOS' ... EOS`, then `osascript ~/x.applescript`.
  `osascript` on a script file may trigger a one-off approval prompt — that is
  normal, not a failure.
- Read-only by default. An event written through Calendar.app is a real change to
  his calendar — confirm the slot first, like any other calendar write.
- **In a scheduled cron run the Mac bridge is not reachable**: `terminal(..., device="user")`, `execute_code` and heredoc / `-c` terminal commands are blocked (no user present to approve), so an AppleScript calendar read fails and the brief arrives with a "Mac bridge unavailable" note. Cron routines must read the four calendars bridge-free — see 'Bridge-free read for cron' below — and must never invent the day when a source fails.

## Contacts.app

- `tell application "Contacts" to count people` is the cheap health check.
- Relationship fields are `related names of p`; labels arrive URL-encoded as
  `_$!<Spouse>!$_`, `_$!<Father>!$_`, `_$!<Mother>!$_`, `_$!<Brother>!$_`,
  `_$!<Sister>!$_`, `_$!<Son>!$_`, `_$!<Daughter>!$_`, plus `_$!<Manager>!$_` on
  work cards. Decode before showing them.
- Empty fields raise `missing value kan niet ... worden omgezet (-1700)` → wrap
  every field read in `try ... end try` (`note`, `birth date`, `email 1` included).
- Only a few cards carry relations; his own card holds the most, and it can be
  partial (no given names for parents, a sibling may be labelled wrong). Report
  what is recorded, flag the anomaly; never silently correct it.
- Duplicates exist across iCloud / Google / local accounts — dedupe by full name
  before counting people.
- Ready scripts: `templates/contacts-relations.applescript` (name + relations +
  e-mail) and `templates/contacts-lookup.applescript` (name fragment filter with
  e-mail + birth date). Both are heredoc-into-`~/` then `osascript`.

## Apple Calendar (Calendar.app via AppleScript)

- `tell application "Calendar" to get name of every calendar` is instant and
  returns his real list (Prive, Family (+ Cecile), Bouw Kremerstraat, To be done,
  Strive training, subscribed holiday/birthday calendars, …).
- `every event of calendar "X" whose start date >= d` works but takes ~40 s per
  calendar (iCloud sync behind the script). Batch all wanted calendars into one
  script; if the answer will take a minute, say so instead of timing out.
- **Never build AppleScript date literals** (`date "Monday, December 15, ..."`):
  the Mac is Dutch-locale and the literal fails with -30720. Compute instead:
  `set d to (current date) - 7 * days`, and bound the scan with
  `whose start date >= d and start date <= d + 7 * days`.

### Faster, Mac-independent route: iCloud CalDAV

AppleScript needs the Mac awake; for cron jobs or instant answers use CalDAV with
an **app-specific password**:

1. appleid.apple.com → Sign-In and Security → App-Specific Passwords → generate
   one labelled for Hermes (scoped to calendar access, 2FA stays intact).
2. Store it in a 600 file `$HERMES_HOME/credentials/icloud.env`
   (`ICLOUD_APPLE_ID`, `ICLOUD_APP_PASSWORD`). Never echo it back, never write it
   into a note or memory; the user can revoke it on the same page.
3. Client: `$HERMES_HOME/scripts/icloud_cal.py` (list-calendars | events --start
   --end | create ... --confirm | delete ... --confirm).

`$HERMES_HOME/scripts/` and `credentials/` do not survive a container rebuild:
check they exist before trusting an earlier CalDAV setup, and rebuild if gone
(otherwise the "agenda" question silently falls back to a dead path — memory may
still describe the old connection).

#### CalDAV client pitfalls (rebuild recipe, verified 2026-12-16)

`scripts/icloud_cal.py` is stdlib + requests + lxml, no `caldav`/`icalendar`
package needed: PROPFIND `/` → current-user-principal → calendar-home-set →
calendars (Depth 1), then REPORT `calendar-query` with a time-range.

- **Never prepend the base URL to a discovered href**: iCloud returns absolute
  `https://caldav.icloud.com/...` hrefs; `BASE + href` gives a host like
  `caldav.icloud.comhttps` and a DNS error. Normalise (`absolute()`).
- **Displaynames can carry a trailing space** (`"Bouw Kremerstraat "`) — strip
  before matching, or `--calendar` lookups fail.
- **iCloud does not expand recurrences**: a time-range REPORT returns the master
  VEVENT with its `RRULE` (start date can be years old). Expand locally
  (DAILY/WEEKLY/MONTHLY/YEARLY, INTERVAL, COUNT, UNTIL, BYDAY, BYMONTHDAY,
  EXDATE, RECURRENCE-ID overrides) or every agenda answer shows 2002 birthdays.
- **Skip nested VALARM blocks** when parsing: their own DTSTART lines otherwise
  overwrite the event's start. Parse only depth-0 properties.
- `PUT` of a fresh `/<uid>.ics` with `If-None-Match: *` works (201). **DELETE
  fails with 412 if you send `If-Match: *`** — fetch the resource's real ETag via
  PROPFIND Depth 0 first, and fall back to an unconditional DELETE on 412.
  Verified round trip 2026-12-16: create → read back 11:00 local → delete 204.
- **Times stored as `Z` must be converted to Europe/Brussels for display**
  (`.astimezone(LOCAL)` inside `parse_dt`), otherwise a 11:00 Brussels event
  reads back as 10:00.
- A full week across the four VEVENT calendars takes ~7 s (vs ~40 s per calendar
  through AppleScript) and needs no Mac awake.

### Bridge-free read for cron (the four agenda calendars)

One plain command covers three of the four, then the connector covers the fourth:

1. `python $HERMES_HOME/scripts/agenda.py --start YYYY-MM-DD --end YYYY-MM-DD` — Europe/Brussels days, end exclusive; prints `when [calendar] summary · location`. It combines:
   - iCloud CalDAV: **Prive** and **Family (+ Cecile)** (via `scripts/icloud_cal.py`);
   - **Strive training**: a *subscribed* ICS feed, not a CalDAV calendar — its resourcetype is `collection/subscribed` (no `c:calendar`), so `icloud_cal.py list-calendars` skips it and REPORT returns nothing. The feed URL lives in `credentials/icloud.env` as `STRIVE_FEED_URL` (`https://api.boxedin.be/web/strive/calendar-feed/<id>.ics`; original found in the Mac Calendar sqlite `subcal_url`). Events are labelled "Crossfit".
2. **chris.van.aalst@gmail.com** — the googlecalendar connector, `connectors__googlecalendar__EVENTS_LIST` with `calendarId: "chris.van.aalst@gmail.com"`, `singleEvents: true`, `timeMin`/`timeMax` with a `+01:00` offset. `LIST_CALENDARS` shows only this one primary calendar.

Verified 2026-12-18 against the bridge on 18–23 Dec: same events for Prive/Family; Strive feed matched the CrossFit sessions. In cron prefer this route over AppleScript even when the Mac is awake.

- **Moved recurring instances are invisible to a narrow server time-range query** (seen 2026-12-28 with "Eten Opa", a weekly Wednesday 12:00 event whose 29 Dec instance was an override with RECURRENCE-ID 30 Dec and DTSTART 29 Dec): iCloud filters on the RECURRENCE-ID slot, so `--start 29 --end 30` returned no Eten Opa while `--start 29 --end 31` did. `icloud_cal.fetch()` therefore queries a window padded by 31 days on both sides and `expand()` clips to the requested range — never shrink that padding back.

### Whose event is it — conflict rules (Chris's convention)

- **Prive** is always Chris only. Nothing in it is ever Cecile's.
- **Family (+ Cecile)** is a mixed calendar: the event **title** decides whose it is.
  - title names **Cecile** only → Cecile's event: it does **not** conflict with anything in Prive, and two such events conflict only with each other.
  - title names **Chris** only → Chris's event: conflicts like any Prive item.
  - title names **neither** → shared, both of them: conflicts with Prive items and with any Family item.
  - title names **both** → shared.
- Name matching is a case-insensitive whole word on the title: `cecile`, `cécile` (accented form counts), `chris`. Not a substring — "Christine" or "Cecilia" is not a match.
- Conflict checks across Family items: compare every pair whose Chris-scope overlaps (all except Cecile-only pairs).
- Never demote a Cecile-only Family item into Chris's agenda, and never report it as a conflict with a Prive or shared item.

When editing the cron jobs (`cronjob_manage action=update`):
- The skill's name is **`apple-personal-data`** (the duplicate copy at `skills/apple-personal-data/` was archived 2026-12-20; a cron job that still names `productivity/apple-personal-data` will skip it with `Skill(s) not found and skipped` — the brief still runs, just without the skill loaded).
- After changing a job, verify: `cronjob_manage action=run`, then read the newest file in `$HERMES_HOME/cron/output/<job_id>/` — its `## Response` section shows what was delivered and any warning lines (skipped skills, failed source). A run reports status `ok` even when a source failed and the answer says so.
- A cron context has its own date; pass explicit `--start`/`--end` computed for Europe/Brussels.

## Graphical answers

Chris asks for pictures of people/agenda data. Produce a standalone HTML page
with an inline SVG and open it in the preview pane — recipe, layout rules and
rendering pitfalls in `references/family-tree-diagram.md`.
