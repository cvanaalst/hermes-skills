#!/usr/bin/env python3
"""Apple Health export -> daily store -> markdown/CSV, joined with the Strava log.

Usage
  health_import.py import --path export.json
  health_import.py report [--from YYYY-MM-DD --to YYYY-MM-DD]
  health_import.py render --out DIR
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

HOME = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
DATA = HOME / "data" / "health"
DAILY = DATA / "daily.jsonl"
STRAVA = HOME / "data" / "strava" / "activities.jsonl"


def _num(v):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return round(f, 2)


def _clock(ts: str | None) -> str | None:
    """'2026-11-01 23:20:47 +0000' -> '23:20' (wall clock; the offset is a lie)."""
    if not ts:
        return None
    return ts[11:16] if len(ts) >= 16 else None


def load_daily() -> dict[str, dict]:
    rows = {}
    if DAILY.is_file():
        for line in DAILY.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                rows[rec["date"]] = rec
    return rows


def save_daily(rows: dict[str, dict]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = DAILY.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for d in sorted(rows):
            fh.write(json.dumps(rows[d], ensure_ascii=False, sort_keys=True) + "\n")
    tmp.replace(DAILY)


def parse_export(path: Path) -> tuple[dict[str, dict], dict]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    secs = doc.get("sections") or {}
    out: dict[str, dict] = {}
    meta = {
        "contract": doc.get("contract"),
        "format": doc.get("formatVersion"),
        "preset": (doc.get("preset") or {}).get("name"),
        "range": doc.get("range"),
        "timezone": doc.get("timeZone"),
        "sections": sorted(k for k, v in secs.items() if v.get("available")),
    }

    def day(d):
        return out.setdefault(d, {"date": d})

    for row in secs.get("heart_rate", {}).get("days") or []:
        r = day(row["date"])
        r["hr_avg"] = _num(row.get("value"))
        r["hr_min"] = _num(row.get("min"))
        r["hr_max"] = _num(row.get("max"))
    for row in secs.get("hrv", {}).get("days") or []:
        r = day(row["date"])
        r["hrv_ms"] = _num(row.get("value"))
        r["hrv_min"] = _num(row.get("min"))
        r["hrv_max"] = _num(row.get("max"))
    for row in secs.get("resting_heart_rate", {}).get("days") or []:
        day(row["date"])["rhr"] = _num(row.get("value"))
    for row in secs.get("steps", {}).get("days") or []:
        day(row["date"])["steps"] = int(_num(row.get("value")) or 0)
    for row in secs.get("weight", {}).get("days") or []:
        day(row["date"])["weight_kg"] = _num(row.get("value"))
    for row in secs.get("sleep", {}).get("days") or []:
        r = day(row["date"])
        r["sleep_asleep_h"] = _num(row.get("asleep_hours"))
        r["sleep_core_h"] = _num(row.get("core_hours"))
        r["sleep_deep_h"] = _num(row.get("deep_hours"))
        r["sleep_rem_h"] = _num(row.get("rem_hours"))
        r["sleep_awake_h"] = _num(row.get("awake_hours"))
        bed, wake = _clock(row.get("bedtime")), _clock(row.get("wake_time"))
        r["sleep_bedtime"], r["sleep_wake"] = bed, wake
        # On days with two sleep records the app repeats bedtime as wake_time.
        # A window shorter than the measured sleep is impossible -> flag it.
        if bed and wake:
            mins = (int(wake[:2]) * 60 + int(wake[3:])) - (int(bed[:2]) * 60 + int(bed[3:]))
            if mins < 0:
                mins += 24 * 60
            measured = ((row.get("asleep_hours") or 0) + (row.get("awake_hours") or 0)) * 60
            if abs(mins - measured) > 120:
                r["sleep_window_flag"] = "ambiguous"
                r["sleep_wake"] = None
    for row in secs.get("workouts", {}).get("days") or []:
        r = day(row["date"])
        r["workouts"] = row.get("count")
        r["workout_minutes"] = _num(row.get("total_minutes"))
        r["workout_types"] = row.get("types")
    return out, meta


def _lead_clipped(rec: dict, base: dict) -> bool:
    """True when an export's first day is a fragment cut by the range start.

    The exporter starts its range mid-day, so the leading date can arrive with a
    sliver of sleep (bedtime == wake_time 16 min apart), a collapsed HRV spread
    and a fraction of the day's steps. Non-null merge would overwrite the full
    record an earlier export already stored for that date.
    """
    a, b = rec.get("sleep_asleep_h"), base.get("sleep_asleep_h")
    if a is not None and b and a < 1.0 and b > 3.0:
        return True
    hmax, hmin = rec.get("hrv_max"), rec.get("hrv_min")
    bmax, bmin = base.get("hrv_max"), base.get("hrv_min")
    if None not in (hmax, hmin, bmax, bmin) and (hmax - hmin) < 1.0 and (bmax - bmin) > 5.0:
        return True
    s, bs = rec.get("steps"), base.get("steps")
    if s is not None and bs and s < 0.5 * bs:
        return True
    return False


def cmd_import(args) -> None:
    path = Path(args.path)
    if not path.is_file():
        raise SystemExit(f"no such file: {path}")
    new, meta = parse_export(path)
    rows = load_daily()
    lead = (meta.get("range") or {}).get("start")
    skipped_lead = []
    for d, rec in new.items():
        base = rows.get(d, {"date": d})
        if d == lead and d in rows and _lead_clipped(rec, base):
            skipped_lead.append(d)
            continue
        for k, v in rec.items():
            if v is not None and v != "":
                base[k] = v
        rows[d] = base
    save_daily(rows)
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "last_import.json").write_text(json.dumps({
        **meta, "file": path.name,
        "imported_at": datetime.now().isoformat(timespec="seconds"),
        "days": len(new), "skipped_leading_partial": skipped_lead}, indent=2) + "\n")
    print(json.dumps({"file": path.name, "preset": meta["preset"], "range": meta["range"],
                      "days_in_export": len(new), "days_in_store": len(rows),
                      "skipped_leading_partial": skipped_lead,
                      "sections": meta["sections"]}, indent=2))


def load_strava() -> dict[str, dict]:
    out = defaultdict(lambda: {"sessions": 0, "load": 0.0, "minutes": 0.0, "sports": set()})
    if not STRAVA.is_file():
        return {}
    for line in STRAVA.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("deleted"):
            continue
        d = (rec.get("start_date_local") or "")[:10]
        b = out[d]
        b["sessions"] += 1
        b["load"] += rec.get("suffer_score") or 0
        b["minutes"] += (rec.get("moving_time") or 0) / 60
        b["sports"].add(rec.get("sport_type") or "?")
    return out


def joined(start: str | None, end: str | None) -> list[dict]:
    health = load_daily()
    strava = load_strava()
    out = []
    for d in sorted(health):
        if start and d < start:
            continue
        if end and d > end:
            continue
        rec = dict(health[d])
        s = strava.get(d, {"sessions": 0, "load": 0.0, "minutes": 0.0, "sports": set()})
        rec["sessions"] = s["sessions"]
        rec["load"] = int(round(s["load"]))
        rec["train_min"] = int(round(s["minutes"]))
        rec["sports"] = ", ".join(sorted(s["sports"]))
        out.append(rec)
    return out


def fmt(v, nd=1, dash="—"):
    return dash if v is None else f"{v:.{nd}f}"


def moving(rows: list[dict], key: str, window: int = 7):
    vals = [r.get(key) for r in rows]
    out = []
    for i in range(len(vals)):
        chunk = [v for v in vals[max(0, i - window + 1): i + 1] if v is not None]
        out.append(round(sum(chunk) / len(chunk), 1) if chunk else None)
    return out


def cmd_report(args) -> None:
    rows = joined(getattr(args, "start", None), getattr(args, "end", None))
    if not rows:
        sys.exit("no health data in the store yet")
    print(f"{len(rows)} days  {rows[0]['date']} .. {rows[-1]['date']}")
    hdr = (f"{'date':11} {'rhr':>4} {'hrv':>5} {'sleep':>6} {'bed':>5} {'wake':>5} "
           f"{'steps':>6} {'kg':>6} {'sess':>4} {'load':>4} {'min':>4}")
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r['date']:11} {fmt(r.get('rhr'),0):>4} {fmt(r.get('hrv_ms'),1):>5} "
              f"{fmt(r.get('sleep_asleep_h'),2):>6} {r.get('sleep_bedtime') or '—':>5} "
              f"{r.get('sleep_wake') or '—':>5} {str(r.get('steps') or '—'):>6} "
              f"{fmt(r.get('weight_kg'),1):>6} {r.get('sessions',0):>4} "
              f"{r.get('load',0):>4} {r.get('train_min',0):>4}")


def week_key(d: str) -> str:
    y, w, _ = date.fromisoformat(d).isocalendar()
    return f"{y}-W{w:02d}"


def health_note(period: str, rows: list[dict], generated: str) -> str:
    rhr = [r.get("rhr") for r in rows if r.get("rhr")]
    hrv = [r.get("hrv_ms") for r in rows if r.get("hrv_ms")]
    slp = [r.get("sleep_asleep_h") for r in rows if r.get("sleep_asleep_h")]
    wt = [r.get("weight_kg") for r in rows if r.get("weight_kg")]
    stp = [r.get("steps") for r in rows if r.get("steps")]
    avg = lambda xs: round(sum(xs) / len(xs), 1) if xs else None
    fm = ["---", "type: health-log", f"period: {period}", "period_kind: month",
          f"days: {len(rows)}", f"rhr_avg: {avg(rhr)}", f"hrv_avg_ms: {avg(hrv)}",
          f"sleep_avg_h: {avg(slp)}", f"weight_first_kg: {wt[0] if wt else None}",
          f"weight_last_kg: {wt[-1] if wt else None}",
          f"steps_avg: {int(avg(stp)) if stp else None}",
          "sources: [apple-health, strava]", f"generated: {generated}",
          f"tags: [sports-health, health, {period[:4]}]", "---"]
    out = fm + ["", f"# Health — {date.fromisoformat(period + '-01').strftime('%B %Y')}", "",
                f"{len(rows)} days. Resting HR {avg(rhr)}, HRV {avg(hrv)} ms, sleep {avg(slp)} h, "
                f"weight {wt[0] if wt else '—'} → {wt[-1] if wt else '—'} kg. "
                "Training load is joined from [[sports-health/overview]].", "",
                "| Date | RHR | HRV ms | Sleep h | Bed | Wake | Deep | REM | Steps | kg | Sessions | Load |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append("| {d} | {rhr} | {hrv} | {sl} | {bed} | {wake} | {deep} | {rem} | {stp} | {kg} | {n} | {load} |".format(
            d=r["date"], rhr=fmt(r.get("rhr"), 0), hrv=fmt(r.get("hrv_ms")),
            sl=fmt(r.get("sleep_asleep_h"), 2), bed=r.get("sleep_bedtime") or "—",
            wake=r.get("sleep_wake") or "—", deep=fmt(r.get("sleep_deep_h"), 2),
            rem=fmt(r.get("sleep_rem_h"), 2), stp=r.get("steps") or "—",
            kg=fmt(r.get("weight_kg"), 1), n=r.get("sessions", 0), load=r.get("load", 0)))
    weeks = defaultdict(list)
    for r in rows:
        weeks[week_key(r["date"])].append(r)
    out += ["", "## Weekly", "",
            "| Week | Days | RHR | HRV ms | Sleep h | Steps | Sessions | Load | Train h |",
            "|---|---|---|---|---|---|---|---|---|"]
    for wk in sorted(weeks):
        rs = weeks[wk]
        g = lambda k: [x.get(k) for x in rs if x.get(k)]
        out.append("| {w} | {n} | {rhr} | {hrv} | {sl} | {st} | {se} | {lo} | {tr} |".format(
            w=wk, n=len(rs), rhr=fmt(avg(g('rhr')), 0), hrv=avg(g('hrv_ms')),
            sl=avg(g('sleep_asleep_h')), st=int(avg(g('steps')) or 0),
            se=sum(x.get('sessions', 0) for x in rs), lo=sum(x.get('load', 0) for x in rs),
            tr=round(sum(x.get('train_min', 0) for x in rs) / 60, 1)))
    rhr7, hrv7, slp7 = moving(rows, "rhr"), moving(rows, "hrv_ms"), moving(rows, "sleep_asleep_h")
    out += ["", "## 7-day rolling", "", "| Date | RHR | HRV ms | Sleep h |", "|---|---|---|---|"]
    for i, r in enumerate(rows):
        out.append(f"| {r['date']} | {fmt(rhr7[i],0)} | {fmt(hrv7[i])} | {fmt(slp7[i],2)} |")
    out += ["", "## Notes", "",
            "Values are device measurements, not diagnoses. One bad night means nothing; "
            "multi-day shifts in the rolling averages are what to look at.", "",
            "<!-- free text, preserved verbatim on every rebuild -->"]
    return "\n".join(out) + "\n"


def health_csv(rows: list[dict]) -> str:
    cols = ["date", "rhr", "hrv_ms", "hrv_min", "hrv_max", "hr_avg", "hr_min", "hr_max",
            "sleep_asleep_h", "sleep_deep_h", "sleep_core_h", "sleep_rem_h", "sleep_awake_h",
            "sleep_bedtime", "sleep_wake", "sleep_window_flag", "steps", "weight_kg",
            "sessions", "train_min", "load", "sports"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k) for k in cols})
    return buf.getvalue()


def cmd_render(args) -> None:
    rows = joined(None, None)
    if not rows:
        sys.exit("no health data in the store yet")
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    generated = datetime.now().strftime("%Y-%m-%d")
    months = defaultdict(list)
    for r in rows:
        months[r["date"][:7]].append(r)
    for period, mrows in sorted(months.items()):
        (outdir / f"health-{period}.md").write_text(health_note(period, mrows, generated),
                                                    encoding="utf-8")
    (outdir / "health-all.csv").write_text(health_csv(rows), encoding="utf-8")
    print(json.dumps({"staged": len(months) + 1, "months": sorted(months),
                      "days": len(rows), "out": str(outdir)}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    im = sub.add_parser("import")
    im.add_argument("--path", required=True)
    rp = sub.add_parser("report")
    rp.add_argument("--from", dest="start")
    rp.add_argument("--to", dest="end")
    rn = sub.add_parser("render")
    rn.add_argument("--out", required=True)
    a = ap.parse_args()
    {"import": cmd_import, "report": cmd_report, "render": cmd_render}[a.cmd](a)


if __name__ == "__main__":
    main()
