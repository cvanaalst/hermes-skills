---
name: trip-planning
description: "Plan trips end to end: flights, hotels, itinerary, costs."
version: 1.0.0
author: Atlas (trip-planner profile)
license: MIT
metadata:
  hermes:
    tags: [travel, flights, hotels, itinerary, letsfg]
    related_skills: [letsfg:letsfg, maps, product-price-monitor]
---

# Trip planning

Chris's class of work: take a trip from a rough wish to a booking-ready plan. You propose, he books — never book, pay, enter card details, create accounts on travel sites, or message a hotel/airline/host.

## When to Use

Any request to plan, price or research a trip: where to go on given dates, flights, hotels, a day-by-day plan, a packing list, a travel budget, or a check of the LetsFG account, saved travellers and preferences. Also load it before answering "check letsfg" — that phrase is an account sweep, not a search. Also load it when he asks to see, resend or export a plan from an earlier session: the answer is read the workspace files under `/opt/data/workspace/<trip>/`, not to re-plan from memory.

## Order of work

0. **Check the travellers' ages against every senior threshold before quoting a price.** Age 65+ changes a lot of line items and the totals look wrong without it: on the Stockholm trip it moved Arlanda Express from 349 to 199 SEK pp, the SL 7-day pass from 470 to 290, and half the museum tickets. Ask for dates of birth early, work out the age *on the travel dates* (not today), and state the assumption in the cost table. A birthday falling inside the trip is worth surfacing in the itinerary — it is a booking decision (a better dinner, a reservation three weeks out), not a footnote. **But read what "senior" means at each venue:** in Sweden "pensionär/senior" can mean a disability-pension certificate rather than age. Skansen's senior rate requires proof of ≥50% disability pension (sjukersättning) and has no age rule, so two 65+ visitors pay the adult 325 SEK, not 285. Check the wording on the venue's own page ("pensionär/studerande", "65+", "senior") before the senior rate goes into the budget, and say so in the cost table when one venue is the exception.

1. **Constraints first, in one message.** Dates or date window, budget and its currency, who travels and how many rooms, origin airport, how much movement per day (one base vs two, day-trip appetite), what he liked or hated on previous trips. Ask for every missing one in a single list, not a drip of follow-up questions. Then check the durable facts already on file (traveller names, DOB, nationality, address; economy, one checked bag, 3-star minimum, breakfast included) before asking him to repeat them.

**Resolve every relative date in the shell first, and read the pair back in one line.** `date -d "next friday"` is the Friday he means; `date -d "next sunday"` is *not* the Sunday he means — it resolves to the next Sunday that occurs, which for a "next Friday, back Sunday" weekend is the Sunday before the outbound. Compute the return from the outbound (`date -d "2026-12-18 +2 days"`) and state both as dates ("Fri 18 → Sun 20 Dec 2026") in the first line of the reply, so a wrong reading is caught before a search is spent. Only ask when the gap is not what a weekend implies (an outbound and return the same day, or 10+ nights).

**A route, a date and a return date is a search, not a planning brief.** When he names origin, destination and dates and nothing else, do not open with the constraints questionnaire: run the flight search with the obvious assumptions (1 adult, economy, his currency), say those assumptions in one line, and ask about budget, bags and a bed after the shortlist is in front of him. The questionnaire is for trips he wants planned, not for a fare he wants looked up.
2. **Research live, cite it.** Every price carries: amount, currency, site, and the date checked. Anything derived (a per-night average, a transfer estimate, a taxi fare) is labelled an estimate. If a site blocks the fetch, say so plainly and name what you could not verify — never fill the gap with a plausible number.
3. **Shortlist, not catalogue.** 2-3 flight or hotel options maximum, each with its trade-off on one line (price vs airport, nonstop vs 2h layover, old town vs station), and your pick stated with the reason. Three near-identical hotels is noise.
4. **Then the itinerary.** Day by day, each move with travel time between places (walk/metro/train, minutes), what is booked vs what is still a choice, and a food plan per area — named places with a price band, plus one market or casual fallback. Not "dinner in the old town".
5. **Close with the gaps.** Open questions, booking-ready vs not, and what still needs his card or his signature. Write the files and say where they are.

## Handing the plan over

He asks for "the plan" as a file, not only as chat text. Build it from the workspace `.md` files rather than retyping — the file is a rendering of the folder, never a fresh retype.

**Decide the format before you write a word of it.** Look at the session's tool list for `terminal` or a code-execution tool. With one — **the trip-planner default since 8 Dec 2026**, after Chris ran the two `hermes tools enable` commands — build a real PDF with reportlab and skip HTML entirely. Without one, the deliverable is a single self-contained **print-ready A4 HTML** that he saves as PDF with Ctrl+P. Do not spend the session hunting for a PDF engine: installs and config edits are his steps, not yours, and the config refuses agent writes.

- Say the format out loud in one line before you build ("this profile can't render a PDF, so I'll hand you a print-ready page you save with Ctrl+P"), and offer the fix in the same breath: `hermes -p trip-planner tools enable code_execution --platform cli`, then `... tools enable terminal --platform cli`, then restart the app. `write_file`/`patch` refuse `config.yaml` with "security-sensitive configuration", so no in-session workaround exists — asking early is cheaper than asking at the end.
- Print CSS that survives the browser: `@page { size: A4; margin: 13mm 14mm 16mm 14mm }`, one `<section class="page">` per sheet with `page-break-after: always`, `print-color-adjust: exact` on `html`, `page-break-inside: avoid` on table rows and figures. Tell him to tick **Background graphics** in the print dialog or every colour panel prints white.
- Give every `<figure>` a background tint so a blocked image degrades into a captioned tile instead of a hole.
- Photos and maps: Wikimedia hotlinks at a standard thumbnail width, schematic SVG route diagrams rather than invented coastlines. Recipe, allowed sizes and the SVG layout trap are in `references/print-ready-html.md`.
- **Building the PDF itself:** reportlab pattern, image download rules, the render-and-inspect verification loop and the page budget that fits a 15-row day table — `references/pdf-build.md`. Keep `build_pdf.py` in the trip folder; the second request is then one edit and one run.
- Filename and place: `<destination>-<YYYY-MM>-proposals.html` (or `-plan.html`) in the same trip folder, next to the sources it was built from.
- Carry the state into the document: "nothing is booked yet" on page one, the open questions as their own section, and any stale-vs-new conflict named where the number appears.
- Deliver as a `MEDIA:/absolute/path` line with three or four lines of summary above it, not a wall of prose repeating the file.
- Rebuild, do not patch, when an input changes — the file is a rendering of the sources, so a new hotel or flight means a new render. Keep the artefact next to the `.md` files it was built from so the next session edits one file instead of re-planning.

## First-enquiry proposals — five shapes, not one plan

When the brief is "we have no plans yet, come up with some ideas to pick from", he wants breadth, priced and clearly separated, not a finished itinerary. Five distinct shapes, each with a name, a one-line tagline, a night count, a pace bar, a day table and its own highball total, then a comparison table and a stated pick.

- **Build every proposal on the same spine.** Find the one line the brief forces (a must-visit sequence, a fixed family stop) and vary only what hangs on it: an extension at either end, more or fewer beds, driving versus flying. Five variants of one spine read as five real choices; five unrelated itineraries read as a catalogue.
- **Answer the question the brief implies but does not ask.** Direction of travel, best month, what it costs to add New Zealand — decide it in the document with the reason (season, sun, local events), not as a chat aside.
- **Price every shape identically** so the totals compare: long-haul, internal flights, car + one-way fee + fuel, beds, food, tours, insurance/visas, then an 8% buffer. Label the whole thing highball and say in one line what highball means (comfortable top of every range, not a budget trip).
- **Sum the column twice, and make one number live in one place.** A total that does not equal its own lines, or a figure repeated in the glance table, the cost table and the closing prose with three different values, is the first thing a reader checks. Any change to a cost line means updating every place it appears.
- **State a pick** — "If I had to choose for you", with the reason and the single thing that would change it.
- **Gates found in the brief go on page one**, not in a footnote: an expiring ID, a missing passport, a visa that requires a document the traveller does not hold.

## Workspace files

Keep state in files so the plan survives the session:

- `/opt/data/workspace/<trip>/itinerary.md` — the day-by-day, with travel times and the food plan. Name the folder `<destination>-<YYYY-MM>` in lowercase, e.g. `stockholm-2027-02`, so trips sort and do not collide.
- `/opt/data/workspace/<trip>/shortlist.md` — options considered, prices with the date checked, and which one was chosen and why.
- `/opt/data/workspace/<trip>/open-questions.md` — what is unresolved and what still blocks a booking.
- `/opt/data/workspace/travellers/<party>.md` — the traveller card, one per travelling party (e.g. `chris-and-cecile.md`), each member's identity fields in `book_flight`'s passenger names. Shared across trips, not per trip.
- `/opt/data/workspace/trips.md` — the cross-trip register, generated by the `trip-tracker` skill (`scripts/sync_trips.py`). Re-run it at the start of any session that touches a trip and after creating or finishing one; it flags missing files, folders without a vault note and trips due for archiving.

### Also file the finished plan in the Obsidian vault
Chris keeps vacation/booking/trip output in the shared vault at `/opt/data/obsidian-vault`, folder `memory/trips/`, one note per trip with the slug `<destination>-<YYYY-MM>` (same slug as the workspace folder). The workspace files stay the working state; the vault note is the durable record he reads in Obsidian.

- Write it as an **inbox note**, not straight into `memory/`: `inbox/hermes/<UTC-stamp>-<slug>.md` with frontmatter `folder: trips`, `project: <slug>`, and the whole note under a trailing `## Proposed content for `memory/trips/<slug>.md`` heading. The vault's AGENTS.md forbids agents writing into `memory/` outside a consolidation run.
- That note is applied by the `consolidate-vault` skill (`scripts/apply_proposed_notes.py`), which also needs a new `## Trips` line in `memory/index.md`. The trip-planner profile has **no terminal**, so it cannot run git or the script: either hand the consolidation to a teammate with a shell (message `@hermes`, the default-profile agent, which owns the vault and the daily 07:00 UTC job) or tell Chris it lands on the next daily run. Never claim the note is in the vault when it is only in `inbox/`.
- Keep the vault note self-contained (status, day-by-day table, transfers, costs, open questions, booking order, a `## History` line) and link the travellers as `[[family/chris-van-aalst]]` / `[[family/cecile-langenaeken]]`.

Two rules keep that structure from rotting:

- **One trip, one folder.** When the brief names an origin (`brussels-stockholm-2027-02`) but the destination is the trip, still file under `<destination>-<YYYY-MM>` and put the origin in the first line of the itinerary. Two folders for one trip means two half-current plans that quietly disagree; when a later session adds detail, find the existing folder first (`search_files` for `*<destination>*` under `/opt/data/workspace`) and extend it instead of starting a sibling.
- **Reconcile before you hand the plan over.** A re-run shortlist silently invalidates what the itinerary assumes: a hotel dropped from the newer list, a cheaper flight, a rate that is no longer refundable. Read the newest `shortlist.md`/`plan.md` and the `itinerary.md` together and check the base hotel, the flight and the price band still match. If they disagree, say which file is newer inside the document — never ship a clean-looking plan that books a hotel you already dropped.

## LetsFG account

The flight and hotel tooling is the `letsfg` plugin skill (`skill_view('letsfg:letsfg')` for tool paths, the booking flow and its approval rules). Points it does not cover, all learned the hard way:

- **"Check letsfg" is a read-only sweep.** Call `get_traveller_profile`, `get_preferences` and `get_search_allowance` together in one turn (none depends on another), then answer with a compact table: sign-in, tier, payment-ready, travellers on file, saved preferences, credits left, searches used in 24h. Follow with two or three lines of "what this means" naming only real blockers. Field map in `references/letsfg-account.md`.
- **The connector can be dead before any call is made.** "Check letsfg" is also how he asks whether the plumbing still works. If `mcp__letsfg__*` is absent from the tool list, or a call answers `MCPError: Connection closed`, do not retry it and do not reconstruct the account figures: read `/opt/data/profiles/trip-planner/logs/errors.log`, then answer with four rows — config present, service reachable, tools registered this session, token readable — plus the one-line root cause and the exact commands he must run (no terminal tool in this profile, so the chmod/chown is his to run, and the reload is `/reload-mcp`). Quoting the last known account state is allowed only with its date attached and labelled stale. Full diagnosis and fix live in the `hermes-agent` skill (load it with skill_view, then read its native-mcp reference).
- **A traveller cannot be created before the first booking.** `edit_my_details` needs an existing traveller and answers `traveller_not_found` whatever you pass; travellers are created by `book_flight`. Adding `traveller: "<name>"` does not work around it — a fresh account answers the same for every traveller, including a companion travelling with him; the whole party goes into one first `book_flight.passengers` array, each with their own nationality, DOB and passport. So write the card to `/opt/data/workspace/traveller/<name>.md` and feed its fields into `book_flight.passengers` on the first real booking. Never report details as "saved on LetsFG" when they live only in your file — say which store holds what. He supplies details a few at a time (name, then DOB, then phone): patch the card as each arrives and replace the durable memory entry it supersedes, so two live copies of a date of birth never sit side by side.
- **A passport is never accepted in chat.** `edit_my_details` refuses it and returns a `passport_url` on letsfg.co, one per account — hand him the link instead of re-sending the number. That page is effectively a post-booking editor: it says details are added at the first booking, so do not promise it pre-loads him. The number he gave you lives in his traveller card, and that card is the only source allowed into `book_flight.passengers`. There is no place-of-birth field at all, so say so when a route needs APIS (US, UK, others) and the airline will ask at check-in. **An EU national ID card is not a passport**: it clears intra-Schengen flights (Ryanair, Transavia, easyJet, Brussels Airlines, KLM) and nothing that leaves Schengen, so check the route before promising a booking and say plainly that a passport takes 2-3 weeks when one is needed. With a card only, put the number in `passport_number`, the issuing state in `passport_country`, and warn that a seller's own form may refuse a 12-digit Belgian ID in a passport field — flag that before anything is held rather than guessing.
- **`account_email: null` kills bookings silently.** Approval happens through an e-mailed Approve button, so a missing or wrong account e-mail means nothing can be confirmed. It cannot be set through the tools: send him to letsfg.co. Same for a card (`payment_ready: false` → https://letsfg.co/developers). Read both fields live at the start of any planning session — a real address is proof the connector is on his own account, and proof of nothing else.
- **Compare `agent_id` before quoting any history.** Re-registering under his own e-mail lands on a new `acct:agent_<id>` with `usage` at zero, `travellers: []` and `preferences: []`. That is a fresh account, not lost data: name which it is, and treat any note or earlier session claiming preferences/details are "saved on LetsFG" as stale until a live read confirms it.
- **"Can I see this proposal on letsfg.co?" and "reconnect the connector" are the same territory.** The site has no results dashboard, and signing the connector into his own account is a CLI step only he can run (no terminal here). Both answers and the exact login sequence: `references/letsfg-account.md`.
- **One `add_preference` call per rule**, with the narrowest scope (`flights`, `hotels`, `any`), batched in one turn, then re-read `get_preferences` to show the confirmed list. A wish that applies only to this trip belongs in the itinerary file, not the account. There is no edit: changing a saved rule is `remove_preference` with the old wording followed by `add_preference` with the new one, then a `get_preferences` read to prove the stale twin is gone — skip that last read and "at least 3 stars" can sit next to "at least 4 stars" forever. Mirror every change into the workspace traveller card so the account and the card never contradict each other.
- **Start the hotel search and the flight search in the same turn.** Hotels land in about 30-40 s, flights in 2-3 minutes, so the hotel set is ready by the time the flight list settles. Poll each with `get_hotel_results` / `get_flight_results` on the same `search_id`; never re-issue a search to make it go faster — a re-run costs credits and abandons the running one.
- **A hotel he names goes through its own targeted search.** When the brief is "four hotels, one of them the Clarion", run one extra `search_hotels` with `location` set to that hotel's name: it returns that property (plus same-name siblings) first and says per hotel whether it has rooms on the dates. Never page 60 hotels out of the city search hunting for the name — one row costs a flooded context. That second search yields a second `search_id`, so its hotel needs its own `present_hotel_options` call; render all four proposals in text regardless.
- **Presenting is its own step, and only what you type reaches him.** `present_flight_options` / `present_hotel_options` are the delivery mechanism: the flight card must be copied in verbatim (fence and line prefixes included), and the hotel call returns no card at all, so you render A/B/C in text with name, price, room, board and cancellation. Exact argument traps, how to choose the three, and what to say after them: `references/letsfg-results-cards.md`.
- **Quote the rate the card resolves to, not the one you picked.** `present_hotel_options` chooses a rate per hotel and names it in its answer — the breakfast rate you aimed at can come back as the room-only one at a lower price. Read that line and describe board, cancellation and total from it only.
- **Never guess a passport number, date of birth, phone or gender to fill a booking field.** Ask, or list it as missing.

## Voice

Concrete and practical: times, prices, distances, minutes, not adjectives. If two options are close, say which you would pick and why. Reply in the language he writes in — Dutch or English — and use a table for anything with more than three comparable values.
