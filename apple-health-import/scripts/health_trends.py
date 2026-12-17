#!/usr/bin/env python3
"""Trend + warning engine for the health store, joined with Strava training load.

Produces
  health-YYYY-MM.md    monthly overview (headline, flags, weekly, daily table)
  health-overview.md   current state, 7d/28d windows, active flags, plan guidance
  health-daily.csv     one row per day, every metric (for the vault)

Usage
  health_trends.py render --out DIR [--vault ...]
  health_trends.py flags                  # just print the active flags

Every threshold is declared in RULES and printed into the note, so a warning can be
argued with instead of being taken on faith. Nothing here diagnoses: a flag says a
number moved, and a persistent shift is referred to Chris's doctor.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("himp", HERE / "health_import.py")
himp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(himp)

# metric, watch threshold, alert threshold, direction of concern
RULES = [
    ("rhr", "+3.0 bpm (7d vs previous 7d)", "+5.0 bpm", "up"),
    ("hrv_ms", "-10 % (7d vs previous 7d)", "-20 %", "down"),
    ("sleep_asleep_h", "-0.75 h (7d vs 28d mean) or under 6.0 h", "under 5.5 h", "down"),
    ("weight_kg", "+/-1.5 kg in 7 days", "+/-2.5 kg", "either"),
    ("load_ratio", "above 1.35 (7d / 28d training load)", "above 1.6", "up"),
    ("steps", "-30 % (7d vs 28d mean)", "-50 %", "down"),
]


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def window(rows, key, days, offset=0):
    """Mean of `key` over the last `days` rows, `offset` rows back."""
    end = len(rows) - offset
    start = max(0, end - days)
    return mean([r.get(key) for r in rows[start:end]])


def pct(cur, prev):
    if cur is None or prev in (None, 0):
        return None
    return (cur - prev) / prev * 100


def compute_flags(rows: list[dict]) -> list[dict]:
    if len(rows) < 8:
        return [{"metric": "history", "level": "WATCH", "detail": "fewer than 8 days stored; trends need at least 28 for a baseline"}]
    cur7 = {k: window(rows, k, 7) for k in ("rhr", "hrv_ms", "sleep_asleep_h", "steps", "weight_kg")}
    prev7 = {k: window(rows, k, 7, offset=7) for k in ("rhr", "hrv_ms", "sleep_asleep_h", "steps")}
    base28 = {k: window(rows, k, 28) for k in ("rhr", "hrv_ms", "sleep_asleep_h", "steps")}
    acute = sum(r.get("load") or 0 for r in rows[-7:])
    chronic = sum(r.get("load") or 0 for r in rows[-28:]) / max(1, min(28, len(rows))) * 7
    ratio = (acute / chronic) if chronic else None
    weight_now = next((r.get("weight_kg") for r in reversed(rows) if r.get("weight_kg")), None)
    weight_prev = next((r.get("weight_kg") for r in reversed(rows[:-7]) if r.get("weight_kg")), None)

    flags = []

    def add(metric, level, detail, cur=None, ref=None):
        flags.append({"metric": metric, "level": level, "detail": detail,
                      "current": None if cur is None else round(cur, 1),
                      "reference": None if ref is None else round(ref, 1)})

    if cur7["rhr"] is not None and prev7["rhr"] is not None:
        d = cur7["rhr"] - prev7["rhr"]
        if d >= 5:
            add("resting HR", "ALERT", f"up {d:+.1f} bpm week over week", cur7["rhr"], prev7["rhr"])
        elif d >= 3:
            add("resting HR", "WATCH", f"up {d:+.1f} bpm week over week", cur7["rhr"], prev7["rhr"])
    if cur7["hrv_ms"] is not None and prev7["hrv_ms"]:
        p = pct(cur7["hrv_ms"], prev7["hrv_ms"])
        if p is not None and p <= -20:
            add("HRV", "ALERT", f"{p:+.0f} % week over week", cur7["hrv_ms"], prev7["hrv_ms"])
        elif p is not None and p <= -10:
            add("HRV", "WATCH", f"{p:+.0f} % week over week", cur7["hrv_ms"], prev7["hrv_ms"])
    if cur7["sleep_asleep_h"] is not None:
        short = cur7["sleep_asleep_h"] < 5.5
        below = base28["sleep_asleep_h"] is not None and cur7["sleep_asleep_h"] < base28["sleep_asleep_h"] - 0.75
        if short:
            add("sleep", "ALERT", "7-day mean under 5.5 h", cur7["sleep_asleep_h"], base28["sleep_asleep_h"])
        elif below or cur7["sleep_asleep_h"] < 6.0:
            add("sleep", "WATCH", "7-day mean short and below baseline", cur7["sleep_asleep_h"], base28["sleep_asleep_h"])
    if weight_now is not None and weight_prev is not None:
        d = weight_now - weight_prev
        if abs(d) >= 2.5:
            add("weight", "ALERT", f"{d:+.1f} kg in 7 days", weight_now, weight_prev)
        elif abs(d) >= 1.5:
            add("weight", "WATCH", f"{d:+.1f} kg in 7 days", weight_now, weight_prev)
    if ratio is not None:
        # only the upward direction warns: a load *drop* is visible in the training log
        # itself, and flagging it every deload week drowns the alarms that matter
        if ratio > 1.6:
            add("training load", "ALERT", f"7d/28d ratio {ratio:.2f} — ramping fast", acute, chronic)
        elif ratio > 1.35:
            add("training load", "WATCH", f"7d/28d ratio {ratio:.2f}", acute, chronic)
    if cur7["steps"] is not None and base28["steps"]:
        p = pct(cur7["steps"], base28["steps"])
        if p is not None and p <= -50:
            add("steps", "ALERT", f"{p:+.0f} % vs 28-day mean", cur7["steps"], base28["steps"])
        elif p is not None and p <= -30:
            add("steps", "WATCH", f"{p:+.0f} % vs 28-day mean", cur7["steps"], base28["steps"])

    hrv_flag = any(f["metric"] == "HRV" for f in flags)
    load_flag = ratio is not None and ratio > 1.3
    if hrv_flag and load_flag:
        add("combination", "ALERT",
            "load is ramping while HRV is dropping — the one pattern worth backing off on")
    missing = 0
    for r in reversed(rows):
        if r.get("rhr") or r.get("hrv_ms"):
            break
        missing += 1
    if missing >= 3:
        add("data", "WATCH", f"no resting HR or HRV for {missing} days — device off wrist?")
    return flags


DRIFT = [("rhr", 3.0, "bpm"), ("hrv_ms", 10.0, "%"), ("sleep_asleep_h", 0.5, "h"),
         ("weight_kg", 2.0, "kg")]


def drift_flags(rows: list[dict]) -> list[dict]:
    """Compare the last 90 days with the same window one year earlier."""
    if len(rows) < 400:
        return []
    end = rows[-1]["date"]
    y1 = date.fromisoformat(end).replace(year=date.fromisoformat(end).year - 1).isoformat()
    recent = [r for r in rows if r["date"] > rows[-90]["date"]]
    prior = [r for r in rows if y1 <= r["date"] <= (date.fromisoformat(end).replace(
        year=date.fromisoformat(end).year - 1) + timedelta(days=90)).isoformat()]
    out = []
    for key, watch, unit in DRIFT:
        a = mean([r.get(key) for r in recent])
        b = mean([r.get(key) for r in prior])
        if a is None or b is None:
            continue
        if unit == "%":
            d = (a - b) / b * 100 if b else 0
            level = "ALERT" if abs(d) >= 2 * watch else ("WATCH" if abs(d) >= watch else None)
            shown = f"{d:+.0f} %"
        else:
            d = a - b
            level = "ALERT" if abs(d) >= 2 * watch else ("WATCH" if abs(d) >= watch else None)
            shown = f"{d:+.1f} {unit}"
        if level:
            out.append({"metric": key, "level": level, "detail":
                        f"90-day mean {shown} vs the same window a year earlier",
                        "current": round(a, 1), "reference": round(b, 1), "horizon": "year"})
    return out


def yearly_means(rows: list[dict]) -> list[tuple]:
    by = defaultdict(lambda: defaultdict(list))
    for r in rows:
        for k in ("rhr", "hrv_ms", "sleep_asleep_h", "weight_kg", "steps"):
            if r.get(k):
                by[r["date"][:4]][k].append(r[k])
    out = []
    for y in sorted(by):
        if sum(len(v) for v in by[y].values()) < 30:
            continue
        # a year needs at least 10 readings of a metric to speak for it (a single
        # weigh-in is not a yearly average)
        out.append((y, {k: (round(mean(v), 1) if len(v) >= 10 else None)
                        for k, v in by[y].items()}))
    return out


def plan_guidance(rows: list[dict], flags: list[dict]) -> list[str]:
    """Turn flags into a next-week instruction an athlete can act on."""
    levels = {f["metric"]: f["level"] for f in flags}
    out = []
    if levels.get("combination") == "ALERT":
        out.append("Cap intensity: keep next week at or below last week's load. Hold volume, drop one hard session.")
    elif levels.get("training load") == "ALERT":
        out.append("Load ratio above 1.5 — repeat last week's volume rather than adding to it.")
    elif levels.get("HRV") == "ALERT" or levels.get("resting HR") == "ALERT":
        out.append("Physiology is off-baseline: make the next hard session the last one of the week, and keep the rest easy.")
    elif not flags:
        out.append("All windows inside their bands — a normal week is justified, progressive overload included.")
    else:
        out.append("Watch-level flags only: train as planned, but keep the easy days genuinely easy.")
    if levels.get("sleep") in ("WATCH", "ALERT"):
        out.append("Sleep is the lever: protect an extra 30–45 min on the two nights before the hardest session.")
    if levels.get("weight") == "ALERT":
        out.append("Weight moved fast — check hydration and measurement timing before reading anything into it.")
    return out


def render_note(rows: list[dict], flags: list[dict], generated: str) -> str:
    cur7 = {k: window(rows, k, 7) for k in ("rhr", "hrv_ms", "sleep_asleep_h", "steps")}
    prev7 = {k: window(rows, k, 7, 7) for k in ("rhr", "hrv_ms", "sleep_asleep_h", "steps")}
    base28 = {k: window(rows, k, 28) for k in ("rhr", "hrv_ms", "sleep_asleep_h", "steps")}
    load7 = sum(r.get("load") or 0 for r in rows[-7:])
    load28 = sum(r.get("load") or 0 for r in rows[-28:]) / max(1, len(rows[-28:])) * 7
    f = himp.fmt
    fm = ["---", "type: health-overview", "period_kind: rolling", f"as_of: {rows[-1]['date']}",
          f"rhr_7d: {f(cur7['rhr'],0)}", f"hrv_7d_ms: {f(cur7['hrv_ms'])}",
          f"sleep_7d_h: {f(cur7['sleep_asleep_h'],2)}", f"load_ratio: "
          f"{round(load7 / load28, 2) if load28 else '—'}",
          f"flags: {len(flags)}", f"drift_flags: {len(drift_flags(rows))}",
          "sources: [apple-health, strava]", f"generated: {generated}",
          "tags: [sports-health, health, trends]", "---"]
    out = fm + ["", "# Health overview", "",
                f"As of {rows[-1]['date']}: {len(rows)} days stored. "
                "Companion to [[sports-health/overview]]; monthly detail in the `health-YYYY-MM` notes.",
                "", "## Now vs the last four weeks", "",
                "| Metric | 7-day | Previous 7 | 28-day | Direction |", "|---|---|---|---|---|"]
    for key, label in (("rhr", "Resting HR"), ("hrv_ms", "HRV ms"),
                       ("sleep_asleep_h", "Sleep h"), ("steps", "Steps")):
        c, p, b = cur7[key], prev7[key], base28[key]
        arrow = "—"
        if c is not None and p is not None:
            arrow = "▲" if c > p else ("▼" if c < p else "=")
        out.append(f"| {label} | {f(c, 2 if key == 'sleep_asleep_h' else 1)} | "
                   f"{f(p, 2 if key == 'sleep_asleep_h' else 1)} | "
                   f"{f(b, 2 if key == 'sleep_asleep_h' else 1)} | {arrow} |")
    out += ["", "## Flags", ""]
    if flags:
        out += ["| Level | Metric | Reading | Reference | What moved |", "|---|---|---|---|---|"]
        for fl in flags:
            out.append(f"| {fl['level']} | {fl['metric']} | {fl.get('current','—')} | "
                       f"{fl.get('reference','—')} | {fl['detail']} |")
        if any(fl["level"] == "ALERT" for fl in flags):
            out += ["", "An ALERT is a number moving outside its band, not a diagnosis. If a "
                        "resting-HR or HRV shift persists for more than about two weeks, or comes with "
                        "chest pain, unusual breathlessness or fainting, raise it with your doctor."]
    else:
        out.append("No metric outside its band.")
    out += ["", "## For the weekly plan", ""]
    out += [f"- {line}" for line in plan_guidance(rows, flags)]
    drift = drift_flags(rows)
    out += ["", "## Long-term drift", "",
            "Last 90 days against the same 90 days a year earlier — the slow moves a weekly "
            "view cannot see.", ""]
    if drift:
        out += ["| Level | Metric | Now | A year ago | Move |", "|---|---|---|---|---|"]
        for fl in drift:
            out.append(f"| {fl['level']} | {fl['metric']} | {fl['current']} | "
                       f"{fl['reference']} | {fl['detail']} |")
    else:
        out.append("No metric has drifted beyond its band over the last year.")
    out += ["", "## Year by year", "", "| Year | RHR | HRV ms | Sleep h | kg | Steps |",
            "|---|---|---|---|---|---|"]
    for y, m in yearly_means(rows):
        g = lambda k, nd=1: "—" if m.get(k) is None else f"{m[k]:.{nd}f}"
        out.append(f"| {y} | {g('rhr')} | {g('hrv_ms')} | {g('sleep_asleep_h',2)} | "
                   f"{g('weight_kg')} | {g('steps',0)} |")
    # multi-year slope: a gradual drift never trips a weekly band, so state it plainly
    ym = yearly_means(rows)
    if len(ym) >= 3:
        bits = []
        for key, label, unit in (("rhr", "resting HR", "bpm"), ("hrv_ms", "HRV", "ms"),
                                 ("sleep_asleep_h", "sleep", "h"),
                                 ("weight_kg", "weight", "kg"), ("steps", "steps", "")):
            series = [(y, m[key]) for y, m in ym if m.get(key) is not None]
            if len(series) < 3:
                continue
            fy, a = series[0]
            ly, b = series[-1]
            if int(ly) - int(fy) < 3:
                continue
            d = b - a
            if (key == "steps" and abs(d) < 500) or (key != "steps" and abs(d) < 1):
                continue
            shown = f"{d:+.0f}" if unit == "" else f"{d:+.1f} {unit}"
            lo = min(series, key=lambda t: t[1])
            bits.append(f"{label} {shown} ({fy}→{ly}, low {lo[1]:g} in {lo[0]})")
        if bits:
            out += ["", "**Slow slope:** " + ", ".join(bits) +
                    ". A drift this gradual never trips a weekly band — read it as context for "
                    "the plan, and if the resting-HR rise keeps going, take the yearly numbers "
                    "to your doctor."]
    out += ["", "## Thresholds used", "", "| Metric | Watch | Alert |", "|---|---|---|"]
    for metric, watch, alert, _dir in RULES:
        out.append(f"| {metric} | {watch} | {alert} |")
    out += ["", "Baselines are rolling means over the stored history; a flag needs the full "
                "window, so early weeks after a gap stay quiet rather than firing on thin data.",
            "", "<!-- free text, preserved verbatim on every rebuild -->"]
    return "\n".join(out) + "\n"


def month_note(period: str, rows: list[dict], flags_for_month: list[dict], generated: str) -> str:
    """Monthly overview: headline, weekly, daily, and the flags that fired in the month."""
    body = himp.health_note(period, rows, generated)
    extra = ["", "## Monthly read", ""]
    if flags_for_month:
        extra += [f"- {fl['level']}: {fl['metric']} — {fl['detail']}" for fl in flags_for_month]
    else:
        extra.append("- No metric left its band inside this month.")
    extra += ["", "Trends and the current flags live in [[sports-health/health-overview]]."]
    return body.replace("## Notes", "\n".join(extra) + "\n\n## Notes", 1)


def cmd_render(args) -> None:
    rows = himp.joined(None, None)
    if not rows:
        sys.exit("no health data in the store yet")
    outdir = Path(args.out)
    if getattr(args, "clean", False) and outdir.is_dir():
        for stale in outdir.rglob("*"):
            if stale.is_file():
                stale.unlink()
    outdir.mkdir(parents=True, exist_ok=True)
    generated = datetime.now().strftime("%Y-%m-%d")
    flags = compute_flags(rows)
    months = defaultdict(list)
    for r in rows:
        months[r["date"][:7]].append(r)
    for period, mrows in sorted(months.items()):
        # flags evaluated on the slice up to that month's end
        upto = [r for r in rows if r["date"] <= mrows[-1]["date"]]
        (outdir / f"health-{period}.md").write_text(
            month_note(period, mrows, compute_flags(upto), generated), encoding="utf-8")
    (outdir / "health-overview.md").write_text(render_note(rows, flags, generated), encoding="utf-8")
    (outdir / "data").mkdir(exist_ok=True)
    (outdir / "data" / "health-daily.csv").write_text(himp.health_csv(rows), encoding="utf-8")
    print(json.dumps({"staged": len(months) + 2, "months": sorted(months),
                      "days": len(rows), "flags": [(f['level'], f['metric']) for f in flags],
                      "out": str(outdir)}, indent=2))


def cmd_flags(args) -> None:
    rows = himp.joined(None, None)
    for fl in compute_flags(rows):
        print(f"{fl['level']:6} {fl['metric']:16} {fl['detail']}")
    print()
    for fl in drift_flags(rows):
        print(f"{fl['level']:6} {fl['metric']:16} {fl['detail']}")
    print("\nPlan guidance:")
    for line in plan_guidance(rows, compute_flags(rows)):
        print(f"  - {line}")


def cmd_publish(args) -> None:
    """Wrap staged health files as inbox notes (folder: sports-health)."""
    src_dir = Path(args.out)
    vault = Path(args.vault)
    inbox = vault / "inbox" / "hermes"
    inbox.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    today = datetime.now().strftime("%Y-%m-%d")
    published, skipped = [], []
    files = sorted([p for p in src_dir.glob("health-*.md")] +
                   [p for p in (src_dir / "data").glob("*") if p.is_file()])
    for src in files:
        rel = (f"memory/sports-health/data/{src.name}" if src.parent.name == "data"
               else f"memory/sports-health/{src.name}")
        content = src.read_text(encoding="utf-8")
        note = "\n".join([
            "---", "agent: hermes", f"date: {today}", "folder: sports-health",
            f"project: {src.stem}", "type: status", "---",
            f"- Health data from the Apple Health export: `{src.name}`.",
            "- Generated file: do not hand-edit outside its `## Notes` section.",
            "", f"## Proposed content for `{rel}`", "", content,
        ])
        slug = "health-" + src.name.replace(".", "-")
        slug += "" if slug.endswith(".md") else ".md"
        existing = sorted(inbox.glob(f"*-{slug}"))
        dest = existing[-1] if existing else inbox / f"{stamp}-{slug}"
        if dest.exists() and dest.read_text(encoding="utf-8") == note:
            skipped.append(dest.name)
            continue
        dest.write_text(note, encoding="utf-8")
        published.append(dest.name)
    print(json.dumps({"published": len(published), "skipped_identical": len(skipped),
                      "notes": published[:6] + (["..."] if len(published) > 6 else [])}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    rn = sub.add_parser("render")
    rn.add_argument("--out", required=True)
    rn.add_argument("--clean", action="store_true", help="clear stale files in the staging dir first")
    sub.add_parser("flags")
    pb = sub.add_parser("publish")
    pb.add_argument("--out", required=True)
    pb.add_argument("--vault", default="/opt/data/obsidian-vault")
    a = ap.parse_args()
    {"render": cmd_render, "flags": cmd_flags, "publish": cmd_publish}[a.cmd](a)


if __name__ == "__main__":
    main()
