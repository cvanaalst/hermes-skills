#!/usr/bin/env python3
"""Fare-watch bookkeeping: one JSON per route/date watch, dated price history, alerts.

The agent fetches the price (LetsFG or a site) and calls `record`; this script stores it
and decides whether it is worth telling Chris. Stdlib only.

Store: $HERMES_HOME/watches/<slug>.json

Usage:
  fare_watch.py add    --slug stockholm-feb27 --label "BRU→ARN 14–21 Feb 2027" \
                       --route "BRU-ARN" --dates "2027-02-14..2027-02-21" \
                       --target 250 --currency EUR [--baseline 289] [--source letsfg] \
                       [--decision "book if <=250"] [--check-by 2027-01-15]
  fare_watch.py record --slug stockholm-feb27 --price 239 --source "LetsFG 2026-12-17"
                       [--currency EUR] [--note "..."]
  fare_watch.py list   [--json]
  fare_watch.py show   --slug stockholm-feb27
  fare_watch.py retire --slug stockholm-feb27 [--reason "booked"]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

DROP_ALERT_PCT = 5.0


def watch_dir() -> Path:
    home = os.environ.get("HERMES_HOME") or os.path.expanduser("~/.hermes")
    return Path(home) / "watches"


def path(slug: str) -> Path:
    return watch_dir() / f"{slug}.json"


def load(slug: str) -> dict | None:
    p = path(slug)
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def save(slug: str, data: dict) -> None:
    watch_dir().mkdir(parents=True, exist_ok=True)
    path(slug).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8")


def cmd_add(a) -> int:
    if load(a.slug):
        print(f"watch exists: {a.slug}", file=sys.stderr)
        return 1
    data = {"slug": a.slug, "label": a.label or a.slug, "route": a.route or "",
            "dates": a.dates or "", "target": a.target, "currency": a.currency or "EUR",
            "source": a.source or "", "decision": a.decision or "", "check_by": a.check_by,
            "created": dt.date.today().isoformat(), "status": "open",
            "history": []}
    if a.baseline is not None:
        data["baseline"] = a.baseline
    save(a.slug, data)
    print(f"watch {a.slug}: target {a.target} {data['currency']} "
          f"(baseline {data.get('baseline', '—')})")
    return 0


def cmd_record(a) -> int:
    w = load(a.slug)
    if not w:
        print(f"no watch {a.slug}", file=sys.stderr)
        return 1
    day = a.date or dt.date.today().isoformat()
    entry = {"date": day, "price": a.price, "currency": a.currency or w.get("currency", "EUR"),
             "source": a.source or "", "note": a.note or ""}
    prev = w["history"][-1]["price"] if w.get("history") else None
    base = w.get("baseline")
    w["history"].append(entry)
    if base is None:
        w["baseline"] = a.price
        base = a.price
    save(a.slug, w)

    delta_prev = f"{(a.price - prev) / prev * 100:+.1f}% vs last" if prev else "first recorded price"
    delta_base = f"{(a.price - base) / base * 100:+.1f}% vs baseline" if base else ""
    alert = a.price <= w["target"]
    drop = prev is not None and (prev - a.price) / prev * 100 >= DROP_ALERT_PCT
    print(f"{w['slug']}: {a.price} {entry['currency']} on {day} — {delta_prev}, {delta_base}")
    if alert:
        print(f"ALERT target hit: {a.price} <= {w['target']} {w['currency']}")
    if drop:
        print(f"ALERT drop: {delta_prev} since the last check")
    if not (alert or drop):
        print("no alert — inside threshold")
    if w.get("check_by") and day > w["check_by"]:
        print(f"NOTE: check_by {w['check_by']} has passed — decide or retire this watch")
    return 0


def cmd_list(a) -> int:
    out = []
    for p in sorted(watch_dir().glob("*.json")) if watch_dir().is_dir() else []:
        try:
            w = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if w.get("status") != "open":
            continue
        last = w["history"][-1] if w.get("history") else None
        out.append({"slug": w["slug"], "label": w.get("label"), "target": w.get("target"),
                    "last_price": last["price"] if last else None,
                    "last_date": last["date"] if last else None,
                    "decisions": w.get("decision"), "check_by": w.get("check_by")})
    if a.json:
        print(json.dumps(out, indent=2))
        return 0
    if not out:
        print("no open watches")
        return 0
    for r in out:
        print(f"{r['slug']:<24} target {r['target']:<6} last {r['last_price']} "
              f"({r['last_date']})  {r['label']}")
    return 0


def cmd_show(a) -> int:
    w = load(a.slug)
    if not w:
        print(f"no watch {a.slug}", file=sys.stderr)
        return 1
    print(f"{w['label']}  [{w['slug']}]  status={w['status']}")
    print(f"route {w.get('route')}  dates {w.get('dates')}  target {w['target']} {w['currency']}"
          f"  baseline {w.get('baseline')}")
    if w.get("decision"):
        print(f"decision: {w['decision']}")
    for h in w.get("history", []):
        print(f"  {h['date']}  {h['price']} {h['currency']}  {h.get('source')}  {h.get('note')}")
    return 0


def cmd_retire(a) -> int:
    w = load(a.slug)
    if not w:
        print(f"no watch {a.slug}", file=sys.stderr)
        return 1
    w["status"] = "retired"
    w["retired"] = dt.date.today().isoformat()
    w["reason"] = a.reason or ""
    save(a.slug, w)
    print(f"retired {a.slug}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("add")
    p.add_argument("--slug", required=True); p.add_argument("--label")
    p.add_argument("--route"); p.add_argument("--dates")
    p.add_argument("--target", type=float, required=True); p.add_argument("--baseline", type=float)
    p.add_argument("--currency"); p.add_argument("--source"); p.add_argument("--decision")
    p.add_argument("--check-by"); p.set_defaults(fn=cmd_add)

    p = sub.add_parser("record")
    p.add_argument("--slug", required=True); p.add_argument("--price", type=float, required=True)
    p.add_argument("--currency"); p.add_argument("--source"); p.add_argument("--date")
    p.add_argument("--note"); p.set_defaults(fn=cmd_record)

    p = sub.add_parser("list"); p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("show"); p.add_argument("--slug", required=True); p.set_defaults(fn=cmd_show)

    p = sub.add_parser("retire"); p.add_argument("--slug", required=True)
    p.add_argument("--reason"); p.set_defaults(fn=cmd_retire)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
