#!/usr/bin/env python3
"""Build the cross-trip register: /opt/data/workspace/trips.md

Scans trip folders in /opt/data/workspace and pairs them with vault notes in
/opt/data/obsidian-vault/memory/trips. Read-only on sources; only trips.md is written.

Usage:
  sync_trips.py            write the register (default)
  sync_trips.py --stdout  print the register without writing
  sync_trips.py --json    print JSON rows + flags
"""
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

WORKSPACE = Path("/opt/data/workspace")
VAULT_TRIPS = Path("/opt/data/obsidian-vault/memory/trips")
VAULT_INBOX = Path("/opt/data/obsidian-vault/inbox/hermes")
REGISTER = WORKSPACE / "trips.md"
STANDARD = ["brief.md", "shortlist.md", "itinerary.md", "budget.md", "prices.md", "open-questions.md"]
EXCLUDE_DIRS = {"travellers", "hermes-skills", "hermes-agents", "family-tree-app"}


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def parse_date(s):
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d").date()
    except Exception:
        return None


MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def dates_from_text(folder):
    """Fallback when the vault note lacks start/end: read a '18 Dec 2026 → 20 Dec 2026'
    style range from shortlist.md or brief.md."""
    pat = re.compile(
        r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(\d{4})\s*(?:→|->|–|-|to)\s*"
        r"(?:[A-Za-z]{3}\s+)?(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(\d{4})")
    for name in ("shortlist.md", "brief.md", "itinerary.md"):
        f = folder / name
        if not f.exists():
            continue
        m = pat.search(f.read_text())
        if m:
            d1, m1, y1, d2, m2, y2 = m.groups()
            try:
                return (date(int(y1), MONTHS[m1[:3].title()], int(d1)),
                        date(int(y2), MONTHS[m2[:3].title()], int(d2)))
            except Exception:
                continue
    return None, None


def status_from_brief(text):
    m = re.search(r"\*\*Status:\*\*\s*(.+)", text)
    return m.group(1).strip() if m else ""


def first_open_item(text):
    m = re.search(r"^##\s*Unresolved\s*$(.*)", text, re.M | re.S)
    if not m:
        m = re.search(r"^##\s*Open questions\s*$(.*)", text, re.M | re.S)
    if not m:
        return ""
    body = m.group(1)
    n = re.search(r"^\s*1\.\s*(.+)", body, re.M)
    if not n:
        return ""
    item = n.group(1).strip()
    item = re.sub(r"\*\*", "", item)
    return item if len(item) <= 110 else item[:107].rstrip() + "…"


def is_trip_folder(p):
    return p.is_dir() and p.name not in EXCLUDE_DIRS and any((p / f).exists() for f in STANDARD)


def archive_exists(slug):
    for d in (VAULT_INBOX, VAULT_TRIPS):
        if d.exists() and any(d.glob(f"*{slug}*archive*")):
            return True
    return False


def main():
    mode = "write"
    if "--stdout" in sys.argv:
        mode = "stdout"
    if "--json" in sys.argv:
        mode = "json"

    today = date.today()
    rows, flags = [], []

    folders = sorted([p for p in WORKSPACE.iterdir() if is_trip_folder(p)], key=lambda p: p.name)
    folder_slugs = {p.name for p in folders}
    vault_notes = {p.stem: p for p in VAULT_TRIPS.glob("*.md")} if VAULT_TRIPS.exists() else {}

    for vslug in sorted(vault_notes):
        if vslug not in folder_slugs:
            flags.append(("vault note without workspace folder", vslug))

    for folder in folders:
        slug = folder.name
        files_missing = [f for f in STANDARD if not (folder / f).exists()]
        note = vault_notes.get(slug)
        fm = frontmatter(note.read_text()) if note else {}
        dest = fm.get("destination", "")
        if not dest:
            # fall back to the slug: stockholm-2027-02 -> Stockholm
            m = re.match(r"([a-z]+)-\d{4}-\d{2}$", slug)
            dest = m.group(1).capitalize() if m else slug
        else:
            dest = dest.split(",")[0].strip()
        start, end = parse_date(fm.get("start", "")), parse_date(fm.get("end", ""))
        if not (start and end):
            start, end = dates_from_text(folder)
        status = fm.get("status", "") or status_from_brief((folder / "brief.md").read_text() if (folder / "brief.md").exists() else "")

        if start and end:
            if today < start:
                phase = "upcoming"
                days = (start - today).days
            elif start <= today <= end:
                phase = "underway"
                days = (end - today).days
            else:
                phase = "archived" if archive_exists(slug) else "archive due"
                days = (today - end).days
        else:
            phase, days = "no dates", None

        next_action = first_open_item((folder / "open-questions.md").read_text()) if (folder / "open-questions.md").exists() else ""

        rows.append(dict(slug=slug, destination=dest,
                         start=(start.isoformat() if start else ""),
                         end=(end.isoformat() if end else ""),
                         status=status, phase=phase, days=days, next_action=next_action,
                         folder=str(folder), vault=str(note) if note else ""))

        if not note:
            flags.append(("workspace folder without vault note", slug))
        if files_missing:
            flags.append(("missing standard file(s): " + ", ".join(files_missing), slug))
        if phase == "archive due":
            flags.append((f"returned {days} day(s) ago, no archive note", slug))
        if phase == "upcoming" and days is not None and days <= 14 and next_action:
            flags.append((f"starts in {days} day(s) with open item: {next_action}", slug))

    lines = ["# Trips — register", "",
             f"Generated {today.isoformat()} by trip-tracker (`scripts/sync_trips.py`) from the trip folders and vault notes. Do not edit by hand — edit the trip folder or the vault note and re-run.", "",
             "| Slug | Destination | Dates | Phase | Status | Next action | Workspace | Vault |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        dates = f"{r['start']} → {r['end']}" if r['start'] or r['end'] else "—"
        if r['days'] is not None:
            if r['phase'] == 'upcoming':
                phase = f"upcoming (in {r['days']}d)"
            elif r['phase'] == 'underway':
                phase = f"underway ({r['days']}d left)"
            elif r['phase'] == 'archive due':
                phase = f"archive due ({r['days']}d past)"
            else:
                phase = r['phase']
        else:
            phase = r['phase']
        vault = f"`memory/trips/{r['slug']}.md`" if r['vault'] else "—"
        lines.append(f"| `{r['slug']}` | {r['destination']} | {dates} | {phase} | {r['status'] or '—'} | {r['next_action'] or '—'} | `{r['folder']}` | {vault} |")

    lines += ["", "## Flags", ""]
    if flags:
        for msg, slug in flags:
            lines.append(f"- `{slug}`: {msg}")
    else:
        lines.append("- none")
    lines.append("")
    text = "\n".join(lines)

    if mode == "json":
        print(json.dumps(dict(generated=today.isoformat(), rows=rows, flags=flags), indent=2, default=str))
        return
    if mode == "stdout":
        print(text)
        return
    REGISTER.write_text(text)
    print(f"wrote {REGISTER} ({len(rows)} trip(s), {len(flags)} flag(s))")
    print(text)


if __name__ == "__main__":
    main()
