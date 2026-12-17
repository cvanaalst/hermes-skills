#!/usr/bin/env python3
"""Template: build a race-time simulator workbook from a published segment breakdown.

Copy this file next to your work, fill RACE / SEGMENTS / PAGE_TOTAL / QUANTITIES / DEFAULTS,
then call build(DEFAULTS, QUANTITIES). openpyxl only, no other dependency.

Why this shape:
  * the reference run's per-unit rates seed the calculator, so the default state reproduces it;
  * every calculated cell is a formula, so Chris can edit inputs and watch the total move;
  * the sensitivity grid references the calculator's helper cells (live, not a static snapshot).

Verify after running: load the workbook back, print each formula string, and recompute the total
in plain Python from DEFAULTS — openpyxl writes formulas but never evaluates them.
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

OUT = Path("race_simulator.xlsx")

RACE = {
    "name": "<event> — <division>, <category>",
    "date": "YYYY-MM-DD",
    "reference": "<athlete>, bib <n>, <event>, official total 00:00:00",
    "source": "<results URL>",
}

# (segment label, kind, seconds) in race order — kinds: Run / Transition / Workout
SEGMENTS = [
    ("1st run", "Run", 240),
    ("To W1", "Transition", 29),
    # ...
]
RANKS = [None] * len(SEGMENTS)
PAGE_TOTAL = 5532  # official total in seconds; annotate the reconciliation gap on Read me

# Race prescriptions. One key per modelled unit — do NOT reuse "m" for the sled and the
# rower: the distances differ and a shared key silently gives the sled 1000 m.
QUANTITIES = {
    "run_km": 2.4,
    "bike_kcal": 80,
    "sled_m": 90,
    "stepups_reps": 100,
    "situps_reps": 100,
    "row_m": 1000,
    "devil_reps": 25,          # assumed when the race does not publish it — label it
    "ski_m": 1000,
    "yokes": 24,
    "transitions": 7,
}

# Seed every default from the reference run's own rates, e.g.
#   "run_min_km": runs_seconds / 60 / 2.4,
#   "bike_kcal_min": 80 / (bike_seconds / 60),
#   "sled_s_m": sled_seconds / 90,
#   "stepup_s_rep": stepups_seconds / 100,
#   "situp_s_rep": situps_seconds / 100,
#   "row_s_500": row_seconds / 2,
#   "devil_s_rep": devil_seconds / 25,
#   "ski_s_500": ski_seconds / 2,
#   "sandbag_s_yoke": sandbag_seconds / 24,
#   "transition_s": transitions_seconds / 7,
DEFAULTS: dict[str, float] = {}

# (label, model text, default key, quantity key, input unit, seconds formula, quantity used)
# {r} is the calculator row, {q} is QUANTITIES[key].
CALC_ROWS = [
    ("Run pace", "minutes per km across all runs", "run_min_km", "run_km", "min/km",
     "=ROUND(C{r}*60*{q},0)", 1),
    ("Echo bike", "target kcal at your kcal/min", "bike_kcal_min", "bike_kcal", "kcal/min",
     "=ROUND({q}/C{r}*60,0)", 0),
    ("Seated sled pull", "metres at your s per metre", "sled_s_m", "sled_m", "s/m",
     "=ROUND({q}*C{r},0)", 0),
    ("Step-ups", "reps at your s per rep", "stepup_s_rep", "stepups_reps", "s/rep",
     "=ROUND({q}*C{r},0)", 0),
    ("Sit-ups", "reps at your s per rep", "situp_s_rep", "situps_reps", "s/rep",
     "=ROUND({q}*C{r},0)", 0),
    ("Row", "metres at your s per 500 m", "row_s_500", "row_m", "s/500 m",
     "=ROUND({q}/500*C{r},0)", 0),
    ("Devil press", "reps at your s per rep", "devil_s_rep", "devil_reps", "s/rep",
     "=ROUND({q}*C{r},0)", 0),
    ("Ski", "metres at your s per 500 m", "ski_s_500", "ski_m", "s/500 m",
     "=ROUND({q}/500*C{r},0)", 0),
    ("Sandbag", "yokes at your s per yoke", "sandbag_s_yoke", "yokes", "s/yoke",
     "=ROUND({q}*C{r},0)", 0),
    ("Transitions", "count at your s each", "transition_s", "transitions", "s each",
     "=ROUND({q}*C{r},0)", 0),
]

HDR_FILL = PatternFill("solid", fgColor="1F2937")
HDR_FONT = Font(bold=True, color="FFFFFF")
IN_FILL = PatternFill("solid", fgColor="FFF4CC")
THIN = Side(style="thin", color="D0D5DD")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def mmss(s: int) -> str:
    return f"{s // 60}:{s % 60:02d}"


def header(ws, row, labels, widths=None):
    for i, label in enumerate(labels, start=1):
        c = ws.cell(row=row, column=i, value=label)
        c.fill, c.font = HDR_FILL, HDR_FONT
        c.alignment = Alignment(horizontal="center", wrap_text=True)
        c.border = BORDER
    for i, w in enumerate(widths or [], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build(defaults: dict, quantities: dict) -> None:
    wb = Workbook()

    ws = wb.active
    ws.title = "Read me"
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 108
    notes = [
        ("Race modelled",
         f"{RACE['name']} — {RACE['date']}. Check where the reference athlete placed: "
         "a last-place run is a floor to beat, not a target."),
        ("Reference run", RACE["reference"]),
        ("Source", RACE["source"]),
        ("Reconciliation",
         "Live pages round their category subtotals, so runs+workouts+transitions can differ "
         "from the segment list and from the official total by a few seconds. The segment list "
         "is the atomic truth; the official total gets its own cell."),
        ("Assumptions",
         "Any rep count the race does not publish is an assumption and is labelled as such in "
         "the input unit."),
        ("How to use",
         "Change only the yellow cells; the total and every formula update."),
    ]
    for r, (a, b) in enumerate(notes, start=2):
        ws.cell(row=r, column=1, value=a).font = Font(bold=True)
        c = ws.cell(row=r, column=2, value=b)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = 30

    ws = wb.create_sheet("Reference run")
    header(ws, 1, ["#", "Segment", "Type", "Time", "Seconds", "Cumulative", "Rank", "Share"],
           [5, 34, 12, 10, 10, 12, 8, 10])
    total_all = sum(s[2] for s in SEGMENTS)
    for i, ((name, kind, secs), rank) in enumerate(zip(SEGMENTS, RANKS), start=2):
        ws.cell(row=i, column=1, value=i - 1)
        ws.cell(row=i, column=2, value=name)
        ws.cell(row=i, column=3, value=kind)
        ws.cell(row=i, column=4, value=mmss(secs))
        ws.cell(row=i, column=5, value=secs)
        ws.cell(row=i, column=6, value=f"=E{i}" if i == 2 else f"=F{i-1}+E{i}")
        ws.cell(row=i, column=7, value=rank or "—")
        ws.cell(row=i, column=8, value=secs / total_all).number_format = "0.0%"
    tail = len(SEGMENTS) + 2
    ws.cell(row=tail, column=2, value="TOTAL (segments)").font = Font(bold=True)
    ws.cell(row=tail, column=4, value=mmss(total_all)).font = Font(bold=True)
    ws.cell(row=tail, column=5, value=total_all).font = Font(bold=True)
    ws.cell(row=tail + 1, column=2, value="Official total").font = Font(italic=True)
    ws.cell(row=tail + 1, column=4, value=mmss(PAGE_TOTAL)).font = Font(italic=True)
    ws.cell(row=tail + 1, column=5, value=PAGE_TOTAL).font = Font(italic=True)

    ws = wb.create_sheet("Calculator")
    header(ws, 1, ["Item", "Model", "Your input", "Unit", "Seconds", "Running total",
                   "vs reference (s)"], [30, 32, 14, 18, 12, 16, 18])
    for i, (label, model, key, qkey, unit, formula, _uses) in enumerate(CALC_ROWS, start=2):
        ws.cell(row=i, column=1, value=label)
        ws.cell(row=i, column=2, value=model)
        c = ws.cell(row=i, column=3, value=round(defaults[key], 2))
        c.fill = IN_FILL
        ws.cell(row=i, column=4, value=unit)
        ws.cell(row=i, column=5, value=formula.format(r=i, q=quantities[qkey]))
        ws.cell(row=i, column=6, value=f"=E{i}" if i == 2 else f"=F{i-1}+E{i}")
        ws.cell(row=i, column=7, value=f"=E{i}-{defaults.get('ref_' + key, 0)}")
    last = len(CALC_ROWS) + 1
    ws.cell(row=last + 1, column=1, value="PROJECTED TOTAL").font = Font(bold=True, size=12)
    ws.cell(row=last + 1, column=5, value=f"=F{last}").font = Font(bold=True, size=12)
    ws.cell(row=last + 1, column=6,
            value=f'=INT(F{last}/60)&":"&TEXT(MOD(F{last},60),"00")').font = Font(bold=True, size=12)
    ws.cell(row=last + 1, column=7, value=f"=F{last}-{PAGE_TOTAL}").font = Font(bold=True, size=12)
    ws.cell(row=last + 2, column=1, value="Reference total").font = Font(italic=True)
    ws.cell(row=last + 2, column=5, value=PAGE_TOTAL).font = Font(italic=True)
    ws.cell(row=last + 2, column=6, value=mmss(PAGE_TOTAL)).font = Font(italic=True)
    # helper cells so the sensitivity grid stays live
    ws.cell(row=1, column=11, value="Stations total (s)").font = Font(bold=True)
    ws.cell(row=1, column=12, value="=SUM(E3:E%d)" % (last - 1))
    ws.cell(row=2, column=11, value="Transitions (s)").font = Font(bold=True)
    ws.cell(row=2, column=12, value=f"=E{last}")
    ws.column_dimensions["K"].width = 18

    ws = wb.create_sheet("Sensitivity")
    factors = (0.85, 0.90, 1.00, 1.10, 1.20)
    header(ws, 1, ["Run pace (min/km) ↓ / stations →"] + [f"{f:.2f}×" for f in factors],
           [28, 10, 10, 10, 10, 12])
    for i, pace in enumerate((5.5, 6.0, 6.5, 7.0, 7.5), start=2):
        ws.cell(row=i, column=1, value=pace).number_format = "0.00"
        for j, f in enumerate(factors, start=2):
            expr = (f"($A{i}*60*{quantities['run_km']}+Calculator!$L$1*{f}+"
                    f"Calculator!$L$2)")
            ws.cell(row=i, column=j,
                    value=f'=INT({expr}/60)&":"&TEXT(MOD({expr},60),"00")')

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    if not DEFAULTS:
        raise SystemExit("fill SEGMENTS / QUANTITIES / DEFAULTS first, then call build(DEFAULTS, QUANTITIES)")
    build(DEFAULTS, QUANTITIES)
