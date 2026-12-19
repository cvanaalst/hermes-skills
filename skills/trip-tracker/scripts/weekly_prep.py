#!/usr/bin/env python3
"""Weekly trip review prep: what changed since the last review, what is still open.

Reads the trip folders (via sync_trips helpers), compares each active trip's standard files
against the stored snapshot, and prints a markdown briefing for the cron agent.

Usage:
  weekly_prep.py [--no-update] [--json]

State: /opt/data/workspace/.weekly-review-state.json (per slug: sha256 per file).
`--no-update` (or dry run) leaves the state untouched; default updates it after printing.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sync_trips as st  # noqa: E402

STATE = Path("/opt/data/workspace/.weekly-review-state.json")


def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text())
        except Exception:
            pass
    return {"trips": {}}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def section(text, titles):
    for t in titles:
        m = re.search(rf"^##\s*{re.escape(t)}\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
        if m:
            return m.group(1).strip()
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-update", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    from datetime import date as _date, datetime as _dt, timezone as _tz
    today = _date.today()
    state = load_state()
    prev = state.get("trips", {})
    new_state = {"trips": dict(prev)}

    folders = sorted([p for p in st.WORKSPACE.iterdir() if st.is_trip_folder(p)], key=lambda p: p.name)
    vault_notes = {p.stem: p for p in st.VAULT_TRIPS.glob("*.md")} if st.VAULT_TRIPS.exists() else {}

    active, archived_flags = [], []
    for folder in folders:
        slug = folder.name
        note = vault_notes.get(slug)
        fm = st.frontmatter(note.read_text()) if note else {}
        start, end = st.parse_date(fm.get("start", "")), st.parse_date(fm.get("end", ""))
        if not (start and end):
            start, end = st.dates_from_text(folder)
        if not (start and end):
            active.append((slug, folder, None, None, "no dates"))
            continue
        if today > end and not st.archive_exists(slug):
            archived_flags.append((slug, (today - end).days))
            continue
        if start <= today <= end:
            phase = "underway"
        elif today < start:
            phase = "upcoming"
        else:
            continue  # archived
        active.append((slug, folder, start, end, phase))

    rows, report = [], []
    report.append(f"# Weekly trip review prep — {today.isoformat()}")
    report.append("")
    report.append(f"Active trips: **{len(active)}** · state snapshot: `{STATE}`")
    if archived_flags:
        report.append("")
        report.append("## Returned, archive note missing")
        for slug, days in archived_flags:
            report.append(f"- `{slug}`: returned {days} day(s) ago — run trip-archive")
    report.append("")

    for slug, folder, start, end, phase in active:
        note = vault_notes.get(slug)
        fm = st.frontmatter(note.read_text()) if note else {}
        files = {}
        for name in st.STANDARD + ["flights.md"]:
            f = folder / name
            if f.exists():
                files[name] = sha(f)
        old = prev.get(slug, {}).get("files", {})
        if not old:
            changed = ["all (first review)"]
        else:
            changed = sorted([n for n, h in files.items() if old.get(n) != h] +
                             [n for n in old if n not in files])
            changed = changed or ["no file changed"]
        new_state["trips"][slug] = {"files": files, "captured": _dt.now(_tz.utc).isoformat(timespec="seconds")}

        brief = (folder / "brief.md").read_text() if (folder / "brief.md").exists() else ""
        status = fm.get("status", "") or st.status_from_brief(brief)
        oq = (folder / "open-questions.md").read_text() if (folder / "open-questions.md").exists() else ""
        unresolved = section(oq, ["Unresolved", "Open questions"])
        booking = section(oq, ["Booking order and when", "Booking order"])
        days_to = (start - today).days if start else None
        when = f"{start} → {end}" if start else "no dates"
        phase_txt = phase + (f" — {days_to} days to start" if phase == "upcoming" and days_to is not None else
                             (f" — {abs((today-end).days)} days left" if phase == "underway" else ""))
        hint = dict(
            flights_booked=bool(re.search(r"flight[^.\n]*\b(booked|paid)\b", status, re.I)),
            hotel_booked=bool(re.search(r"hotel[^.\n]*\b(booked|paid)\b", status, re.I)),
        )
        r = dict(slug=slug, phase=phase, start=str(start) if start else "", end=str(end) if end else "",
                 days_to_start=days_to, status=status, changed=changed, hint=hint,
                 folder=str(folder), vault=str(note) if note else "")
        rows.append(r)

        report.append(f"## {slug} — {fm.get('destination', slug)} — {when} — {phase_txt}")
        report.append(f"- Folder: `{folder}` · vault note: " + (f"`{note}`" if note else "MISSING"))
        report.append(f"- Status: {status or '(none recorded — ask Chris / check the brief)'}")
        report.append(f"- Booked hints from status line: flights={'booked' if hint['flights_booked'] else 'NOT indicated'}, "
                      f"hotel={'booked' if hint['hotel_booked'] else 'NOT indicated'}")
        report.append(f"- Changed since last review: {', '.join(changed)}")
        if unresolved:
            report.append("- Unresolved items:")
            for line in unresolved.splitlines():
                if line.strip():
                    report.append("  " + line.rstrip())
        if booking:
            report.append("- Booking / deadline plan (from open-questions.md):")
            for line in booking.splitlines():
                if line.strip():
                    report.append("  " + line.rstrip())
        report.append("")

    text = "\n".join(report)
    if not a.no_update:
        STATE.write_text(json.dumps(new_state, indent=2, default=str))
    if a.json:
        print(json.dumps(dict(briefing=text, rows=rows, archived=archived_flags), indent=2, default=str))
    else:
        print(text)


if __name__ == "__main__":
    main()
