#!/usr/bin/env python3
"""Scan a Coolblue (be/nl) category or filter page into a price+stock listing.

Coolblue category pages embed a schema.org ItemList of ~22 products per page;
product pages embed an ld+json Product block. This script reads the embedded
JSON rather than the rendered price, which markdown extraction loses.

Usage:
    python coolblue_scan.py "https://www.coolblue.be/en/televisions/smart-tv/google-tv"
    python coolblue_scan.py <url> --pages 4 --match 65
    python coolblue_scan.py <url> --match 65 --max-price 1500

Output: one line per product, most expensive first:
    price | availability | name | product id | url
"""
import argparse
import re
import sys
import urllib.request

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept-Language": "en-BE,en;q=0.9,nl;q=0.8",
}

ITEM_RE = re.compile(
    r'\{"@context":"https://schema\.org","@type":"Product","@id":"'
    r'(https://www\.coolblue\.(?:be|nl)/(?:en|nl|fr)/product/\d+/[^"]+)"'
    r'.*?\}\}(?=,|\])'
)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "ignore")


def parse_page(html_text: str):
    out = []
    for m in ITEM_RE.finditer(html_text):
        blob = m.group(0)
        name = re.search(r'"name":"([^"]+)"', blob)
        price = re.search(r'"price":"?([\d.,]+)"?', blob)
        avail = re.search(r'"availability":"https://schema\.org/(\w+)"', blob)
        pid = re.search(r'/product/(\d+)/', m.group(1))
        if not (name and price):
            continue
        try:
            value = float(price.group(1).replace(".", "").replace(",", "."))
        except ValueError:
            continue
        out.append(
            {
                "name": name.group(1).replace('\\"', '"'),
                "price": value,
                "availability": avail.group(1) if avail else "?",
                "id": pid.group(1) if pid else "?",
                "url": m.group(1),
            }
        )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--pages", type=int, default=3, help="pages to walk (?page=N)")
    ap.add_argument("--match", default=None, help="substring filter on the product name, e.g. 65")
    ap.add_argument("--max-price", type=float, default=None)
    args = ap.parse_args()

    products = {}
    for page in range(1, args.pages + 1):
        url = args.url if page == 1 else f"{args.url}{'&' if '?' in args.url else '?'}page={page}"
        try:
            for p in parse_page(fetch(url)):
                products[p["url"]] = p
        except Exception as exc:  # noqa: BLE001 - report and keep earlier pages
            print(f"# page {page} failed: {exc}", file=sys.stderr)
            break

    rows = sorted(products.values(), key=lambda p: -p["price"])
    if not rows:
        print(
            "# no products parsed - this URL's grid is client-rendered; try the "
            "brand x year variant instead, e.g. "
            "/en/televisions/<brand>/<year>?page=N",
            file=sys.stderr,
        )
        return 1
    for p in rows:
        if args.match and args.match.lower() not in p["name"].lower():
            continue
        if args.max_price is not None and p["price"] > args.max_price:
            continue
        print(f"{p['price']:>8.0f} | {p['availability']:11} | {p['name'][:58]:58} | {p['id']} | {p['url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
