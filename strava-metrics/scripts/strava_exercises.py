#!/usr/bin/env python3
"""Parse exercise detail out of Strava activity descriptions.

The description is free text. This module turns it into rows of
(movement, sets, reps, weight, distance, calories) and aggregates them per
year, so questions like "how often did I do wallball situps, at what sets and
weights" have an answer.

Parsing is heuristic and deliberately conservative: it never invents a
quantity, it records what it could not parse so the gaps are visible.

Usage
  python3 strava_exercises.py report [--year 2026] [--top 25]
  python3 strava_exercises.py movement "wallball" [--json]
  python3 strava_exercises.py unparsed [--limit 20]
  python3 strava_exercises.py summary            # coverage per year
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

HOME = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
STORE = HOME / "data" / "strava" / "activities.jsonl"

# ---------------------------------------------------------------- parsing

UNIT_WEIGHT = r"(kg|KG|kgs|lbs?|LB)"

RE_SETS_REPS = re.compile(r"\b(\d{1,2})\s*[x×]\s*(\d{1,3})\b")
RE_SETS_REPS_UNEQUAL = re.compile(r"\b(\d{1,2})\s*[x×]\s*(\d{1,3}(?:\s*[,/]\s*\d{1,3})+)")
RE_WEIGHT = re.compile(r"(\d{1,3}(?:[.,]\d)?)\s*" + UNIT_WEIGHT + r"\b")
RE_WEIGHT_PAIR = re.compile(r"\b(\d)\s*[x×]\s*(\d{1,3}(?:[.,]\d)?)\s*" + UNIT_WEIGHT + r"\b")
RE_PERCENT = re.compile(r"(\d{2,3})\s*%")
RE_DIST = re.compile(r"\b(\d{1,5})\s*(km|m|meter|meters)\b", re.I)
RE_CAL = re.compile(r"\b(\d{1,3})\s*(cal|kcal|calorie[s]?)\b", re.I)
RE_ROUNDS = re.compile(r"\b(\d{1,2})\s*(rounds?|ronden|rondes)\b", re.I)
RE_EMOM = re.compile(r"\b(EMOM|E\dMOM|AMRAP|AFAP)\s*(\d{1,3})\b", re.I)
# leading quantities: "1000/850m", "18/15 Cal", "4x8", "30 cal", "40m", "12", "2min"
RE_LEAD_QTY = re.compile(
    r"""^\s*(?:
        \d+(?:[.,]\d+)?\s*[/x×]\s*\d+(?:[.,]\d+)?\s*(?:m|km|cal|kcal|kg|kgs|lbs?)?\b
      | \d+(?:[.,]\d+)?\s*(?:m|km|k|cal|kcal|kg|kgs|lbs?|min|sec|s|mtr)\b
      | \d+:\d{2}(?::\d{2})?
      | \d+(?:\s+\d+)+
      | \d{1,3}
      | (?:kg|kgs|lbs?|cal|kcal|db|dbs|bb)\b
    )\s*[/x×·:\-]*\s*""",
    re.I | re.X)

# equipment / weight tokens trailing a movement name: "wallball 35kg bb" -> "wallball"
RE_TRAIL_LOAD = re.compile(r"\s*\d+(?:[.,]\d+)?\s*(?:kg|kgs|lbs?)[\s-]*(?:bb|db|dbs|d[\s-]?ball|ball)?$"
                           r"|\s*(?:bb|db|dbs|d-?ball)\s*$", re.I)

# canonical movement names: first match wins, applied to the normalised key
SYNONYMS = [
    (re.compile(r"^wall ?balls? ?sit ?ups?$"), "wallball situps"),
    (re.compile(r"^wall ?balls?$"), "wallball"),
    (re.compile(r"^wb ?sit ?ups?$"), "wallball situps"),
    (re.compile(r"^(ski|skierg|ski erg|ski-erg)$"), "ski erg"),
    (re.compile(r"^(row|rowing|row erg|rower|concept2|roeien)$"), "row"),
    (re.compile(r"^(bike ?erg|bike)$"), "bike erg"),
    (re.compile(r"^(echo ?bike)$"), "echo bike"),
    (re.compile(r"^(assault ?bike|air ?bike)$"), "assault bike"),
    (re.compile(r"^(devils? ?press(es)?|devil ?press(es)?)$"), "devil press"),
    (re.compile(r"^(box ?jumps?|box jump ?overs?|bjo)$"), "box jump over"),
]


def canonical(key: str) -> str:
    for rx, repl in SYNONYMS:
        if rx.match(key):
            return rx.sub(repl, key)
    return key
RE_PAREN = re.compile(r"\([^)]*\)")
RE_TRAILING_SIDE = re.compile(r"(\s*/\s*(kant|side|arm|been|leg)|\s+per\s+(kant|side|arm|leg))\s*$", re.I)
RE_PUNCT = re.compile(r"[^a-z0-9]+")
RE_STOP_HEADER = re.compile(r"^(wod|workout|training|warming ?up|warm ?up|cooldown|core|accessory|strength|skill|metcon|conditioning|notities?|notes?)\b", re.I)

# device/app auto-text that is not an exercise: WHOOP posts, recovery blurbs
BOILERPLATE = re.compile(
    r"(this amounts to\b|amounts to (light|moderate|strenuous)\b|based on \d+ ?% recovery"
    r"|day strain|optimal level of\b|^whoop\b|recovery today|whoop strain)", re.I)


def is_boilerplate(line: str) -> bool:
    return bool(BOILERPLATE.search(line))


# words that mean "this line is prose, not an exercise"
PROSE = {"rest", "rust", "then", "total", "totaal", "score", "time", "tijd", "done", "ready"}

# lines that carry numbers but are results/structure, not exercises
NOT_MOVEMENT = {
    "rounds", "round", "sets", "set", "reps", "rep", "rounds for time", "for time",
    "avg hr", "avg sr", "avg", "hr", "sr", "avg speed", "avg pace", "interval",
    "intervals", "min", "sec", "minutes", "seconds", "time cap", "cap", "rest",
    "min rest", "per round", "each round", "totaal", "total", "score", "rx",
    "wod", "wods", "workout", "training", "warming up", "warm up", "warmup", "cool down",
    "cooldown", "core", "accessory", "strength", "skill", "metcon", "conditioning",
    "notes", "note", "notitie", "notities", "team", "teams", "in teams of 2", "algemeen",
    "amrap", "emom", "e2mom", "e3mom", "tabata", "afap", "chipper", "for time", "circuit",
    "warming up", "cool down", "mobility",
}
NOT_MOVEMENT_PREFIX = ("avg ", "rounds ", "sets ", "time ", "total ", "score ", "interval ",
                       "for time", "rest ", "per round", "each round", "min ", "sec ")


def is_movement(key: str) -> bool:
    if key in NOT_MOVEMENT or key in PROSE:
        return False
    if key.startswith(NOT_MOVEMENT_PREFIX):
        return False
    if re.search(r"\d", key):               # a movement name has no digits left in it
        return False
    if re.search(r"\b(avg|hr|sr|cal|kcal|rpe)\b", key):
        return False
    # a bare number-ish leftover, or something with no letters
    return bool(re.search(r"[a-z]{3}", key))


def norm_name(text: str) -> str:
    s = text.strip().lower()
    s = RE_PAREN.sub(" ", s)
    s = RE_TRAILING_SIDE.sub("", s)
    s = RE_PUNCT.sub(" ", s).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def clean_movement_name(raw: str) -> str:
    """Strip leading quantities and weights from the movement phrase."""
    s = raw.strip()
    s = re.sub(r"^[a-z]\s+(?=[a-z]{3,})", "", s.strip(), flags=re.I)
    for _ in range(4):
        before = s
        s = RE_LEAD_QTY.sub("", s)
        if s == before:
            break
    s = RE_PAREN.sub(" ", s)
    s = re.sub(r"^\W+", "", s)
    s = RE_TRAILING_SIDE.sub("", s)
    for _ in range(2):
        s = RE_TRAIL_LOAD.sub("", s)
    s = re.sub(r"\s+\d.*$", "", s)          # trailing "16cal", "20 20 19", "50kg"
    return s.strip(" -:×x·")


def split_line(line: str) -> tuple[str, str]:
    """Return (label, spec). 'Wallball situps: 4x20 6kg' -> ('Wallball situps', '4x20 6kg')."""
    if ":" in line:
        head, tail = line.split(":", 1)
        if len(head) <= 45 and not re.search(r"\d", head.strip()):
            return head.strip(), tail.strip()
        # a colon after a quantity number (e.g. "4 rounds: 400m run") keeps the line whole
    return "", line.strip()


RE_BARE_LEAD = re.compile(r"^\s*(\d{1,3})\s+(?![0-9])")


def parse_spec(spec: str) -> dict:
    """Pull quantities out of one exercise segment."""
    out: dict = {}
    m = RE_SETS_REPS.search(spec)
    if m:
        out["sets"] = int(m.group(1))
        out["reps"] = int(m.group(2))
    m = RE_WEIGHT_PAIR.search(spec)
    if m:
        out["weight"] = float(m.group(2).replace(",", "."))
        out["weight_unit"] = m.group(3).lower().replace("lbs", "lb")
        out["per_side"] = True
    else:
        m = RE_WEIGHT.search(spec)
        if m:
            out["weight"] = float(m.group(1).replace(",", "."))
            out["weight_unit"] = m.group(2).lower().replace("lbs", "lb")
    m = RE_PERCENT.search(spec)
    if m:
        out["percent"] = int(m.group(1))
    m = RE_CAL.search(spec)
    if m:
        out["calories"] = int(m.group(1))
    else:
        m = RE_DIST.search(spec)
        if m:
            val = int(m.group(1))
            out["distance_m"] = val * 1000 if m.group(2).lower() == "km" else val
    # "30 Wallball shots": a bare leading number is a rep count in a single set
    if "reps" not in out and "calories" not in out and "distance_m" not in out:
        m = RE_BARE_LEAD.match(spec)
        if m and int(m.group(1)) > 0:
            out["sets"] = 1
            out["reps"] = int(m.group(1))
    return out


def segments(line: str) -> list[str]:
    """'6kg wallball & 40kg D-Ball' -> two segments."""
    parts = re.split(r"\s*(?:&|\+|,\s+en\s+|\s+en\s+|\s+/\s+)\s*", line)
    return [p for p in (x.strip() for x in parts) if p]


def exercises_from_description(desc: str) -> tuple[list[dict], list[str]]:
    """Return (exercise rows, lines that carry numbers but parsed no exercise)."""
    rows, unparsed = [], []
    for raw in desc.splitlines():
        line = raw.strip().lstrip("0123456789).) ").strip() if re.match(r"^\s*\d+[).)]", raw) else raw.strip()
        if not line or line.startswith("#") or is_boilerplate(line):
            continue
        prologue = RE_EMOM.search(line)
        for seg in segments(line):
            head, spec = split_line(seg)
            label = head if head else clean_movement_name(seg)
            if not label or label.lower() in PROSE:
                continue
            quantities = parse_spec(spec)
            key = canonical(norm_name(label))
            if not key or len(key) < 3 or not is_movement(key):
                if re.search(r"\d", seg):
                    unparsed.append(seg)
                continue
            if not quantities:
                if re.search(r"\d", label):
                    if not RE_STOP_HEADER.match(label):
                        unparsed.append(seg)
                    continue
                # a plain movement name with no numbers still counts as performed once
                rows.append({"movement": label.strip(), "key": key,
                             "sets": 0, "reps": 0, "unquantified": True})
                continue
            row = {"movement": label.strip(), "key": key, **quantities}
            if prologue:
                row["structure"] = prologue.group(1).upper()
                row["structure_min"] = int(prologue.group(2))
            rows.append(row)
    rows = inherit_weights(rows)
    return rows, unparsed


def inherit_weights(rows: list[dict]) -> list[dict]:
    """Same activity: '6kg wallball' on its own line loads the 'Wallball shots' line."""
    by_key = {}
    for r in rows:
        if r.get("weight"):
            by_key.setdefault(r["key"], r["weight"])
            by_key.setdefault(r["key"] + "_unit", r["weight_unit"])
    for r in rows:
        if not r.get("weight") and r["key"] in by_key:
            r["weight"] = by_key[r["key"]]
            r["weight_unit"] = by_key.get(r["key"] + "_unit", "kg")
            r["weight_inherited"] = True
    return rows


def activity_rounds(desc: str) -> dict:
    """Rounds / EMOM structure at activity level."""
    out: dict = {}
    r = RE_ROUNDS.search(desc)
    if r:
        out["rounds"] = int(r.group(1))
    e = RE_EMOM.search(desc)
    if e:
        out["structure"] = e.group(1).upper()
        out["structure_min"] = int(e.group(2))
    return out


# ---------------------------------------------------------------- store access

def load_activities() -> list[dict]:
    rows = []
    for line in STORE.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("deleted") or not (rec.get("description") or "").strip():
            continue
        rows.append(rec)
    return rows


def plural_map(keys: set[str]) -> dict[str, str]:
    """Merge 'dumbbell box step ups' into 'dumbbell box step up' when both exist."""
    mapping = {}
    for k in keys:
        if k.endswith("s") and not k.endswith("ss") and len(k) > 4:
            base = k[:-1]
            if base in keys:
                mapping[k] = base
    return mapping


def build(activities: list[dict]) -> dict:
    """Aggregate exercises per movement per year (two passes: vocabulary, then merge)."""
    parsed = []
    year_counts = defaultdict(lambda: {"activities": 0, "lines": 0, "unparsed": 0,
                                       "desc_lines": 0, "rounds": 0})
    unparsed_examples = []
    vocab = set()
    for act in activities:
        year = act["start_date_local"][:4]
        day = act["start_date_local"][:10]
        desc = act["description"]
        rows, unparsed = exercises_from_description(desc)
        rounds = activity_rounds(desc)
        parsed.append((act, day, year, rows, rounds))
        year_counts[year]["activities"] += 1
        year_counts[year]["desc_lines"] += len([l for l in desc.splitlines() if l.strip()])
        year_counts[year]["lines"] += len(rows)
        year_counts[year]["unparsed"] += len(unparsed)
        year_counts[year]["rounds"] += rounds.get("rounds", 0)
        for u in unparsed[:3]:
            unparsed_examples.append({"date": day, "line": u})
        vocab.update(r["key"] for r in rows)

    pmap = plural_map(vocab)
    per_movement_year = defaultdict(lambda: {"sessions": set(), "occ": 0, "sets": 0, "reps": 0,
                                             "weights": Counter(), "dates": [],
                                             "calories": 0, "distance_m": 0})
    for act, day, year, rows, rounds in parsed:
        for row in rows:
            key = pmap.get(row["key"], row["key"])
            b = per_movement_year[(key, year)]
            b["sessions"].add(act["id"])
            b["occ"] += 1
            b["sets"] += row.get("sets", 0)
            b["reps"] += row.get("sets", 0) * row.get("reps", 0)
            b["calories"] += row.get("calories", 0)
            b["distance_m"] += row.get("distance_m", 0)
            if row.get("weight"):
                pair = f"{row['weight']:g}{row['weight_unit']}"
                if row.get("per_side"):
                    pair = f"2x{pair}"
                b["weights"][pair] += 1
            b["dates"].append(day)
    return {"per_movement_year": per_movement_year, "year_counts": year_counts,
            "unparsed_examples": unparsed_examples, "plural_map": pmap}


def movement_report(data: dict, needle: str) -> dict:
    needle_key = canonical(norm_name(needle))
    agg = defaultdict(lambda: {"years": {}, "sessions": 0, "occ": 0, "sets": 0, "reps": 0,
                               "weights": Counter(), "last": ""})
    for (key, year), b in data["per_movement_year"].items():
        if needle_key not in key:
            continue
        a = agg[key]
        a["sessions"] += len(b["sessions"])
        a["occ"] += b["occ"]
        a["sets"] += b["sets"]
        a["reps"] += b["reps"]
        a["weights"].update(b["weights"])
        a["years"][year] = {"sessions": len(b["sessions"]), "occ": b["occ"],
                            "sets": b["sets"], "reps": b["reps"],
                            "weights": dict(b["weights"].most_common())}
        a["last"] = max(a["last"], max(b["dates"]))
    return {k: {"sessions": v["sessions"], "occ": v["occ"], "sets": v["sets"],
                "reps": v["reps"], "weights": dict(v["weights"].most_common()),
                "last": v["last"], "years": v["years"]}
            for k, v in sorted(agg.items(), key=lambda kv: -kv[1]["sessions"])}


def top_movements(data: dict, year: str | None, limit: int) -> list[tuple]:
    totals = defaultdict(lambda: {"sessions": 0, "occ": 0, "sets": 0, "reps": 0,
                                  "weights": Counter(), "cal": 0, "m": 0})
    for (key, y), b in data["per_movement_year"].items():
        if year and y != year:
            continue
        t = totals[key]
        t["sessions"] += len(b["sessions"])
        t["occ"] += b["occ"]
        t["sets"] += b["sets"]
        t["reps"] += b["reps"]
        t["weights"].update(b["weights"])
        t["cal"] += b["calories"]
        t["m"] += b["distance_m"]
    return sorted(totals.items(), key=lambda kv: (-kv[1]["sessions"], kv[0]))[:limit]



# ---------------------------------------------------------------- vault rendering

def _fmt_vol(b: dict) -> str:
    if b.get("distance_m"):
        return f"{b['distance_m'] / 1000:.1f} km" if b["distance_m"] >= 1000 else f"{b['distance_m']:.0f} m"
    if b.get("calories"):
        return f"{b['calories']} cal"
    return ""


def _weights(b: dict, limit: int = 5) -> str:
    return ", ".join(f"{k} x{v}" for k, v in b["weights"].most_common(limit))


def exercise_note(year: str, acts: list[dict], data: dict, generated: str) -> str:
    rows = {k: v for k, v in data["per_movement_year"].items() if k[1] == year}
    merged = defaultdict(lambda: {"sessions": set(), "occ": 0, "sets": 0, "reps": 0,
                                  "weights": Counter(), "calories": 0, "distance_m": 0,
                                  "last": ""})
    for (key, _y), b in rows.items():
        m = merged[key]
        m["sessions"] |= b["sessions"]
        m["occ"] += b["occ"]
        m["sets"] += b["sets"]
        m["reps"] += b["reps"]
        m["weights"].update(b["weights"])
        m["calories"] += b["calories"]
        m["distance_m"] += b["distance_m"]
        m["last"] = max(m["last"], max(b["dates"]))
    c = data["year_counts"][year]
    fm = ["---", "type: exercise-log", f"period: {year}", "period_kind: year",
          f"activities_parsed: {c['activities']}", f"exercise_rows: {c['lines']}",
          f"movements: {len(merged)}", "sources: [strava]", f"generated: {generated}",
          f"tags: [sports-health, exercises, {year}]", "---"]
    out = fm + ["", f"# Exercises {year}", "",
                "Movements parsed out of the Strava descriptions of "
                f"{c['activities']} sessions ({c['lines']} exercise rows). "
                "See [[sports-health/exercises-all]] for the year-over-year matrix.",
                "", "| Movement | Sessions | Occurrences | Sets | Reps | Volume | Weights | Last |",
                "|---|---|---|---|---|---|---|---|"]
    for key, m in sorted(merged.items(), key=lambda kv: (-len(kv[1]["sessions"]), -kv[1]["reps"])):
        out.append(f"| {key} | {len(m['sessions'])} | {m['occ']} | {m['sets'] or '—'} | "
                   f"{m['reps'] or '—'} | {_fmt_vol(m) or '—'} | {_weights(m) or '—'} | {m['last']} |")
    out += ["", "## Parser gaps", "",
            f"{c['unparsed']} description lines carried numbers that were not an exercise "
            "(timings, scores, AMRAP/EMOM headers, result lines).", ""]
    for ex in data["unparsed_examples"][:15]:
        out.append(f"- {ex['date']} — {ex['line'][:90]}")
    out += ["", "## Notes", "", "<!-- free text, preserved verbatim on every rebuild -->"]
    return "\n".join(out) + "\n"


def exercises_all_note(data: dict, generated: str) -> str:
    years = sorted({y for _, y in data["per_movement_year"]})
    tot = {}
    for (key, y), b in data["per_movement_year"].items():
        t = tot.setdefault(key, {"sessions": 0, "occ": 0, "sets": 0, "reps": 0,
                                 "years": defaultdict(lambda: {"s": 0, "r": 0})})
        t["sessions"] += len(b["sessions"])
        t["occ"] += b["occ"]
        t["sets"] += b["sets"]
        t["reps"] += b["reps"]
        t["years"][y]["s"] += len(b["sessions"])
        t["years"][y]["r"] += b["reps"]
    fm = ["---", "type: exercise-log", "period_kind: all-time", f"movements: {len(tot)}",
          f"years: [{', '.join(years)}]", "sources: [strava]", f"generated: {generated}",
          "tags: [sports-health, exercises]", "---"]
    out = fm + ["", "# Exercises — all years", "",
                "Every movement parsed from the Strava descriptions, counted per year. "
                "Per-year detail: " + ", ".join(f"[[sports-health/exercises-{y}]]" for y in years) + ".",
                "", "## Sessions per movement per year", "",
                "| Movement | " + " | ".join(years) + " | Total | Sets | Reps |",
                "|---" * (len(years) + 4) + "|"]
    tail = [k for k, t in tot.items() if t["sessions"] < 2]
    for key, t in sorted(tot.items(), key=lambda kv: -kv[1]["sessions"]):
        if t["sessions"] < 2:
            continue
        cells = " | ".join(str(t["years"][y]["s"]) if y in t["years"] else "—" for y in years)
        out.append(f"| {key} | {cells} | {t['sessions']} | {t['sets'] or '—'} | {t['reps'] or '—'} |")
    out += ["", "## Long tail", "",
            f"{len(tail)} further movements appear in only one session each "
            "(one-off drills, typos, exercise names that were never repeated). "
            "They are listed in the year note where they happened.", ""]
    out += ["## Notes", "", "<!-- free text, preserved verbatim on every rebuild -->"]
    return "\n".join(out) + "\n"


def cmd_render_ex(args) -> None:
    acts = load_activities()
    if not acts:
        sys.exit("no descriptions in the store yet")
    data = build(acts)
    generated = datetime.now().strftime("%Y-%m-%d")
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    years = sorted({r["start_date_local"][:4] for r in acts})
    for y in years:
        (outdir / f"exercises-{y}.md").write_text(exercise_note(y, acts, data, generated), encoding="utf-8")
    (outdir / "exercises-all.md").write_text(exercises_all_note(data, generated), encoding="utf-8")
    print(json.dumps({"staged": len(years) + 1, "out": str(outdir), "years": years,
                      "activities": len(acts)}, indent=2))


def cmd_publish_ex(args) -> None:
    """Wrap staged exercise notes as inbox notes for the consolidation pass."""
    src_dir = Path(args.out)
    vault = Path(args.vault)
    inbox = vault / "inbox" / "hermes"
    inbox.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    today = datetime.now().strftime("%Y-%m-%d")
    published, skipped = [], []
    for src in sorted(src_dir.glob("exercises-*.md")):
        rel = f"memory/sports-health/{src.name}"
        content = src.read_text(encoding="utf-8")
        note = "\n".join([
            "---", "agent: hermes", f"date: {today}", "folder: sports-health",
            f"project: {src.stem}", "type: status", "---",
            f"- Exercise analysis for {src.stem.replace('exercises-', '')}: parsed from Strava descriptions.",
            "- Generated file: do not hand-edit outside its `## Notes` section.",
            "", f"## Proposed content for `{rel}`", "", content,
        ])
        slug = "strava-" + src.stem + ".md"
        existing = sorted(inbox.glob(f"*-{slug}"))
        dest = existing[-1] if existing else inbox / f"{stamp}-{slug}"
        if dest.exists() and dest.read_text(encoding="utf-8") == note:
            skipped.append(dest.name)
            continue
        dest.write_text(note, encoding="utf-8")
        published.append(dest.name)
    print(json.dumps({"published": len(published), "skipped_identical": len(skipped),
                      "notes": published}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("report")
    rp.add_argument("--year")
    rp.add_argument("--top", type=int, default=25)
    mv = sub.add_parser("movement")
    mv.add_argument("needle")
    mv.add_argument("--json", action="store_true")
    mv.add_argument("--sessions", action="store_true")
    up = sub.add_parser("unparsed")
    up.add_argument("--limit", type=int, default=20)
    sub.add_parser("summary")
    pv = sub.add_parser("pivot")
    pv.add_argument("--top", type=int, default=30)
    pv.add_argument("--year", default=None)
    rn = sub.add_parser("render")
    rn.add_argument("--out", required=True)
    pb = sub.add_parser("publish")
    pb.add_argument("--out", required=True)
    pb.add_argument("--vault", default=os.environ.get("OBSIDIAN_VAULT_PATH", "/opt/data/obsidian-vault"))
    a = ap.parse_args()

    acts = load_activities()
    if not acts:
        sys.exit("no descriptions in the store yet")
    data = build(acts)

    if a.cmd == "summary":
        years = sorted({r["start_date_local"][:4] for r in acts})
        print(f"activities with a description: {len(acts)} ({years[0]}–{years[-1]})")
        print(f"{'year':6} {'acts':>5} {'ex rows':>8} {'unparsed':>9} {'rows/act':>9}")
        for y in sorted(data["year_counts"]):
            c = data["year_counts"][y]
            print(f"{y:6} {c['activities']:5} {c['lines']:8} {c['unparsed']:9} "
                  f"{c['lines'] / max(1, c['activities']):9.1f}")
        print(f"\ndistinct movement keys: {len({k for k, _ in data['per_movement_year']})}")
    elif a.cmd == "report":
        print(f"{'movement':34} {'sess':>5} {'occ':>4} {'sets':>5} {'reps':>6} {'vol':>9}  weights")
        for key, t in top_movements(data, a.year, a.top):
            w = ", ".join(f"{k}x{v}" for k, v in t["weights"].most_common(4))
            vol = f"{t['m'] / 1000:.1f}km" if t["m"] else (f"{t['cal']}cal" if t["cal"] else "")
            print(f"{key[:34]:34} {t['sessions']:5} {t['occ']:4} {t['sets']:5} {t['reps']:6} {vol:>9}  {w}")
    elif a.cmd == "movement" and a.sessions:
        needle_key = canonical(norm_name(a.needle))
        for act in sorted(acts, key=lambda r: r["start_date_local"]):
            rows, _ = exercises_from_description(act["description"])
            hit = [r for r in rows if needle_key in r["key"]]
            if not hit:
                continue
            parts = []
            for r in hit:
                bits = []
                if r.get("sets"):
                    bits.append(f"{r['sets']}x{r['reps']}")
                elif r.get("reps"):
                    bits.append(f"{r['reps']} reps")
                if r.get("weight"):
                    bits.append(f"{'2x' if r.get('per_side') else ''}{r['weight']:g}{r['weight_unit']}"
                                + (" (inherited)" if r.get("weight_inherited") else ""))
                parts.append(" ".join(bits) or "no numbers")
            print(f"{act['start_date_local'][:10]}  {act.get('name','')[:42]:42}  "
                  f"| {act.get('sport_type','')[:9]:9} | " + " ; ".join(parts))
    elif a.cmd == "movement":
        rep = movement_report(data, a.needle)
        if a.json:
            print(json.dumps(rep, indent=2, ensure_ascii=False))
        else:
            for key, v in rep.items():
                print(f"{key}: {v['sessions']} sessions, {v['sets']} sets, {v['reps']} reps, "
                      f"last {v['last']}, weights {v['weights']}")
    elif a.cmd == "pivot":
        years = sorted({y for _, y in data["per_movement_year"]})
        tot = {}
        for (key, y), b in data["per_movement_year"].items():
            t = tot.setdefault(key, {"sessions": 0, "years": defaultdict(lambda: [0, 0, 0])})
            t["sessions"] += len(b["sessions"])
            t["years"][y][0] += len(b["sessions"])
            t["years"][y][1] += b["sets"]
            t["years"][y][2] += b["reps"]
        head = "movement".ljust(30) + "".join(f"{y:>16}" for y in years)
        print(head)
        print(" " * 30 + "".join(f"{'sess/sets/reps':>16}" for _ in years))
        for key, t in sorted(tot.items(), key=lambda kv: -kv[1]["sessions"])[: a.top]:
            row = key[:30].ljust(30)
            for y in years:
                s, se, r = t["years"].get(y, [0, 0, 0])
                row += f"{f'{s}/{se}/{r}':>16}"
            print(row)
    elif a.cmd == "render":
        cmd_render_ex(a)
    elif a.cmd == "publish":
        cmd_publish_ex(a)
    elif a.cmd == "unparsed":
        seen = 0
        for ex in data["unparsed_examples"]:
            print(f"{ex['date']}  {ex['line'][:100]}")
            seen += 1
            if seen >= a.limit:
                break


if __name__ == "__main__":
    main()
