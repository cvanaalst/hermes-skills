#!/usr/bin/env python3
"""Render a race-block skeleton for a dated race (Hyrox / endurance).

Sets the phase, the weekly load factor and the key session for every week between
today and the race. It does NOT write the sessions: the weekly-plan skill does that,
each week, from real Strava load and the health store.

Usage:
  block_plan.py --race 2027-05-16 [--today YYYY-MM-DD] [--out FILE] [--title "..."]
"""
from __future__ import annotations

import argparse
import datetime as dt
import math
import sys

# phase -> (load factor, focus, key session)
PHASES = {
    "Base":   (1.00, "aerobic base + station technique",
               "one long Z2 row + one strength/station circuit"),
    "Build":  (1.10, "threshold + race-pace stations",
               "one race-pace station circuit (2 rounds) + one threshold row"),
    "Peak":   (1.15, "race simulation",
               "one race simulation (half distance, then full in the next week)"),
    "Taper":  (0.60, "sharpen, do not build",
               "one short race-pace sharpener, then rest into the race"),
    "Race":   (0.35, "race week", "race — nothing hard before it"),
}


def allocate(weeks: int) -> list[str]:
    """Phase per week, earliest first. Rules keep taper honest for short runways."""
    if weeks <= 1:
        return ["Race"] * weeks
    if weeks == 2:
        return ["Taper", "Race"]
    if weeks <= 4:
        return ["Peak"] * (weeks - 2) + ["Taper", "Race"]
    if weeks <= 7:                       # 5-7 weeks: short build
        return ["Build"] * (weeks - 3) + ["Peak", "Taper", "Race"]
    if weeks <= 12:                      # up to a quarter
        build, peak = weeks - 4, 2
        return ["Build"] * build + ["Peak"] * peak + ["Taper", "Race"]
    base = weeks - 8
    return ["Base"] * base + ["Build"] * 4 + ["Peak"] * 2 + ["Taper", "Race"]


def rows(race: dt.date, today: dt.date) -> list[dict]:
    weeks = max(1, math.ceil((race - today).days / 7))
    phases = allocate(weeks)
    out = []
    for i, ph in enumerate(phases):
        start = today + dt.timedelta(days=7 * i)
        end = min(start + dt.timedelta(days=6), race)
        factor, focus, key = PHASES[ph]
        deload = "deload" if ph in ("Base", "Build") and (i + 1) % 4 == 0 else ""
        if deload:
            factor = 0.80
        out.append({"week": i + 1, "phase": ph, "start": start.isoformat(),
                    "end": end.isoformat(), "factor": factor, "focus": focus,
                    "key": key, "deload": deload})
    return out


def render(race: dt.date, today: dt.date, title: str) -> str:
    rs = rows(race, today)
    weeks = len(rs)
    days = (race - today).days
    lines = [f"# {title or 'Race block'} — race {race.isoformat()} ({weeks} weeks, {days} days)",
             "",
             "Phases: base (aerobic + stations) → build (threshold + race pace) → peak (simulation)"
             " → taper → race. The block sets the *frame*; the weekly-plan skill writes each week's"
             " sessions from real Strava load and the health store, one week at a time.",
             "",
             "| Wk | Dates | Phase | Load factor | Focus | Key session |",
             "|---|---|---|---|---|---|"]
    for r in rs:
        ph = r["phase"] + (" (deload)" if r["deload"] else "")
        lines.append(f"| {r['week']} | {r['start'][5:]} → {r['end'][5:]} | {ph} | "
                     f"{r['factor']:.2f} | {r['focus']} | {r['key']} |")
    lines += ["",
              "## How to use it",
              "- Load factor multiplies the 4-week mean weekly suffer score (weekly-plan rule): "
              "stay at the factor in Base/Build, and cap at it in Peak.",
              "- Never put a hard session on consecutive days, and never the day after the longest "
              "session. Rowing stays easy (Z2); CrossFit carries the intensity.",
              "- Each Sunday the weekly-plan skill plans the coming week against this factor and the "
              "gate thresholds (resting HR +3/+5 bpm, HRV −10/−20 %, sleep <6 h, load ratio 7d/28d "
              ">1.35 watch / >1.6 alert). If a gate fires, the week bends — the block does not.",
              "- Before the week race-runway starts, the race's movement standards must be in the "
              "vault as memory/sports-health/<race>-standards.md (weekly-plan: standards before "
              "planning). If they are not there, get them first.",
              "- Taper: cut volume, keep one sharpener early in the week; race week carries nothing "
              "hard.",
              ""]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--race", required=True, help="race date YYYY-MM-DD")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--title", default="")
    ap.add_argument("--out")
    a = ap.parse_args()
    race = dt.date.fromisoformat(a.race)
    today = dt.date.fromisoformat(a.today)
    if race < today:
        print("race date is in the past", file=sys.stderr)
        return 1
    text = render(race, today, a.title)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text + "\n")
        print(f"wrote {a.out} ({len(rows(race, today))} weeks)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
