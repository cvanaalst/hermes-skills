#!/usr/bin/env python3
"""Fetch current price + availability for every model in history.json.

Prints one JSON object per model on stdout (ndjson). A model whose page cannot be
fetched gets "price": null and a non-200 http_status -- never a guessed price.

Usage:
    python scripts/collect.py [--history assets/history.json]
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
HEADERS = {"User-Agent": UA, "Accept-Language": "en-BE,en;q=0.9,nl-BE;q=0.8"}


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")


def parse_coolblue(html):
    """Price/availability live in the JSON-LD Product block."""
    price = avail = None
    for blob in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.S
    ):
        try:
            data = json.loads(blob)
        except Exception:
            continue
        for obj in data if isinstance(data, list) else [data]:
            if not isinstance(obj, dict) or obj.get("@type") != "Product":
                continue
            offers = obj.get("offers")
            offers = offers[0] if isinstance(offers, list) and offers else offers
            if isinstance(offers, dict):
                price = offers.get("price", price)
                avail = (offers.get("availability") or "").split("/")[-1] or avail
    return price, avail


def parse_vandenborre(html):
    """Vanden Borre is static HTML: &euro;&nbsp;1.999,00"""
    m = re.search(r"&euro;&nbsp;([\d.]+),(\d\d)", html)
    if not m:
        return None, None
    price = float(m.group(1).replace(".", "") + "." + m.group(2))
    avail = "OutOfStock" if "Niet beschikbaar" in html else "InStock"
    return price, avail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", default="assets/history.json")
    args = ap.parse_args()

    with open(args.history, encoding="utf-8") as fh:
        data = json.load(fh)

    for model in data["models"]:
        url = model.get("url", "")
        rec = {
            "id": model["id"],
            "name": model["name"],
            "url": url,
            "price": None,
            "availability": None,
            "http_status": None,
            "note": "",
        }
        try:
            html = fetch(url)
            rec["http_status"] = 200
            if "coolblue" in url:
                price, avail = parse_coolblue(html)
            elif "vandenborre" in url:
                price, avail = parse_vandenborre(html)
            else:
                price, avail = parse_coolblue(html)
            rec["price"] = float(price) if price is not None else None
            rec["availability"] = avail
            if rec["price"] is None:
                rec["note"] = "price not found in page (layout change?)"
        except urllib.error.HTTPError as exc:
            rec["http_status"] = exc.code
            rec["note"] = "delisted or blocked" if exc.code == 404 else f"HTTP {exc.code}"
        except Exception as exc:  # noqa: BLE001 - reported, never fatal
            rec["note"] = f"fetch failed: {exc.__class__.__name__}"
        print(json.dumps(rec, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
