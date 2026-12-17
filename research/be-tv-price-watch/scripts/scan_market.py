#!/usr/bin/env python3
"""Weekly market re-enumeration for the 65" Belgian TV shortlist.

Walks Coolblue.be brand x model-year listing pages (server-rendered, 22 products
per page), filters to the 65-inch sets above the price bar, and diffs the result
against the previous scan so the run knows which models are genuinely new.

This is the discovery half of the weekly job: `collect.py` can only re-price the
models already in `history.json`, so without this scan the registry would be
frozen at whatever the first research pass found.

Prints one JSON object on stdout. Writes the state file
`assets/scans/<ISO week>.json` (pass --no-write to skip) and a human list
`assets/scans/<ISO week>.txt`. Nothing here touches `history.json` — adding a
model stays a deliberate step because entry also needs a cited review.

Usage:
    python scripts/scan_market.py [--history assets/history.json]
                                  [--bar 900] [--pages 6] [--no-write]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept-Language": "en-BE,en;q=0.9,nl;q=0.8",
}
BASE = "https://www.coolblue.be/en/televisions/{brand}/2026"
BRANDS = ("samsung", "lg", "philips", "hisense", "tcl", "sony")

ITEM_RE = re.compile(
    r'\{"@context":"https://schema\.org","@type":"Product","@id":"'
    r'(https://www\.coolblue\.(?:be|nl)/(?:en|nl|fr)/product/\d+/[^"]+)"'
    r'.*?\}(?=,|\])'
)
SIZE_RE = re.compile(r"\b65\b")
ACCESSORY_RE = re.compile(r"soundbar|theater bar|beugel|bracket|standaard|voet", re.I)


def num(raw: str) -> float | None:
    """Parse a Coolblue price string.

    BE pages emit both `1.099` (thousands dot) and `1099.00` (decimal dot), so a
    blanket replace of '.' then ',' mangles one of them. Decide by the tail.
    """
    s = str(raw).strip().replace("€", "").replace(" ", "").replace("\u00a0", "")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")           # 1.099,00
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = head.replace(".", "") + ("." + tail if len(tail) == 2 else tail)  # 1.099,00 / 1,099
    elif "." in s:
        head, _, tail = s.rpartition(".")
        if len(tail) == 3 and head:                        # 1.099 -> 1099
            s = head + tail
    try:
        return float(s)
    except ValueError:
        return None


def fetch(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "ignore")


def parse_listing(html: str) -> list[dict]:
    out = []
    for m in ITEM_RE.finditer(html):
        blob = m.group(0)
        name = re.search(r'"name":"((?:[^"\\]|\\.)*)"', blob)
        price = re.search(r'"price":"?([\d.,]+)"?', blob)
        avail = re.search(r'"availability":"https://schema\.org/(\w+)"', blob)
        pid = re.search(r"/product/(\d+)/", m.group(1))
        if not (name and price and pid):
            continue
        value = num(price.group(1))
        if value is None:
            continue
        out.append({
            "id": pid.group(1),
            "name": name.group(1).replace('\\"', '"'),
            "price": value,
            "availability": avail.group(1) if avail else "?",
            "url": m.group(1),
            "bundle": bool("+" in name.group(1) or re.search(r"theater bar|soundbar", name.group(1), re.I)),
        })
    return out


def product_key(p: dict) -> str:
    return p["id"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", default="assets/history.json")
    ap.add_argument("--scans", default="assets/scans")
    ap.add_argument("--bar", type=float, default=900.0, help="minimum price to be a candidate")
    ap.add_argument("--pages", type=int, default=6)
    ap.add_argument("--brands", default=",".join(BRANDS))
    ap.add_argument("--no-write", action="store_true", help="print only, write no state file")
    ap.add_argument("--week", default=None, help="ISO week override (default: current)")
    args = ap.parse_args()

    when = datetime.now(timezone.utc)
    week = args.week or f"{when.isocalendar()[0]}-W{when.isocalendar()[1]:02d}"

    history = json.loads(Path(args.history).read_text(encoding="utf-8"))
    tracked_urls = {m.get("url", "") for m in history.get("models", [])}
    tracked_ids = {u.split("/product/")[1].split("/")[0] for u in tracked_urls if "/product/" in u}

    products: dict[str, dict] = {}
    pages_ok, failures = 0, []
    for brand in [b.strip() for b in args.brands.split(",") if b.strip()]:
        for page in range(1, args.pages + 1):
            url = BASE.format(brand=brand) + ("" if page == 1 else f"?page={page}")
            try:
                found = parse_listing(fetch(url))
            except urllib.error.HTTPError as exc:
                if exc.code == 404:      # past the brand's page count: normal stop
                    break
                failures.append({"url": url, "error": f"HTTP {exc.code}"})
                break
            except Exception as exc:  # noqa: BLE001 - reported, never fatal
                failures.append({"url": url, "error": exc.__class__.__name__})
                break
            pages_ok += 1
            if not found:
                break
            for p in found:
                products[product_key(p)] = p

    if not products:
        print(json.dumps({"week": week, "error": "no products parsed", "failures": failures},
                         ensure_ascii=False))
        return 1

    matched = [p for p in products.values() if SIZE_RE.search(p["name"]) and not ACCESSORY_RE.search(p["name"])]
    qualified = sorted(
        [p for p in matched if p["price"] >= args.bar and not p["bundle"]],
        key=lambda p: -p["price"],
    )

    scans = Path(args.scans)
    previous, prev_week, prev_file = {}, None, None
    if scans.is_dir():
        for path in sorted(scans.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            previous = {p["id"]: p for p in data.get("qualified", [])}
            prev_week = data.get("week") or path.stem
            prev_file = path.name

    stamp = when.strftime("%Y-%m-%dT%H%M%S")
    tracked_hits = [p for p in products.values() if p["id"] in tracked_ids]
    tracked_missing = sorted(tracked_ids - {p["id"] for p in products.values()})

    new_since_last = [p for p in qualified
                      if p["id"] not in tracked_ids and p["id"] not in previous]
    pending = [p for p in qualified
               if p["id"] not in tracked_ids and p["id"] in previous]
    disappeared = [previous[i] for i in previous
                   if i not in {p["id"] for p in qualified}] if previous else []

    result = {
        "week": week,
        "scanned_utc": when.strftime("%Y-%m-%d %H:%M"),
        "brands": [b.strip() for b in args.brands.split(",") if b.strip()],
        "pages_ok": pages_ok,
        "failures": failures,
        "products_seen": len(products),
        "size_matched_65": len(matched),
        "bar_eur": args.bar,
        "qualified_count": len(qualified),
        "tracked_in_listing": len(tracked_hits),
        "tracked_missing_from_listing": tracked_missing,
        "previous_scan_week": prev_week,
        "previous_scan_file": prev_file,
        "new_since_last_scan": new_since_last,
        "pending_untracked": pending,
        "disappeared_since_last_scan": disappeared,
        "qualified": qualified,
    }
    print(json.dumps(result, ensure_ascii=False, indent=1))

    if not args.no_write:
        scans.mkdir(parents=True, exist_ok=True)
        (scans / f"{stamp}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False),
                                             encoding="utf-8")
        lines = [
            f"# 65\" candidate scan {week} · {when:%Y-%m-%d %H:%M} UTC",
            f"# {len(products)} products seen, {len(matched)} at 65 inch, "
            f"{len(qualified)} above € {int(args.bar)}; tracked in listing: {len(tracked_hits)}",
            f"# previous scan: {prev_file or 'none'}",
            "",
        ]
        for tag, items in (("NEW", new_since_last), ("PENDING", pending)):
            for p in items:
                lines.append(f"{tag:8} €{int(p['price']):>6} {p['availability']:11} "
                             f"{p['id']} {p['name']}")
        (scans / f"{stamp}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"state: {scans / (stamp + '.json')}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
