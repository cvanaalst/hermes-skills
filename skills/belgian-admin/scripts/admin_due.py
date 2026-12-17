#!/usr/bin/env python3
"""Belgian admin deadlines store: list what is due, mark done, roll recurring items.

State file: $HERMES_HOME/data/admin/deadlines.json
Stdlib only. Never invents a deadline — every date has a source note.

Usage:
  admin_due.py list [--days 90] [--json]
  admin_due.py add   --name "Tax return 2026" --due 2027-06-30 [--recur yearly|monthly|none]
                     [--category tax] [--note "..."] [--source "..."]
  admin_due.py done  --id tax-return-2026
  admin_due.py remove --id <id>
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path


def store_path() -> Path:
    home = os.environ.get("HERMES_HOME") or os.path.expanduser("~/.hermes")
    return Path(home) / "data" / "admin" / "deadlines.json"


def load() -> list[dict]:
    p = store_path()
    if not p.is_file():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("items", [])
    except Exception:
        return []


def save(items: list[dict]) -> None:
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"items": items}, indent=2, ensure_ascii=False) + "\n",
                 encoding="utf-8")


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def parse_day(s: str) -> dt.date:
    return dt.date.fromisoformat(s.strip())


def advance(due: dt.date, recur: str, today: dt.date) -> dt.date:
    """Next occurrence strictly after today."""
    if recur == "yearly":
        d = due
        while d <= today:
            try:
                d = d.replace(year=d.year + 1)
            except ValueError:  # 29 Feb -> 28 Feb next year
                d = d.replace(year=d.year + 1, day=28)
        return d
    if recur == "monthly":
        d = due
        while d <= today:
            y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
            try:
                d = d.replace(year=y, month=m)
            except ValueError:
                d = d.replace(year=y, month=m, day=28)
        return d
    return due


def cmd_list(a) -> int:
    items = load()
    today = dt.date.today()
    rows = []
    for it in items:
        try:
            due = parse_day(it["due"])
        except Exception:
            continue
        days = (due - today).days
        if days <= a.days:
            rows.append((days, it, due))
    rows.sort(key=lambda r: r[0])
    if a.json:
        print(json.dumps([{**it, "days": d} for d, it, _ in rows], indent=2))
        return 0
    if not rows:
        print(f"nothing due in the next {a.days} days")
        return 0
    for days, it, due in rows:
        flag = "OVERDUE" if days < 0 else f"in {days}d"
        rec = "" if it.get("recur", "none") == "none" else f"  [repeats {it['recur']}]"
        print(f"{due.isoformat()}  {flag:>8}  {it['name']}{rec}")
        detail = " · ".join(x for x in (it.get("category"), it.get("note"),
                                        it.get("source")) if x)
        if detail:
            print(f"{'':22}  {detail}")
        print(f"{'':22}  id={it['id']}")
    return 0


def cmd_add(a) -> int:
    items = load()
    due = parse_day(a.due)
    item = {"id": a.id or slugify(a.name), "name": a.name, "due": due.isoformat(),
            "recur": a.recur, "category": a.category or "", "note": a.note or "",
            "source": a.source or ""}
    if any(x["id"] == item["id"] for x in items):
        print(f"id already exists: {item['id']} (use remove first)", file=sys.stderr)
        return 1
    items.append(item)
    save(items)
    print(f"added {item['id']} due {item['due']} ({item['recur']})")
    return 0


def cmd_done(a) -> int:
    items = load()
    today = dt.date.today()
    for it in items:
        if it["id"] == a.id:
            if it.get("recur", "none") == "none":
                it["done"] = today.isoformat()
                print(f"{it['id']} marked done")
            else:
                due = parse_day(it["due"])
                nxt = advance(due, it["recur"], max(today, due))
                it["due"] = nxt.isoformat()
                it["last_done"] = today.isoformat()
                print(f"{it['id']} done; next due {it['due']}")
            save(items)
            return 0
    print(f"no item with id {a.id}", file=sys.stderr)
    return 1


def cmd_remove(a) -> int:
    items = load()
    kept = [x for x in items if x["id"] != a.id]
    if len(kept) == len(items):
        print(f"no item with id {a.id}", file=sys.stderr)
        return 1
    save(kept)
    print(f"removed {a.id}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list"); p.add_argument("--days", type=int, default=90)
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_list)

    p = sub.add_parser("add")
    p.add_argument("--name", required=True); p.add_argument("--due", required=True)
    p.add_argument("--recur", choices=["none", "yearly", "monthly"], default="none")
    p.add_argument("--category"); p.add_argument("--note"); p.add_argument("--source")
    p.add_argument("--id"); p.set_defaults(fn=cmd_add)

    p = sub.add_parser("done"); p.add_argument("--id", required=True); p.set_defaults(fn=cmd_done)
    p = sub.add_parser("remove"); p.add_argument("--id", required=True); p.set_defaults(fn=cmd_remove)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
