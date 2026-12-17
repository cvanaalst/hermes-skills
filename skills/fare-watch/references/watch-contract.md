# Fare-watch contract — what has to be identical between checks

A watch is only meaningful if two checks look at the same thing. Fix these once at
`add` time and keep them:

| Field | Example | Why it matters |
|---|---|---|
| Route | `BRU-ARN` (airport codes, both ways) | "Stockholm" is three airports |
| Dates | `2027-02-14..2027-02-21` | ±1 day changes the fare by half |
| Travellers | 2 adults | fares are per person |
| Cabin / bag | economy, 1 checked bag each | hand-baggage fares are not comparable |
| Basis | total for the booking, all fees in | per-person vs total mixed = a false 50 % drop |
| Currency | EUR | convert once, at the same day's rate, and say so |
| Source | LetsFG, airline site, OTA | OTA prices exclude seat/bag |

## Checklist before recording

1. Same route, same dates, same travellers, same bag — or it is a new watch.
2. Price includes taxes and the bag; fees added later are named.
3. Source and check date in `--source` (`LetsFG 2026-12-17`).
4. Currency explicit; if converted, state the rate date.
5. "Unavailable" is a valid record — say blocked/sold out, never fill in a number.

## When the numbers move

- `record` prints the % against the last check and against the baseline; it alerts on
  target hit or a ≥5 % drop. Do not alert on a 2 % move.
- A rise is worth one line only if it crosses the target in the wrong direction
  ("now 279, was 239 — target 250 no longer reachable at this site").
- `--check-by` is the date by which the decision must be made (usually the point where a
  fare stops being worth waiting for). After it, the re-check prompt must say so.
