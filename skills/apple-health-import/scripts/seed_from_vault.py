"""Seed the local health + strava stores from the vault's data/*.csv.

Run BEFORE importing a fresh export when the local store is shorter than the
vault history, otherwise render() rebuilds every month note from a 31-day
store and shrinks multi-year notes. Idempotent: existing dates/activity ids
are kept, vault rows only fill gaps.
"""
import csv
import json
import os
import shutil
from pathlib import Path

HOME = Path(os.environ["HERMES_HOME"])
VAULT = Path("/opt/data/obsidian-vault/memory/sports-health/data")
HEALTH = HOME / "data/health/daily.jsonl"
STRAVA = HOME / "data/strava/activities.jsonl"

NUM = {"rhr", "hrv_ms", "hrv_min", "hrv_max", "hr_avg", "hr_min", "hr_max",
       "sleep_asleep_h", "sleep_deep_h", "sleep_core_h", "sleep_rem_h",
       "sleep_awake_h", "steps", "weight_kg"}
INT_KEYS = {"steps", "rhr"}
DERIVED = {"sessions", "train_min", "load", "sports"}


def _num(k, v):
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except ValueError:
        return v
    if k in INT_KEYS and f.is_integer():
        return int(f)
    return f


def seed_health():
    existing = {}
    if HEALTH.is_file():
        for line in HEALTH.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                existing[r["date"]] = r
    merged = dict(existing)
    with open(VAULT / "health-daily.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d = row.get("date")
            if not d or d in existing:
                continue
            rec = {"date": d}
            for k, v in row.items():
                if k == "date" or k in DERIVED:
                    continue
                val = _num(k, v) if k in NUM else (v if v != "" else None)
                if val is not None:
                    rec[k] = val
            merged[d] = rec
    tmp = HEALTH.with_suffix(".jsonl.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for d in sorted(merged):
            f.write(json.dumps(merged[d], ensure_ascii=False) + "\n")
    tmp.replace(HEALTH)
    print(json.dumps({"health_days": len(merged), "added": len(merged) - len(existing)}))


def _hms(s):
    if not s:
        return None
    sec = 0
    for p in s.split(":"):
        sec = sec * 60 + int(p)
    return sec


def seed_strava():
    st = {}
    if STRAVA.is_file():
        for line in STRAVA.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                st[str(r["id"])] = r
    added = 0
    with open(VAULT / "strava-all.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row.get("id") or row["id"] in st:
                continue
            mt = row.get("moving_time_s") or ""
            et = row.get("elapsed_time_s") or ""
            rec = {
                "id": int(row["id"]),
                "name": row.get("name") or "",
                "type": row.get("sport") or "",
                "sport_type": row.get("sport") or "",
                "start_date_local": f"{row['date']}T{row.get('time') or '00:00'}:00Z",
                "moving_time": int(float(mt)) if mt else _hms(row.get("duration")),
                "elapsed_time": int(float(et)) if et else None,
                "distance": float(row["distance_km"]) * 1000 if row.get("distance_km") else 0.0,
                "average_heartrate": float(row["avg_hr"]) if row.get("avg_hr") else None,
                "max_heartrate": float(row["max_hr"]) if row.get("max_hr") else None,
                "suffer_score": float(row["load"]) if row.get("load") else None,
                "total_elevation_gain": float(row["elevation_m"]) if row.get("elevation_m") else 0.0,
                "average_watts": float(row["avg_watts"]) if row.get("avg_watts") else None,
                "device_name": row.get("device") or None,
                "pr_count": int(float(row["pr_count"])) if row.get("pr_count") else 0,
                "private": False,
                "manual": False,
                "_seeded_from": "vault strava-all.csv",
            }
            st[str(rec["id"])] = rec
            added += 1
    tmp = STRAVA.with_suffix(".jsonl.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for k in sorted(st):
            f.write(json.dumps(st[k], ensure_ascii=False) + "\n")
    tmp.replace(STRAVA)
    print(json.dumps({"strava_total": len(st), "added": added}))


if __name__ == "__main__":
    seed_health()
    seed_strava()
