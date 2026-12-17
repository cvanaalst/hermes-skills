---
name: fare-watch
description: "Watch a route's fare: dated history, target alerts."
version: 1.0.0
author: Chris van Aalst (Hermes Agent)
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [travel, fares, flights, price-watch, letsfg, atlas]
    category: travel
---

# Fare watch

The booking-side sibling of the trip plan: a route + date window + target price that is
checked on a cadence, with every price it has ever seen kept as dated history.

The agent fetches the price; this script keeps the book and decides whether it is worth
an alert. Structured price definitions, fees and refund rules belong in
`references/watch-contract.md`; the bookkeeping lives in `$HERMES_HOME/watches/<slug>.json`.

```bash
S="${HERMES_HOME}/skills/fare-watch/scripts/fare_watch.py"
python3 $S add    --slug bru-arn-feb27 --label "BRU→ARN 14–21 Feb 2027" \
                  --route "BRU-ARN" --dates "2027-02-14..2027-02-21" \
                  --target 250 --currency EUR --source letsfg \
                  --decision "book if <=250 total for 2" --check-by 2027-01-15
python3 $S record --slug bru-arn-feb27 --price 239 --source "LetsFG 2026-12-17"
python3 $S list
python3 $S show   --slug bru-arn-feb27
python3 $S retire --slug bru-arn-feb27 --reason "booked KLM 239"
```

## When to use

- Chris says "watch this flight / tell me if it drops / check it again next week".
- The trip-planner price re-check job runs (Tuesdays and Thursdays while a trip is open).
- A trip is booked — retire the watch with the price he paid.

## How a watch works

1. **Add it once, in the foreground**, with the target and the decision it informs. A
   watch with no target and no decision is not a watch — it is a wish. If Chris has not
   said the number, ask once ("at what price do you want to hear about it?").
2. **Record every check** — even when nothing changed: `record` appends a dated row to
   history, so "no change" is a fact with a timestamp, not silence.
3. **Alert only on a threshold** — price ≤ target, or a drop of ≥5 % against the last
   check. The script prints `ALERT …` when so; the reply carries only what moved.
4. **Retire it** when booked or abandoned; never leave a live watch on a finished trip.

## Rules

- **A price is a claim with a date.** Every `record` carries `--source` with where it was
  seen (`LetsFG 2026-12-17`, `KLM site …`). A price without a source is not recorded.
- **Same item every time**: same route (airport codes), same dates, same travellers, same
  bag/cabin assumptions. If the contract changes (dates move), add a new watch rather than
  recording incomparable prices into the old one.
- **All-in total, in the currency you compare.** Say whether the number is per person or
  for the booking; keep one basis per watch (put it in `--label`).
- **Never book, never pay** — this skill records prices and proposes; Chris books.
- No site scraping beyond what a normal check uses; when a site blocks the fetch, report
  "blocked" rather than a number. See `references/watch-contract.md` for the checklist.

## Report shape

- Threshold not met: `no change — 239 EUR on LetsFG (17 Dec), target 250, 3 checks` — or
  the target-minus-one-line when the price did move under 5 %.
- Alert: the price, the date checked, the source, how far under target, and the one
  action ("book now" is Chris's decision, not yours).
