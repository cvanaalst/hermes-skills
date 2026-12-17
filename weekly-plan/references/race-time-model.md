# Race time model — turning a live result into a simulator

Use when Chris asks how long a race will take him, or which stations decide the outcome. The
input is a published segment breakdown from a live results page; the output is a workbook whose
defaults reproduce that run, so any change Chris makes is measured against a real reference.

## Procedure

1. **Extract the segment list, not the summary.** Live results pages publish every segment in
   order (run → transition → station → transition → run …) with its own time. Those per-segment
   times are the atomic truth; the category subtotals (runs / workouts / transitions) are rounded
   and do not reconcile with them or with the official total. Carry the official total in a
   separate cell, note the discrepancy on a Read me sheet, and never "fix" one number to match
   the other.
2. **Convert the run into per-unit rates**, which is what makes it transferable: kcal/min on the
   bike, s/m on the sled, s/rep on step-ups and sit-ups, s/500 m on row and ski, s/yoke on the
   sandbag, s per transition. A rate can be compared with Chris's own numbers; a station time
   cannot.
3. **Seed the calculator with those rates.** The default state must reproduce the reference
   total (rounding to 2 decimals costs a few seconds — say so rather than hiding it). Then the
   `vs reference` column reads 0 everywhere at open and earns its meaning the moment he edits.
4. **Model each station by its published unit**, not by a guessed duration: distance → s/m or
   split, calories → kcal/min, reps → s/rep, course → reps × s/rep, transitions → count × s.
5. **Add a sensitivity grid** (run pace × station-speed factor) built from live formulas that
   reference the calculator's helper cells. A grid of hardcoded numbers silently stops tracking
   the inputs and is worse than no grid.
6. **Verify arithmetic independently.** openpyxl writes formulas but does not evaluate them, and
   LibreOffice may not be installed: recompute the same model in plain Python from the seeded
   defaults and check the total against the reference before delivering. Also load the workbook
   back and print every formula string to catch a mis-numbered cell reference.

## Reading the output back to training

- Bucket the reference run into runs / stations / transitions as shares of the total first. On
  the TYRUN course: stations 77 %, runs 19 %, transitions 4 % — the transitions are almost free,
  so practising them is worth little and station capacity is worth everything.
- Rank the stations by share, not by how hard they look. Three strength-endurance stations
  (devil press, sandbag over yoke, weighted step-ups) were 42 % of that race, while the four
  machines together were under 30 % and the sled pull sat mid-pack.
- **Check the reference athlete's placing before quoting his times as a target.** A 61st-of-62
  run is a floor to beat, not a benchmark to reach; say so plainly or the plan inherits a
  too-slow pacing assumption.

## Pitfalls

- A live page's "rank" column is per segment; a missing rank is not an error.
- Some rep counts are not published (“one rep at every line” over a course) — model them with an
  explicit assumption cell and label it as an assumption in the sheet, never as fact.
- Open weights and 60+ entry: published divisions are usually Scaled/Open/Pro with no age-group
  variant, so the Open standard applies — flag that it needs confirming at check-in rather than
  inventing a masters weight.
