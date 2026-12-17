#!/usr/bin/env python3
"""Propose one training week from the Strava + Apple Health stores.

  plan_week.py plan [--date YYYY-MM-DD] [--out DIR]
  plan_week.py publish --out DIR [--vault ...]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

HOME = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
STRAVA = HOME / "data" / "strava" / "activities.jsonl"
HEALTH = HOME / "data" / "health" / "daily.jsonl"
HT = HOME / "skills" / "apple-health-import" / "scripts" / "health_trends.py"

_spec = importlib.util.spec_from_file_location("ht", HT)
ht = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ht)

DAY = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
SPORT_LABEL = {"Crossfit": "CrossFit", "Rowing": "Rowing", "Ride": "Ride",
               "Walk": "Walk", "Hike": "Hike", "Workout": "Workout",
               "WeightTraining": "Weights", "Run": "Run"}


def load_activities() -> list[dict]:
    rows = []
    if not STRAVA.is_file():
        return rows
    for line in STRAVA.read_text().splitlines():
        if line.strip():
            rec = json.loads(line)
            if not rec.get("deleted"):
                rows.append(rec)
    return sorted(rows, key=lambda r: r.get("start_date_local") or "")


def week_of(d: date) -> date:
    return d - timedelta(days=d.weekday())


def iso_label(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def summarise(acts: list[dict], start: date, end: date) -> dict:
    sel = [a for a in acts if start.isoformat() <= (a["start_date_local"] or "")[:10] <= end.isoformat()]
    by_sport = defaultdict(lambda: {"n": 0, "min": 0.0, "load": 0.0})
    weekdays = defaultdict(Counter)
    for a in sel:
        sp = SPORT_LABEL.get(a.get("sport_type") or "?", a.get("sport_type") or "?")
        b = by_sport[sp]
        b["n"] += 1
        b["min"] += (a.get("moving_time") or 0) / 60
        b["load"] += a.get("suffer_score") or 0
        weekdays[sp][date.fromisoformat(a["start_date_local"][:10]).weekday()] += 1
    return {"sessions": len(sel), "by_sport": by_sport, "weekdays": weekdays,
            "load": sum(a.get("suffer_score") or 0 for a in sel),
            "minutes": sum((a.get("moving_time") or 0) for a in sel) / 60}


def recent_pace(acts: list[dict], weeks: int = 8) -> str | None:
    cut = (date.today() - timedelta(weeks=weeks)).isoformat()
    rows = [a for a in acts if (a.get("sport_type") == "Rowing")
            and (a["start_date_local"][:10] >= cut) and (a.get("distance") or 0) > 4000]
    if not rows:
        return None
    splits = sorted((a["moving_time"] or 0) / ((a["distance"] or 1) / 500) for a in rows)
    med = splits[len(splits) // 2]
    return f"{int(med // 60)}:{int(med % 60):02d}/500m"


def easy_hr(acts: list[dict]) -> tuple[int, int]:
    cut = (date.today() - timedelta(weeks=8)).isoformat()
    hrs = [a.get("average_heartrate") for a in acts
           if a.get("sport_type") == "Rowing" and (a["start_date_local"][:10] >= cut)
           and a.get("average_heartrate")]
    if not hrs:
        return (115, 130)
    lo = int(min(hrs)); hi = int(max(hrs))
    return (lo, max(lo + 8, hi))


def build_plan(acts: list[dict], health_rows: list[dict], flags: list[dict], anchor: date) -> dict:
    monday = week_of(anchor)
    if monday <= anchor:
        monday = monday + timedelta(days=7)
    sunday = monday + timedelta(days=6)

    last4 = summarise(acts, monday - timedelta(days=28), monday - timedelta(days=1))
    last1 = summarise(acts, monday - timedelta(days=7), monday - timedelta(days=1))
    last8 = summarise(acts, monday - timedelta(days=56), monday - timedelta(days=1))

    chronic_weekly = last4["load"] / max(1, len({week_of(date.fromisoformat(a["start_date_local"][:10]))
                                                  for a in acts
                                                  if (monday - timedelta(days=28)).isoformat()
                                                  <= a["start_date_local"][:10]
                                                  < monday.isoformat()}))
    level = "ALERT" if any(f["level"] == "ALERT" for f in flags) else (
        "WATCH" if any(f["level"] == "WATCH" for f in flags) else "OK")
    factor = {"ALERT": 0.80, "WATCH": 0.95, "OK": 1.05}[level]
    target_load = round(chronic_weekly * factor)

    cf = last8["by_sport"].get("CrossFit") or {"n": 0, "min": 0, "load": 0}
    ro = last8["by_sport"].get("Rowing") or {"n": 0, "min": 0, "load": 0}
    cf_per_week = max(2, round(cf["n"] / 8)) if cf["n"] else 3
    ro_per_week = max(1, round(ro["n"] / 8)) if ro["n"] else 1
    if level == "ALERT":
        cf_per_week = max(2, cf_per_week - 1)

    cf_days = [d for d, _ in last8["weekdays"].get("CrossFit", Counter()).most_common()]
    ro_days = [d for d, _ in last8["weekdays"].get("Rowing", Counter()).most_common()]
    cf_days = (cf_days or [0, 2, 4, 5])[:cf_per_week]
    ro_days = [d for d in (ro_days or [3, 6]) if d not in cf_days][:ro_per_week]
    if not ro_days:
        free = [d for d in range(7) if d not in cf_days]
        ro_days = free[:1]

    hard_days = sorted(cf_days)
    plan = []
    pace = recent_pace(acts)
    hr_lo, hr_hi = easy_hr(acts)
    cf_intents = ["strength", "threshold", "skill"]
    for i in range(7):
        d = monday + timedelta(days=i)
        if i in cf_days:
            intent = cf_intents[hard_days.index(i) % len(cf_intents)]
            if level == "ALERT":
                intent = "technique (intensity held)"
            plan.append({"date": d.isoformat(), "day": DAY[i], "session": "CrossFit",
                         "intent": intent,
                         "detail": ("class WOD, cap the metcon" if intent == "threshold"
                                    else "lift/skill first, then short metcon" if intent == "strength"
                                    else "skill work, keep breathing easy")})
        elif i in ro_days:
            plan.append({"date": d.isoformat(), "day": DAY[i], "session": "Rowing",
                         "intent": "easy",
                         "detail": f"45-60 min Z2, HR {hr_lo}-{hr_hi}" +
                                   (f", around {pace}" if pace else "")})
        else:
            plan.append({"date": d.isoformat(), "day": DAY[i], "session": "rest",
                         "intent": "recovery",
                         "detail": "walk if you feel like moving; no structured load"})
    return {"monday": monday, "sunday": sunday, "label": iso_label(monday),
            "last4": last4, "last1": last1, "last8": last8, "target_load": target_load,
            "chronic_weekly": round(chronic_weekly), "level": level, "flags": flags,
            "plan": plan, "cf_per_week": cf_per_week, "ro_per_week": ro_per_week}


def render(plan: dict, health_rows: list[dict]) -> str:
    f = ht.himp.fmt
    cur7 = {k: ht.window(health_rows, k, 7) for k in ("rhr", "hrv_ms", "sleep_asleep_h")}
    prev7 = {k: ht.window(health_rows, k, 7, 7) for k in ("rhr", "hrv_ms", "sleep_asleep_h")}
    level = plan["level"]
    fm = ["---", "type: training-plan", f"week: {plan['label']}",
          f"starts: {plan['monday'].isoformat()}", f"ends: {plan['sunday'].isoformat()}",
          f"target_load: {plan['target_load']}", f"recovery_status: {level}",
          f"rhr_7d: {f(cur7['rhr'],0)}", f"hrv_7d_ms: {f(cur7['hrv_ms'])}",
          f"sleep_7d_h: {f(cur7['sleep_asleep_h'],2)}",
          "sources: [strava, apple-health]", f"generated: {date.today().isoformat()}",
          "tags: [sports-health, plan]", "---"]
    l1, l4 = plan["last1"], plan["last4"]
    mix1 = ", ".join(f"{k} {v['n']}" for k, v in l1["by_sport"].items()) or "none"
    out = fm + ["", f"# Week {plan['label']} — plan", "",
                f"Proposal over your coach's schedule, not a replacement of it.", "",
                "## Where you are", "",
                f"- Last week: {l1['sessions']} sessions, {l1['minutes']/60:.1f} h, load {round(l1['load'])} ({mix1}).",
                f"- Four-week mean: {plan['chronic_weekly']} load/week; the plan targets {plan['target_load']} "
                f"across {plan['cf_per_week']} CrossFit + {plan['ro_per_week']} row session(s).",
                f"- Recovery: resting HR {f(cur7['rhr'],0)} (prev {f(prev7['rhr'],0)}), "
                f"HRV {f(cur7['hrv_ms'])} ms (prev {f(prev7['hrv_ms'])}), "
                f"sleep {f(cur7['sleep_asleep_h'],2)} h → status **{level}**.",
                "",
                "No coach schedule on file: the days and session count below are inferred from your "
                "last 8 weeks. Send the coach's week and this note becomes deltas to it instead.", ""]
    if plan["flags"]:
        out += ["Flags feeding this week:", ""]
        out += [f"- {fl['level']}: {fl['metric']} — {fl['detail']}" for fl in plan["flags"]]
        out.append("")
    out += ["## The week", "", "| Day | Session | Intent | Detail |", "|---|---|---|---|"]
    for d in plan["plan"]:
        out.append(f"| {d['day']} {d['date'][5:]} | {d['session']} | {d['intent']} | {d['detail']} |")
    out += ["", "## Guardrails", ""]
    if level == "ALERT":
        out += ["- Volume is cut and intensity is held: no PR attempts and no extra metcons this week.",
                "- If the flags are still up on Wednesday, drop the second CrossFit session."]
    elif level == "WATCH":
        out += ["- One hard session counts as enough; the others stay at technique pace.",
                "- Keep the row strictly easy — it is the day that makes the hard days possible."]
    else:
        out += ["- Progressive overload is justified: add ~5 % to the main lift or one round to a metcon, not both.",
                "- Easy days stay easy so the hard days stay hard."]
    out += ["", "## What would change this plan", "",
            "- Resting HR up 5+ bpm or HRV down 20 % week over week → cut the hard session, keep the row.",
            "- Sleep under 5.5 h for three nights → move the long session later in the week.",
            "- Any chest pain, unusual breathlessness or fainting → stop and see a doctor, not me.", "",
            "## Notes", "", "<!-- free text, preserved verbatim on every rebuild -->"]
    return "\n".join(out) + "\n"


def cmd_plan(args) -> None:
    acts = load_activities()
    health_rows = ht.himp.joined(None, None)
    flags = ht.compute_flags(health_rows) if health_rows else []
    anchor = date.fromisoformat(args.date) if args.date else date.today()
    plan = build_plan(acts, health_rows, flags, anchor)
    outdir = Path(args.out)
    if getattr(args, "clean", False) and outdir.is_dir():
        for stale in outdir.glob("plan-*.md"):
            stale.unlink()
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"plan-{plan['label']}.md"
    target.write_text(render(plan, health_rows), encoding="utf-8")
    print(json.dumps({"note": target.name, "week": plan["label"],
                      "target_load": plan["target_load"], "status": plan["level"],
                      "sessions": [d["session"] for d in plan["plan"]]}, indent=2))


def cmd_publish(args) -> None:
    outdir = Path(args.out)
    vault = Path(args.vault)
    inbox = vault / "inbox" / "hermes"
    inbox.mkdir(parents=True, exist_ok=True)
    stamp = date.today().isoformat()
    now = __import__("datetime").datetime.now().strftime("%Y-%m-%d-%H%M")
    published = []
    for src in sorted(outdir.glob("plan-*.md")):
        content = src.read_text(encoding="utf-8")
        note = "\n".join([
            "---", "agent: hermes", f"date: {stamp}", "folder: sports-health",
            f"project: {src.stem}", "type: status", "---",
            f"- Weekly training plan {src.stem.replace('plan-', '')} from Strava load + Apple Health recovery.",
            "- Generated: change it in the note body only if the coach's schedule overrides it.",
            "", f"## Proposed content for `memory/sports-health/{src.name}`", "", content])
        slug = src.name
        existing = sorted(inbox.glob(f"*-{slug}"))
        dest = existing[-1] if existing else inbox / f"{now}-{slug}"
        if dest.exists() and dest.read_text(encoding="utf-8") == note:
            continue
        dest.write_text(note, encoding="utf-8")
        published.append(dest.name)
    print(json.dumps({"published": published}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan")
    pl.add_argument("--date")
    pl.add_argument("--clean", action="store_true", help="remove older plan files in the staging dir")
    pl.add_argument("--out", required=True)
    pb = sub.add_parser("publish")
    pb.add_argument("--out", required=True)
    pb.add_argument("--vault", default="/opt/data/obsidian-vault")
    a = ap.parse_args()
    {"plan": cmd_plan, "publish": cmd_publish}[a.cmd](a)


if __name__ == "__main__":
    main()
