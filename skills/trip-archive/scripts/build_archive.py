#!/usr/bin/env python3
"""Build a post-trip archive skeleton to the vault inbox from a trip workspace.

Reads /opt/data/workspace/<trip>/*.md (brief, shortlist, itinerary, budget, prices,
open-questions) and writes a vault inbox note skeleton with the mechanical parts filled
in and the judgement sections marked TODO for the agent to complete with Chris.

Usage:
  build_archive.py --trip /opt/data/workspace/stockholm-2027-02 --slug stockholm-2027-02 \
                   [--destination "Stockholm"] [--start 2027-02-14] [--end 2027-02-21] \
                   [--vault /opt/data/obsidian-vault] [--stdout]
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

ORDER = ["brief.md", "shortlist.md", "itinerary.md", "budget.md", "prices.md",
         "open-questions.md"]


def first_heading(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("#"):
            return line.lstrip("# ").strip()
    return fallback


def budget_block(text: str) -> list[str]:
    """Copy the budget markdown table (header + numeric rows) — the spend side of the archive."""
    table = [l for l in text.splitlines() if l.strip().startswith("|")]
    if not table:
        return []
    out = []
    for i, l in enumerate(table):
        is_sep = set(l.replace("|", "").strip()) <= set("-: ")
        if i == 0:                       # keep the header row whatever it holds
            out.append(l)
        elif is_sep or re.search(r"\d", l):
            out.append(l)
    return out


def build(trip: Path, slug: str, dest: str, start: str, end: str) -> str:
    files = {}
    for name in ORDER:
        p = trip / name
        if p.is_file():
            files[name] = p.read_text(encoding="utf-8", errors="replace")
    extra = sorted(p.name for p in trip.glob("*.md") if p.name not in ORDER)

    title_dest = dest or slug
    dates = " – ".join(x for x in (start, end) if x) or "dates unknown"
    today = dt.date.today().isoformat()

    out = ["---",
           "agent: hermes",
           f"date: {today}",
           "folder: trips",
           f"project: {slug}-archive",
           "type: reference",
           f"trip: {slug}",
           f"destination: {title_dest}",
           f"start: {start}",
           f"end: {end}",
           "---",
           "",
           f"# {title_dest} {dates} — trip archive",
           "",
           "Post-trip record: what worked, what to avoid, actual spend, addresses worth",
           "keeping and durable preferences. Written from the workspace files, completed",
           "with Chris right after the trip.",
           "",
           "## What worked",
           "",
           "TODO — one bullet per thing that earned its place (hotel, route, restaurant,",
           "day trip, decision). Ask Chris before writing this.",
           "",
           "## What to avoid",
           "",
           "TODO — what was not worth it, what was a hassle, what to do differently.",
           "",
           "## Actual spend vs budget",
           ""]
    if "budget.md" in files:
        rows = budget_block(files["budget.md"])
        out += rows if rows else ["TODO — no table with numbers found in budget.md"]
    else:
        out += ["TODO — no budget.md in the workspace"]
    out += ["",
            "## Addresses and bookings worth keeping",
            "",
            "TODO — hotel, restaurants, sites (name + street + why). Booked references in",
            "the itinerary: see workspace itinerary.md.",
            "",
            "## Preferences to remember",
            "",
            "TODO — airline, seat, room, hotel type, pace: the rules for the next trip.",
            "",
            "## Source files",
            ""]
    for name, text in files.items():
        out.append(f"- `{name}` — {first_heading(text, name)}")
    for name in extra:
        out.append(f"- `{name}` (extra)")
    if not files:
        out.append("- (workspace empty)")
    out += ["",
            "## How this archive was made",
            "",
            "Workspace: `" + str(trip) + "` · script `trip-archive/scripts/build_archive.py`.",
            "Judgement sections were completed with Chris after the trip; numbers were copied",
            "from budget.md, not re-estimated.", ""]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trip", required=True, help="trip workspace directory")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--destination", default="")
    ap.add_argument("--start", default="")
    ap.add_argument("--end", default="")
    ap.add_argument("--vault", default=os.environ.get("OBSIDIAN_VAULT_PATH",
                                                      "/opt/data/obsidian-vault"))
    ap.add_argument("--stdout", action="store_true")
    a = ap.parse_args()

    trip = Path(a.trip)
    if not trip.is_dir():
        print(f"trip workspace not found: {trip}", file=sys.stderr)
        return 1
    text = build(trip, a.slug, a.destination, a.start, a.end)
    if a.stdout:
        print(text)
        return 0
    inbox = Path(a.vault) / "inbox" / "hermes"
    inbox.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d-%H%M")
    dest = inbox / f"{stamp}-{a.slug}-archive.md"
    dest.write_text(text, encoding="utf-8")
    print(f"wrote {dest}")
    print("Next: fill the TODO sections with Chris, then commit+push inbox/hermes/ "
          "(vault AGENTS.md), and the daily consolidation promotes it into memory/trips/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
