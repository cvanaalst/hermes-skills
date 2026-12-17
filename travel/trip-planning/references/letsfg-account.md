# LetsFG account — field map and limits

Read-only sweep for any "how is my LetsFG / where do I stand" question. Three calls, one turn, no dependencies between them.

| Tool | What it tells you |
|---|---|
| `get_traveller_profile` | `access_granted`, `tier`, `payment_ready`, `payment.connected` + `payment.setup.portal_url`, `account_email`, `travellers[]`, `usage`, search counters |
| `get_preferences` | the saved standing rules, each tagged by scope |
| `get_search_allowance` | credits now/max, refill rate, searches in 10min/1h/24h against caps, any pause, when the next search is possible |

## What the profile fields mean

- `payment_ready: false` with `payment.connected: false` — no card on file. Bookings are refused; the traveller adds the card at `payment.setup.portal_url` (https://letsfg.co/developers). Two setup modes exist, `approve_card` and `balance`; a zero `balance_cents` with `approve_card` chosen is the normal untouched state.
- `account_email: null` — no e-mail on the account, so the Approve button has nowhere to go. Unblocks only via the letsfg.co site; no tool sets it. A real address here is the signed-in-own-account state, but it vouches for nothing else: read `agent_id`, `travellers` and `usage` separately before describing the account.
- `agent_id` changes when the account is re-created. A new id alongside `usage` at zero, `travellers: []` and `preferences: []` is a fresh registration under his e-mail, not lost history — show the old id next to the new one and say which it is.
- `travellers: []` — nothing on file. `how_to_book` in the same payload says it plainly: the first booking saves the details. Not an error, an empty state.
- `usage.total_searches` / `total_bookings` / `total_spent_cents` — the honest history. Quote them when he asks whether anything has been booked.
- `developer_api.flight_search.searches_remaining` (200 after a booking, 1000 hotels, blocks of 500/1000 for $5) is the look-to-book allowance; `get_search_allowance` is the live credit bucket used by chats. Report the live one.

## Travellers: only a booking creates one

`edit_my_details` with `details` on a fresh account answers:

```json
{"error": "traveller_not_found", "saved": false,
 "message": "Nothing is on file for this account yet - the first booking saves the travellers' details, and they can be changed here after that."}
```

Consequences:

- Do not retry with different field names, a `traveller` name, or a smaller payload — the account simply has no traveller row yet.
- Keep the card in `/opt/data/workspace/travellers/<party>.md` (one file per travelling party, every member's fields in it) and describe it to him as kept "my notes", never "saved to LetsFG".
- Feed it into `book_flight.passengers` on the first booking; after that `edit_my_details` changes the saved traveller by name.
- Passport number is masked in `edit_my_details` output — never reconstruct it from a masked read.
- **Passports are refused in chat.** The same call returns `"passport": "Passports are not taken in the chat"` plus a `passport_url` (`https://letsfg.co/connect/details?s=<token>`, per account). Give him that link; fetching it shows only "details are added the first time you book, and you can change or delete them here afterwards", so it is a post-booking editor, not a pre-loader. The number he supplied stays in your traveller card and is the only source you may use in `book_flight.passengers`.
- **A national ID card is not a passport, and the fields are named `passport_*`.** An EU/EEA identity card (e.g. a Belgian eID, 12 digits written `NNN-NNNNNNN-NN`) covers intra-Schengen flights with the usual carriers and fits the same `passport_number` / `passport_country` / `passport_issue` / `passport_expiry` slots, so record it on the card as an ID with its own country and dates rather than calling it a passport. Say two things when you take one down: anything leaving Schengen (UK, Ireland, Turkey, Morocco, US) needs a real passport, and if a seller's validation rejects a non-passport number the booking stops — better to know before an offer is held. Watch its expiry separately; the 3/6-month-validity rule does not apply inside Schengen but the card can still lapse mid-planning horizon.
- **A companion changes nothing about the gate.** `edit_my_details(traveller="<name>")` still answers `traveller_not_found` on a fresh account. The whole party is created by the single first `book_flight.passengers` array, each with their own nationality, DOB and passport — so ask for the companion's passport up front; it is the field people forget.
- **No place-of-birth field exists.** Only `born_on`, nationality and passport are storable; a passenger born in a different city from the passport's issuing country cannot be recorded. Flag it for APIS-heavy routes (US, UK and others), where the airline collects it at check-in.

## Traveller card fields

Required for a real booking: `given_name`, `family_name`, `born_on` (YYYY-MM-DD), `gender` (m/f), `nationality` (ISO-2), `phone_number` (with country code, or `phone_number` + `phone_country`), `address_line1`, `address_city`, `address_postal`, `address_country`, `passport_number`, `passport_country`, `passport_issue`, `passport_expiry`. Optional `loyalty_programs: [{program, number}]`, appended to what is on file.

In practice people hand over name, DOB, nationality, e-mail and address, and omit passport, phone and gender. Collect those three explicitly instead of discovering them at the booking call.

## Preferences

One call per rule: `add_preference(preference="...", scope="flights"|"hotels"|"any")`. The response echoes the whole accumulated list, which is a cheap confirmation — but still re-read `get_preferences` once before showing the final table, because that is the state a future session will see.

Scope by subject, not by trip: cabin class and bag rules are `flights`, star rating and breakfast are `hotels`. One rule per line, in his own words, with the threshold spelled out (`hotels at least 4 stars`, not `nice hotels`).

**Changing a rule is remove-then-add.** There is no in-place edit and no update tool: call `remove_preference(preference="<the old wording, as listed>")`, which echoes the remaining list, then `add_preference` with the new rule, then `get_preferences` once to prove the old one is gone. Skipping the read is how a superseded threshold survives next to its replacement and quietly narrows every future search twice. Report the final list to him and update the workspace traveller card in the same turn — when the account says 4 stars and your notes say 3, the next session will pick the wrong one.

Preferences belong to the account, not to the person: switch accounts and the list reads empty.

## Which account you are on, and what he can see on the web

- Approving the connector creates an **agent account** (`acct:agent_<id>`, tier `starter`). Every tool
  call reads and writes that account. It is not a website login: `account_email` stays `null` until the
  person signs the connector in with their own e-mail — and that switch lands on a **new** account row: new `agent_id`, empty `travellers` and `preferences`, `usage` at zero. Compare ids across sessions instead of assuming continuity.
- **letsfg.co has no search or results dashboard any more** (their own FAQ: "Why can't I search on the
  website anymore?"). A fetched page returns the marketing shell; results are drawn client-side. So
  "I'll log in and look at the proposal" is not a thing that works — say that plainly rather than
  sending him to a login form and letting him find an empty account.
- What does open in his browser: the **shared trip pages** the tools return (`https://letsfg.co/t/<id>`,
  one per search — flights and hotels have different ids), showing destination, dates, party size and
  "prices from <date>"; and the per-offer deep links
  (`letsfg.co/en?stage=results&sid=...&offer=...`). Both need JavaScript, so you cannot confirm what
  they render from a text fetch — say so instead of promising.
- The day-by-day plan is never on LetsFG. It lives in `/opt/data/workspace/<trip>/itinerary.md`; offer
  to render it as one document he can open on a phone.

## Moving the session onto his own LetsFG account

Only when he asks for it. It is his action, not a tool call: the OAuth flow binds a loopback port and
needs a browser, so an agent without a terminal cannot drive it.

1. In a shell on the gateway host, **as the same Unix user that runs the gateway** (not root, not
   `sudo`, not `su -`: tokens are cached per user and a login under another user leaves the gateway
   exactly as it was): `hermes -p trip-planner mcp login letsfg`.
2. He opens the printed letsfg.co URL and picks **"I've connected before"** — not "Connect to Hermes
   Agent", which creates yet another fresh guest account.
3. He signs in with his e-mail and the one-time code. There is no password.
4. Headless gateway: the browser ends on a connection error at `http://127.0.0.1:<port>/callback`, so
   he copies the whole address bar URL (or just `?code=...&state=...`) and pastes it at the CLI prompt.
   `connect_timeout: 300` is already set in the profile config; that is the window.
5. Afterwards `/reload-mcp` or a new session, then verify with `get_traveller_profile` — an e-mail where
   `null` was is the proof. Never announce a successful switch from the CLI output alone. Expect the
   running session to go dark the moment the token changes: calls answer `MCPError: Connection closed`
   and `tool_search` no longer lists a letsfg source. That is not a failed login and there is nothing to
   repair — say so plainly, ask for `/reload-mcp` or a new session, and re-verify at the start of it.

What survives a switch and what does not: preferences are per account (re-add the standing rules in one
batch and re-read), and search results belong to the old account with offers expiring in ~15 minutes
anyway — re-search instead of reusing a `search_id`.
