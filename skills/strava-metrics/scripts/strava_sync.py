#!/usr/bin/env python3
"""Strava -> local store -> rendered markdown/CSV, for the sports-health vault notes.

Subcommands
  backfill --from YYYY-MM-DD [--to YYYY-MM-DD]   full (re)load of a date range into the store
  sync [--days N] [--prune]                      delta fetch from the store's last sync
  render [--from YYYY-MM-DD] [--to ...]          store -> staging dir (markdown + csv)
  publish [--from/--to]                          staging -> inbox notes in the obsidian vault

Layers
  raw   : data/strava/activities.jsonl   (one JSON object per activity, keyed by id)
  state : data/strava/state.json         (last_sync, newest_start, counts)
  stage : cache/strava-render/           (rendered files, rebuilt from raw every run)
  vault : written ONLY through inbox notes, never directly

The raw layer is the source of truth; every render is reproducible from it.
start_date_local in the Strava payload carries a bogus trailing 'Z' (it is local
wall-clock, not UTC) -- never convert it, just strip the Z.
"""
from __future__ import annotations

import argparse
import csv
import re
import importlib.util
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("strava_mod", HERE / "strava.py")
st = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(st)

HOME = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
DATA = HOME / "data" / "strava"
STORE = DATA / "activities.jsonl"
STATE = DATA / "state.json"
STAGE = HOME / "cache" / "strava-render"
VAULT = Path(os.environ.get("OBSIDIAN_VAULT_PATH") or "/opt/data/obsidian-vault")
VAULT_SUB = "memory/sports-health"

KEEP = (
    "id", "name", "sport_type", "type", "start_date", "start_date_local", "timezone",
    "utc_offset", "distance", "moving_time", "elapsed_time", "total_elevation_gain",
    "average_heartrate", "max_heartrate", "suffer_score", "average_watts", "max_watts",
    "kilojoules", "average_cadence", "average_speed", "max_speed", "device_name",
    "gear_id", "trainer", "manual", "private", "pr_count", "achievement_count",
    "location_city", "location_country", "workout_type", "has_heartrate", "elev_high",
    "elev_low", "description", "private_note", "calories",
)

SPORT_LABEL = {
    "Crossfit": "CrossFit", "Workout": "Workout", "Rowing": "Rowing", "Walk": "Walk",
    "Ride": "Ride", "EBikeRide": "E-bike", "Hike": "Hike", "Run": "Run",
    "VirtualRide": "Virtual ride", "Swim": "Swim", "WeightTraining": "Weights",
    "Yoga": "Yoga", "AlpineSki": "Ski", "IceSkate": "Skating",
    "TrailRun": "Trail run", "VirtualRun": "Virtual run", "Elliptical": "Elliptical",
}


# ---------------------------------------------------------------- raw layer

def load_store() -> dict[int, dict]:
    if not STORE.is_file():
        return {}
    out = {}
    for line in STORE.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        out[int(rec["id"])] = rec
    return out


def save_store(records: dict[int, dict]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    rows = sorted(records.values(), key=lambda r: (r.get("start_date_local") or "", int(r["id"])))
    tmp = STORE.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    tmp.replace(STORE)


def slim(rec: dict) -> dict:
    return {k: rec.get(k) for k in KEEP if k in rec}


def local_date(rec: dict) -> str:
    """YYYY-MM-DD from start_date_local, ignoring its bogus trailing Z."""
    raw = (rec.get("start_date_local") or "")[:19]
    return raw[:10]


def local_time(rec: dict) -> str:
    raw = (rec.get("start_date_local") or "")[:19]
    return raw[11:16] if len(raw) >= 16 else "—"


# ---------------------------------------------------------------- fetching

def _epoch(d: str) -> int:
    return int(datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def fetch_range(after: int, before: int, verbose: bool = True) -> list[dict]:
    """All activities with after <= start < before, paged. Respects 429."""
    out, page = [], 1
    while True:
        params = {"after": after, "before": before, "page": page, "per_page": 200}
        url = st.API + "/athlete/activities?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + st.access_token()})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    chunk = json.loads(r.read().decode())
                    usage = r.headers.get("x-ratelimit-usage")
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 3:
                    if verbose:
                        print("  rate limited, sleeping 90s", file=sys.stderr)
                    time.sleep(90)
                    continue
                raise SystemExit(f"HTTP {e.code} on {url}: {e.reason}")
        if verbose:
            print(f"  page {page}: {len(chunk)} activities (usage {usage})", file=sys.stderr)
        if not chunk:
            break
        out.extend(chunk)
        if len(chunk) < 200:
            break
        page += 1
    return out


def upsert(records: dict[int, dict], fetched: list[dict]) -> list[int]:
    changed = []
    for rec in fetched:
        rid = int(rec["id"])
        # merge: a summary payload has no description, so replacing wholesale
        # would delete what the detail fetch stored
        new = {**records.get(rid, {}), **slim(rec)}
        if records.get(rid) != new:
            records[rid] = new
            changed.append(rid)
    return changed


def write_state(records: dict[int, dict], last_sync: str | None = None) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    starts = [r.get("start_date_local") or "" for r in records.values()]
    state = {
        "last_sync_utc": last_sync or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "newest_start_local": max(starts) if starts else None,
        "oldest_start_local": min(starts) if starts else None,
        "activities": len(records),
    }
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def cmd_backfill(args) -> None:
    after = _epoch(args.start)
    # --to is inclusive of the whole day
    before = _epoch(args.end) + 86400 if args.end else int(time.time()) + 86400
    print(f"fetching {args.start} .. {args.end or 'now'}", file=sys.stderr)
    fetched = fetch_range(after, before)
    records = load_store()
    changed = upsert(records, fetched)
    save_store(records)
    write_state(records)
    print(json.dumps({
        "fetched": len(fetched), "new_or_changed": len(changed), "stored": len(records),
        "oldest": min(r["start_date_local"][:10] for r in records.values()),
        "newest": max(r["start_date_local"][:10] for r in records.values()),
    }, indent=2))


def fetch_detail(activity_id: int, attempts: int = 3) -> dict:
    url = f"{st.API}/activities/{activity_id}"
    for attempt in range(attempts):
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + st.access_token()})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < attempts - 1:
                time.sleep(90)
                continue
            raise
    raise SystemExit(f"could not fetch activity {activity_id}")


def usage_daily() -> int:
    """Today's read-usage count, or 0 if the header is unavailable."""
    req = urllib.request.Request(st.API + "/athlete/activities?per_page=1",
                                 headers={"Authorization": "Bearer " + st.access_token()})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            usage = r.headers.get("x-readratelimit-usage") or r.headers.get("x-ratelimit-usage") or ""
        short, daily = (usage.split(",") + ["0", "0"])[:2]
        return int(daily or 0)
    except Exception:
        return 0


def cmd_details(args) -> None:
    """Fetch the per-activity description (the text under the title) for stored sessions."""
    records = load_store()
    todo = [r for r in records.values() if not r.get("deleted") and "description" not in r]
    todo.sort(key=lambda r: r.get("start_date_local") or "", reverse=True)
    if not todo:
        print(json.dumps({"todo": 0, "fetched": 0, "remaining": 0, "note": "all descriptions stored"}))
        return
    used = usage_daily()
    budget = min(args.budget, max(0, 950 - used))
    print(f"{len(todo)} activities without a description; daily usage {used}; budget {budget}",
          file=sys.stderr)
    done, desc_count, failed = 0, 0, []
    for rec in todo:
        if done >= budget:
            break
        try:
            detail = fetch_detail(int(rec["id"]))
        except Exception as e:  # HTTPError/URLError -> skip, keep going
            failed.append({"id": rec["id"], "error": str(e)[:80]})
            time.sleep(args.sleep)
            continue
        merged = {**rec, **slim(detail)}
        if not merged.get("description") and not merged.get("private_note"):
            merged["description"] = ""
        records[int(rec["id"])] = merged
        if merged.get("description"):
            desc_count += 1
        done += 1
        if done % 25 == 0:
            save_store(records)
            write_state(records)
            print(f"  {done}/{budget} fetched, {desc_count} with text", file=sys.stderr)
        time.sleep(args.sleep)
    save_store(records)
    write_state(records)
    left = len([r for r in records.values() if not r.get("deleted") and "description" not in r])
    print(json.dumps({"todo": len(todo), "fetched": done, "with_description": desc_count,
                      "failed": len(failed), "remaining": left,
                      "failures": failed[:5]}, indent=2))


def cmd_export(args) -> None:
    """Merge descriptions (and private notes) from Strava's account export into the store.

    The export CSV is localised -- column names follow the account language, so
    columns are matched by prefix rather than by exact English names.
    """
    import zipfile
    path = Path(args.path)
    if not path.is_file():
        raise SystemExit(f"no such file: {path}")

    def read_csv_bytes() -> bytes:
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as zf:
                cand = [n for n in zf.namelist() if n.lower().endswith("activities.csv")]
                if not cand:
                    raise SystemExit("no activities.csv inside the archive")
                return zf.read(cand[0])
        return path.read_bytes()

    text = read_csv_bytes().decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    lowered = [h.strip().lower() for h in header]

    def col(prefixes: list[str]) -> int | None:
        for want in prefixes:
            for i, h in enumerate(lowered):
                if h.startswith(want):
                    return i
        return None

    c_id = col(["activiteits-id", "activity id"])
    c_desc = col(["beschrijving van activiteit", "activity description", "description"])
    c_note = col(["priv\u00e9notitie", "priv\u00e9 notitie", "private note"])
    c_name = col(["naam activiteit", "activity name"])
    if c_id is None or c_desc is None:
        raise SystemExit(f"could not find id/description columns in: {header[:6]}")

    records = load_store()
    matched = changed = with_text = 0
    missing = []
    for row in reader:
        if len(row) <= max(c_id, c_desc):
            continue
        try:
            rid = int(row[c_id])
        except (TypeError, ValueError):
            continue
        rec = records.get(rid)
        if rec is None:
            missing.append(rid)
            continue
        matched += 1
        desc = row[c_desc].replace("\r\n", "\n").strip()
        note = row[c_note].replace("\r\n", "\n").strip() if c_note is not None and len(row) > c_note else ""
        if desc:
            with_text += 1
        if rec.get("description", "") != desc or rec.get("private_note", "") != note:
            rec["description"] = desc
            rec["private_note"] = note
            rec["description_source"] = "account_export"
            changed += 1
    save_store(records)
    write_state(records)
    print(json.dumps({"matched": matched, "changed": changed, "with_description": with_text,
                      "not_in_store": len(missing), "missing_examples": missing[:5]}, indent=2))


def cmd_sync(args) -> None:
    records = load_store()
    if not records:
        raise SystemExit("store is empty -- run backfill first")
    if args.prune:
        after = _epoch(min(r["start_date_local"][:10] for r in records.values()))
    else:
        newest = max(r["start_date_local"] for r in records.values())
        after = _epoch(newest[:10]) - (args.days + 3) * 86400
    before = int(time.time()) + 86400
    print(f"sync window from {datetime.fromtimestamp(after, timezone.utc):%Y-%m-%d}", file=sys.stderr)
    fetched = fetch_range(after, before)
    changed = upsert(records, fetched)
    pruned = []
    if args.prune:
        live = {int(r["id"]) for r in fetched}
        for rid, rec in list(records.items()):
            if rid not in live and (rec.get("start_date_local") or "")[:10] >= datetime.fromtimestamp(after, timezone.utc).strftime("%Y-%m-%d"):
                rec["deleted"] = True
                pruned.append(rid)
    save_store(records)
    write_state(records)
    periods = sorted({(records[i].get("start_date_local") or "")[:7] for i in changed if not records[i].get("deleted")})
    print(json.dumps({"fetched": len(fetched), "changed": len(changed),
                      "pruned": len(pruned), "periods": periods}, indent=2))


# ---------------------------------------------------------------- render helpers

def fmt_dur(sec) -> str:
    sec = int(sec or 0)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def fmt_hours(sec) -> str:
    return f"{(sec or 0) / 3600:.1f}"


def pace(rec: dict) -> str:
    sport = rec.get("sport_type") or rec.get("type") or ""
    dist = rec.get("distance") or 0
    mov = rec.get("moving_time") or 0
    if not dist or not mov:
        return "—"
    if sport == "Rowing":
        split = mov / (dist / 500.0)
        return f"{int(split // 60)}:{int(split % 60):02d}/500m"
    if sport in ("Ride", "EBikeRide", "VirtualRide"):
        return f"{dist / 1000 / (mov / 3600):.1f} km/h"
    if sport == "Swim":
        per_100 = mov / (dist / 100.0)
        return f"{int(per_100 // 60)}:{int(per_100 % 60):02d}/100m"
    if sport in ("Run", "TrailRun", "VirtualRun", "Walk", "Hike"):
        per_km = mov / 60.0 / (dist / 1000)
        return f"{int(per_km)}:{int((per_km % 1) * 60):02d}/km"
    return "—"


def sport_label(rec: dict) -> str:
    raw = rec.get("sport_type") or rec.get("type") or "?"
    return SPORT_LABEL.get(raw, raw)


def cell(text, width=None) -> str:
    s = ("" if text is None else str(text)).replace("|", "/").replace("\n", " ")
    if width and len(s) > width:
        s = s[: width - 1].rstrip() + "…"
    return s


def ym(rec: dict) -> str:
    return local_date(rec)[:7]


def iso_week(rec: dict) -> str:
    d = date.fromisoformat(local_date(rec))
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def live(records: dict[int, dict]) -> list[dict]:
    return [r for r in records.values() if not r.get("deleted")]


def month_totals(rows: list[dict]) -> dict:
    return {
        "sessions": len(rows),
        "moving_hours": round(sum(r.get("moving_time") or 0 for r in rows) / 3600, 1),
        "distance_km": round(sum(r.get("distance") or 0 for r in rows) / 1000, 1),
        "load": int(sum(r.get("suffer_score") or 0 for r in rows)),
    }


def frontmatter(pairs: list[tuple[str, object]]) -> str:
    out = ["---"]
    for k, v in pairs:
        if isinstance(v, list):
            out.append(f"{k}: [{', '.join(str(x) for x in v)}]")
        else:
            out.append(f"{k}: {v}")
    out.append("---")
    return "\n".join(out)


BOILERPLATE = re.compile(
    r"(this amounts to\b|amounts to (light|moderate|strenuous)\b|based on \d+ ?% recovery"
    r"|day strain|optimal level of\b|^whoop\b|recovery today|whoop strain)", re.I)


def clean_description(text: str) -> str:
    """Drop device auto-text (WHOOP posts etc.) so only real notes reach the vault."""
    keep = [ln for ln in (text or "").splitlines() if not BOILERPLATE.search(ln)]
    return "\n".join(keep).strip()


def month_note(period: str, rows: list[dict], preserved_notes: str, generated: str) -> str:
    rows = sorted(rows, key=lambda r: (r.get("start_date_local") or ""), reverse=True)
    t = month_totals(rows)
    sports = sorted({sport_label(r) for r in rows})
    days = {local_date(r) for r in rows}
    fm = frontmatter([
        ("type", "sports-log"),
        ("period", period),
        ("period_kind", "month"),
        ("sessions", t["sessions"]),
        ("moving_hours", t["moving_hours"]),
        ("distance_km", t["distance_km"]),
        ("load", t["load"]),
        ("sports", sports),
        ("active_days", len(days)),
        ("sources", ["strava"]),
        ("generated", generated),
        ("tags", ["sports-health", "strava", period[:4]]),
    ])
    name = date.fromisoformat(period + "-01").strftime("%B %Y")
    lines = [fm, "", f"# {name}", "", f"{t['sessions']} sessions, {t['moving_hours']} h, "
             f"{t['distance_km']} km, load {t['load']}. Part of [[sports-health/overview]] "
             f"· [[sports-health/{period[:4]}]].", "", "## Sessions",
             "", "| Date | Time | Sport | Session | Duration | Distance | Pace | Avg HR | Load | Strava |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        dist = r.get("distance") or 0
        lines.append("| {d} | {t} | {s} | {n} | {dur} | {km} | {p} | {hr} | {load} | [{id}](https://www.strava.com/activities/{id}) |".format(
            d=local_date(r), t=local_time(r), s=sport_label(r), n=cell(r.get("name"), 52),
            dur=fmt_dur(r.get("moving_time")),
            km=f"{dist / 1000:.2f} km" if dist else "—",
            p=pace(r),
            hr=int(round(r["average_heartrate"])) if r.get("average_heartrate") else "—",
            load=int(round(r["suffer_score"])) if r.get("suffer_score") else "—",
            id=r["id"]))
    weeks = defaultdict(list)
    for r in rows:
        weeks[iso_week(r)].append(r)
    lines += ["", "## Weeks", "", "| Week | Sessions | Hours | km | Load | Mix |", "|---|---|---|---|---|---|"]
    for wk in sorted(weeks, reverse=True):
        rs = weeks[wk]
        mix = Counter(sport_label(r) for r in rs)
        lines.append("| {w} | {n} | {h} | {km} | {l} | {mix} |".format(
            w=wk, n=len(rs), h=fmt_hours(sum(r.get("moving_time") or 0 for r in rs)),
            km=f"{sum(r.get('distance') or 0 for r in rs) / 1000:.1f}",
            l=int(sum(r.get("suffer_score") or 0 for r in rs)),
            mix=", ".join(f"{k} {v}" for k, v in mix.most_common())))
    detailed = [r for r in rows if clean_description(r.get("description") or "")]
    if detailed:
        lines += ["", "## Session details", "",
                  "The text you entered under each title in Strava, verbatim.", ""]
        for r in detailed:
            head = f"{local_date(r)} · {sport_label(r)} · {cell(r.get('name'), 70)}"
            lines.append(f"> [!note]- {head}")
            for dl in clean_description(r.get("description") or "").splitlines():
                lines.append("> " + dl if dl.strip() else ">")
            lines.append("")
    lines += ["", "## Notes", ""]
    if preserved_notes.strip():
        lines.append(preserved_notes.rstrip())
    else:
        lines.append("<!-- free text, preserved verbatim on every rebuild -->")
    return "\n".join(lines) + "\n"


def year_note(year: str, rows: list[dict], preserved_notes: str, generated: str) -> str:
    t = month_totals(rows)
    by_sport = defaultdict(lambda: {"n": 0, "sec": 0, "km": 0.0, "load": 0.0})
    by_month = defaultdict(lambda: {"n": 0, "sec": 0, "km": 0.0, "load": 0.0})
    for r in rows:
        for bucket, key in ((by_sport, sport_label(r)), (by_month, ym(r))):
            b = bucket[key]
            b["n"] += 1
            b["sec"] += r.get("moving_time") or 0
            b["km"] += (r.get("distance") or 0) / 1000
            b["load"] += r.get("suffer_score") or 0
    days = sorted({local_date(r) for r in rows})
    gaps = []
    for a, b in zip(days, days[1:]):
        delta = (date.fromisoformat(b) - date.fromisoformat(a)).days
        if delta >= 7:
            gaps.append((a, b, delta))
    fm = frontmatter([
        ("type", "sports-log"),
        ("period", year),
        ("period_kind", "year"),
        ("sessions", t["sessions"]),
        ("moving_hours", t["moving_hours"]),
        ("distance_km", t["distance_km"]),
        ("load", t["load"]),
        ("active_days", len(days)),
        ("sports", sorted(by_sport)),
        ("sources", ["strava"]),
        ("generated", generated),
        ("tags", ["sports-health", "strava", year]),
    ])
    lines = [fm, "", f"# {year}", "",
             f"{t['sessions']} sessions over {len(days)} active days, {t['moving_hours']} h, "
             f"{t['distance_km']} km, load {t['load']}. Part of [[sports-health/overview]].",
             "", "## By sport", "", "| Sport | Sessions | Hours | km | Load |", "|---|---|---|---|---|"]
    for sp, b in sorted(by_sport.items(), key=lambda kv: -kv[1]["n"]):
        lines.append(f"| {sp} | {b['n']} | {b['sec'] / 3600:.1f} | {b['km']:.1f} | {int(b['load'])} |")
    lines += ["", "## By month", "", "| Month | Sessions | Hours | km | Load |", "|---|---|---|---|---|"]
    for m in sorted(by_month):
        b = by_month[m]
        lines.append(f"| [[sports-health/{m}]] | {b['n']} | {b['sec'] / 3600:.1f} | {b['km']:.1f} | {int(b['load'])} |")
    longest = sorted(rows, key=lambda r: -(r.get("moving_time") or 0))[:5]
    lines += ["", "## Longest sessions", "", "| Date | Sport | Session | Duration |", "|---|---|---|---|"]
    for r in longest:
        lines.append(f"| {local_date(r)} | {sport_label(r)} | {cell(r.get('name'), 52)} | {fmt_dur(r.get('moving_time'))} |")
    rowing = [r for r in rows if (r.get("sport_type") == "Rowing") and (r.get("distance") or 0) >= 5000]
    if rowing:
        fastest = sorted(rowing, key=lambda r: (r["moving_time"] / (r["distance"] / 500.0)))[:5]
        lines += ["", "## Fastest rowing sessions", "",
                  "Session-average splits, not verified time trials.", "",
                  "| Date | Distance | Duration | Split |", "|---|---|---|---|"]
        for r in fastest:
            lines.append(f"| {local_date(r)} | {(r['distance'] or 0) / 1000:.2f} km | "
                         f"{fmt_dur(r['moving_time'])} | {pace(r)} |")
    lines += ["", "## Gaps of 7+ days", ""]
    if gaps:
        for a, b, delta in gaps:
            lines.append(f"- {a} → {b}: {delta} days without a session")
    else:
        lines.append("- none")
    lines += ["", "## Notes", ""]
    lines.append(preserved_notes.rstrip() if preserved_notes.strip()
                 else "<!-- free text, preserved verbatim on every rebuild -->")
    return "\n".join(lines) + "\n"


def overview_note(years: dict[str, dict], generated: str) -> str:
    fm = frontmatter([
        ("type", "sports-health-hub"),
        ("period_kind", "hub"),
        ("sources", ["strava"]),
        ("generated", generated),
        ("tags", ["sports-health", "strava"]),
    ])
    lines = [fm, "", "# Sports & Health", "",
             "Activity log generated from Strava. Every session is one row in its "
             "monthly note; the year notes roll the months up; "
             "`memory/sports-health/data/strava-all.csv` holds every row in one file "
             "for spreadsheets.",
             "", "## How to query", "",
             "| Question | Do this |", "|---|---|",
             "| What did I do on a day? | search the date, e.g. `2026-11-24`, in `sports-health/` |",
             "| What did I do in a week? | search the ISO week, e.g. `2026-W48`, in the month note |",
             "| All sessions of one sport | search the sport name, e.g. `Rowing` (it appears in the Sport column of every row) |",
             "| Totals for a year | open the year note, `## By sport` / `## By month` |",
             "| Load trend | compare the `load:` value in the frontmatter of consecutive months |",
             "| Raw rows in a spreadsheet | `data/strava-all.csv` (all years, one row per session) |",
             "", "## Conventions", "",
             "- Dates and times are local (Europe/Brussels), as Strava reports them.",
             "- `Load` is Strava relative effort (suffer score) — a load proxy, not a medical measurement.",
             "- Pace: `/500m` for rowing, `km/h` for rides, `/km` for foot sports, `—` where it does not apply.",
             "- Rows are generated. Put your own text in the `## Notes` section of any period note — "
             "it is preserved verbatim on rebuild.",
             "- Source of truth: `data/strava/activities.jsonl` outside the vault; these notes are rendered from it.",
             "", "## Periods", "", "| Year | Sessions | Hours | km |", "|---|---|---|---|"]
    for y in sorted(years, reverse=True):
        d = years[y]
        lines.append(f"| [[sports-health/{y}]] | {d['sessions']} | {d['hours']:.1f} | {d['km']:.1f} |")
    lines += ["", "## Months", ""]
    for y in sorted(years, reverse=True):
        for m in sorted(years[y]["months"]):
            label = date.fromisoformat(m + "-01").strftime("%B %Y")
            n = years[y]["month_counts"][m]
            lines.append(f"- [[sports-health/{m}]] — {label} ({n} sessions)")
    lines += ["", "## Data files", "",
              f"- `memory/sports-health/data/strava-all.csv` — every session in one file, "
              f"{sum(d['sessions'] for d in years.values())} rows, one row per session."]
    lines.append("")
    return "\n".join(lines) + "\n"


def csv_text(rows: list[dict]) -> str:
    cols = ["id", "date", "time", "sport", "name", "duration", "moving_time_s",
            "elapsed_time_s", "distance_km", "elevation_m", "pace", "avg_hr", "max_hr",
            "load", "calories", "avg_watts", "avg_speed_ms", "device", "pr_count",
            "description", "strava_url"]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    for r in sorted(rows, key=lambda x: x.get("start_date_local") or ""):
        dist = r.get("distance") or 0
        w.writerow([
            r["id"], local_date(r), local_time(r), sport_label(r),
            " ".join((r.get("name") or "").split()),
            fmt_dur(r.get("moving_time")), r.get("moving_time") or 0, r.get("elapsed_time") or 0,
            f"{dist / 1000:.3f}" if dist else "",
            int(r.get("total_elevation_gain") or 0) if r.get("total_elevation_gain") else "",
            pace(r),
            round(r["average_heartrate"], 1) if r.get("average_heartrate") else "",
            int(r["max_heartrate"]) if r.get("max_heartrate") else "",
            int(round(r["suffer_score"])) if r.get("suffer_score") else "",
            int(r["calories"]) if r.get("calories") else "",
            round(r["average_watts"], 1) if r.get("average_watts") else "",
            round(r["average_speed"], 3) if r.get("average_speed") else "",
            r.get("device_name") or "", int(r.get("pr_count") or 0),
            " | ".join(clean_description(r.get("description") or "").splitlines()).strip(),
            f"https://www.strava.com/activities/{r['id']}",
        ])
    return buf.getvalue()


def existing_notes_section(path: Path) -> str:
    """Return the body of the last '## Notes' section of an existing vault note."""
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    idx = text.rfind("\n## Notes")
    if idx < 0:
        return ""
    body = text[idx + len("\n## Notes"):].lstrip("\n")
    return body.rstrip() + "\n"


def cmd_render(args) -> None:
    records = load_store()
    rows = live(records)
    if args.start:
        rows = [r for r in rows if local_date(r) >= args.start]
    if args.end:
        rows = [r for r in rows if local_date(r) <= args.end]
    if not rows:
        raise SystemExit("nothing to render")
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    STAGE.mkdir(parents=True, exist_ok=True)
    months = defaultdict(list)
    years = defaultdict(list)
    for r in rows:
        months[ym(r)].append(r)
        years[local_date(r)[:4]].append(r)
    written = []
    for period, mrows in sorted(months.items()):
        target = VAULT / VAULT_SUB / f"{period}.md"
        body = month_note(period, mrows, existing_notes_section(target), generated)
        (STAGE / f"{period}.md").write_text(body, encoding="utf-8")
        written.append(f"{period}.md")
    year_index = {}
    for year, yrows in sorted(years.items()):
        target = VAULT / VAULT_SUB / f"{year}.md"
        body = year_note(year, yrows, existing_notes_section(target), generated)
        (STAGE / f"{year}.md").write_text(body, encoding="utf-8")
        written.append(f"{year}.md")
        t = month_totals(yrows)
        mc = Counter(ym(r) for r in yrows)
        year_index[year] = {"sessions": t["sessions"], "hours": t["moving_hours"],
                            "km": t["distance_km"], "months": sorted(mc),
                            "month_counts": {k: v for k, v in mc.items()}}
    (STAGE / "data").mkdir(exist_ok=True)
    (STAGE / "data" / "strava-all.csv").write_text(csv_text(rows), encoding="utf-8")
    written.append("data/strava-all.csv")
    hub_target = VAULT / VAULT_SUB / "overview.md"
    hub = overview_note(year_index, generated)
    hub = hub.replace("<!-- free text, preserved verbatim on every rebuild -->", "")
    keep = existing_notes_section(hub_target)
    if keep.strip():
        hub = hub.rstrip() + "\n\n## Notes\n\n" + keep.rstrip() + "\n"
    (STAGE / "overview.md").write_text(hub, encoding="utf-8")
    written.append("overview.md")
    print(json.dumps({"staged": len(written), "files": written,
                      "activities": len(rows), "months": len(months), "years": sorted(years)},
                     indent=2))


def cmd_publish(args) -> None:
    """Wrap staged files as inbox notes (folder: sports-health)."""
    if not STAGE.is_dir():
        raise SystemExit("nothing staged -- run render first")
    inbox = VAULT / "inbox" / "hermes"
    inbox.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    published, skipped = [], []
    files = sorted(p for p in STAGE.rglob("*") if p.is_file())
    if args.only:
        wanted = set(args.only)
        files = [p for p in files
                 if p.stem in wanted or p.name in wanted
                 or any(p.stem.endswith("-" + w) for w in wanted)
                 or p.parent.name == "data"]
    for src in files:
        rel = src.relative_to(STAGE).as_posix()
        target_rel = f"{VAULT_SUB}/{rel}"
        content = src.read_text(encoding="utf-8")
        heading = f"## Proposed content for `{target_rel}`"
        note = "\n".join([
            "---", "agent: hermes", f"date: {today}", "folder: sports-health",
            f"project: {Path(rel).stem}", "type: status", "---",
            f"- Strava sports-health sync: `{rel}` rendered from the local activity store.",
            "- Generated file: do not hand-edit outside its `## Notes` section.",
            "- Target path and full content below; apply with `apply_proposed_notes.py`.",
            "", heading, "", content,
        ])
        slug = "strava-" + rel.replace("/", "-")
        slug += "" if slug.endswith(".md") else ".md"
        # reuse an existing note for the same target (keeps its timestamp and
        # stops an unconsumed note from the previous run from piling up)
        existing = sorted(inbox.glob(f"*-{slug}"))
        dest = existing[-1] if existing else inbox / f"{stamp}-{slug}"
        if dest.exists() and dest.read_text(encoding="utf-8") == note:
            skipped.append(dest.name)
            continue
        dest.write_text(note, encoding="utf-8")
        published.append(dest.name)
    print(json.dumps({"published": len(published), "skipped_identical": len(skipped),
                      "notes": published[:60]}, indent=2))


# ---------------------------------------------------------------- cli

def main() -> None:
    st.load_env_file()
    ap = argparse.ArgumentParser(description="Strava store/render for the sports-health vault notes")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("backfill")
    b.add_argument("--from", dest="start", required=True)
    b.add_argument("--to", dest="end")
    b.set_defaults(func=cmd_backfill)

    e = sub.add_parser("export")
    e.add_argument("--path", required=True, help="account export .zip or activities.csv")
    e.set_defaults(func=cmd_export)

    s = sub.add_parser("sync")
    s.add_argument("--days", type=int, default=14)
    s.add_argument("--prune", action="store_true")
    s.set_defaults(func=cmd_sync)

    d = sub.add_parser("details")
    d.add_argument("--budget", type=int, default=150, help="max detail calls this run (read cap is 1000/day)")
    d.add_argument("--sleep", type=float, default=9.5, help="seconds between calls (read cap is 100 per 15 min)")
    d.set_defaults(func=cmd_details)

    r = sub.add_parser("render")
    r.add_argument("--from", dest="start")
    r.add_argument("--to", dest="end")
    r.set_defaults(func=cmd_render)

    p = sub.add_parser("publish")
    p.add_argument("--only", nargs="*")
    p.set_defaults(func=cmd_publish)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
