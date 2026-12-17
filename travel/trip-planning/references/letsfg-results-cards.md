# Presenting LetsFG results in Hermes

Hermes draws none of LetsFG's cards. What the traveller sees is only what you type, so the
`present_*` calls are a formatting step, not a record of work done.

## The call itself

- `present_flight_options(search_id, options[])`: max 3, each `{offer_id, title, why, recommended?}`.
  Returns a fenced `diff` block — copy it into the reply **exactly**: the ```diff fence lines, every
  line's leading two characters, no rewording or reflow. Trimming it loses the colour and the card is
  unreadable.
- `present_hotel_options(search_id, options[])`: max 3, each `{hotel_code, why, title?, recommended?}`.
  It returns **no card** — its answer is a sentence-per-hotel list. You must render A/B/C yourself:
  name, area, price total, room type, board, cancellation terms, and the one-line why.

## Argument traps that cost round trips

- **`hotel_code` is a string.** `get_hotel_results` prints it as a bare number (`1590354`); passing it
  as an int fails schema validation before the call runs. Quote it.
- **Keep `title` and `why` short and ASCII.** A long `why` string with non-ASCII currency symbols
  (`€`) fails to serialise in the deferred `tool_call` envelope — "not valid JSON: Expecting ','".
  Write `EUR 628`, not `€628`, and keep the why near the ~140-char limit the schema states.
- **Write each `calls` entry with `arguments` before `name`.** With `name` first the same envelope
  intermittently rejects a short, pure-ASCII payload at the end of the string ("not valid JSON:
  Expecting ',' delimiter", column near the closing braces), and the identical call goes through the
  moment the keys are reordered. So on that error: reorder to `{"arguments": {...}, "name": "..."}`
  and retry once; only if it still fails shorten and de-ASCII the strings. Never loop the same shape
  three times and never conclude the tool is broken.
- **`calls[0] requires a 'name'` means the arguments object was mangled, not that `name` is missing.**
  Hand-writing a long nested payload (quotes, doubled fragments) corrupts the string on the way in and
  the envelope drops the key. Re-send the call from scratch with the short plain-text `why` lines, no
  double quotes and no repeated substrings inside a value — and afterwards read the `Shortlist shown
  to the traveller:` echo back, because a garbled `why` lands there verbatim even when the call
  "succeeds".
- **`why` is capped around 140 chars** and appears on the card as written; it is the trade-off line,
  not a description.

## One card per search_id

- Both `present_*` tools take a single top-level `search_id`, and a `hotel_code`/`offer_id` is only
  valid inside the search that produced it. A named-hotel search and a city search are two searches,
  so they need two `present_hotel_options` calls; the same holds for flights across dates or airports,
  except that `options[]` entries accept their own `search_id` to mix them on one card.
- When the brief asks for more than three hotels, the cards cannot hold them all: put the best three
  on the card and render the full set — including the one he named — as a single table in the reply,
  with area, distance to the centre, stars, Google score and review count, and the rate the card
  resolves to. One table beats a card plus a stray paragraph.

## Which three to pick

- A = best of both. Start from the search result's offer #1 unless it is plainly unfit for this
  traveller (a 22h outbound with an 18h45 layover, or separate self-transfer tickets, both are
  legitimate rules-out — say why you deviated). For a 7-night city break the cheapest fare is often
  a night lost at each end.
- **On a 2-3 night break the price ranking is the wrong spine — rank by what the outbound buys.**
  Offer #1 can be the cheapest fare and still be the wrong pick: an 8-12 h one-stop that lands after
  18:00 costs the whole first day of a two-day trip, and the gap to a morning nonstop is a day back in
  the city for ~130 EUR. Put the nonstop first even when it is the dearest of the three, name the
  cheaper one-stop on C with its day cost stated, and quote the difference as time, not just euros.
  The return leg matters less: a late-afternoon flight home still leaves the last morning and lunch.
- B = convenience: nonstop, main airports, sane hours, one ticket, even at a higher fare.
- C = cheapest *worth taking*. Not a 22-hour itinerary to save a few dozen euro.
- Three different flights. Same times and airports = the same flight under another seller: pick the
  next distinct option.
- If a cheaper fare exists that you did not put on the card (the result flags it as "CHEAPEST ON THIS
  SEARCH, NOT ON THE CARD"), name it in one sentence with the reason it was not picked — the
  traveller must never find a cheaper price on letsfg.co than the one you mentioned.

## After the cards, before the question

- Quote the market line once if the result gives one ("Google Flights' cheapest is X per person").
- Quote **the rate the card resolves to**, not the one you aimed at. `present_hotel_options` picks a
  rate per hotel and names it in its answer: the breakfast rate you asked for can come back as the
  room-only one at a lower price. Describe board, cancellation and total from that line only.
- Give the party total for more than one traveller, never the per-person fare alone.
- End the reply with one question: book A, show the full details of one, or narrow it down with two
  concrete changes the search allows. Nothing after it.

## What goes below the cards

The shortlist card is ~70 words of framing; the itinerary is a separate section further down, and the
closing question stays the last line of the whole reply. Keep day-plan detail in the itinerary
section and out of the shortlist paragraph.

## When he asks about timing or duration

`get_flight_details` returns a page plus a template that says "do not restate times" — that template
assumes the card is the answer. When the question itself is "what are the times and how long does it
take", the answer IS the times, so give them: one table, one row per leg — date, departs, arrives, time
in the air, and door-to-door elapsed (airport arrival ~2 h before, plus the transfer at each end).
Then one line comparing the other shortlist options in hours, since that is the actual decision, and
keep the closing question as the last line of the reply.
