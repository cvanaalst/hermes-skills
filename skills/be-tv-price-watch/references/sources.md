# Data sources (verified 19 Nov 2026)

## Primary: Coolblue.be

Raw HTML works with a browser User-Agent (`urllib` + UA is enough; plain `requests`
without UA gets 403). Price and availability sit in the JSON-LD `Product` object:

```
"offers": {"@type": "Offer", "price": 2499, "priceCurrency": "EUR",
           "availability": "https://schema.org/InStock"}
```

The visible price widget is client-rendered and absent from raw HTML. Don't scrape `€`.

### Listing endpoint (for discovering models, not prices per se)

`https://www.coolblue.be/en/televisions/<brand>/2026` returns 22 products per page and
carries the full `ItemList` JSON-LD **including price and availability**. Paginate with
`?page=N` (4-5 pages per brand). Brands: samsung, lg, philips, hisense, tcl, sony.
Note: category pages like `/televisions/oled` are lazy-rendered and carry no Product
JSON-LD — use the brand/year pages instead.

Parsing detail (cost an hour once): `itemListElement` entries are **Product objects
directly**, not `{"item": {...}}` wrappers — read `url`/`@id`, `name`, `offers.price`
off each entry. Pages past a brand's page count return HTTP 404, so stop on the first
error rather than treating it as a block. Output of the entrant scan is kept in
`assets/scans/entrants-<date>.txt` so consecutive weeks can be diffed.

## Secondary (cross-check)

| Shop | Method | Notes |
|---|---|---|
| MediaMarkt.be | `web_extract` | `urllib` gets 403. Parse the first `€ X.XXX,00` after `Art.-Nr.`; carousels inject other prices earlier. Free shipping > €50. |
| Vanden Borre | `urllib` | Static HTML, `&euro;&nbsp;1.999,00`. Free home delivery. Often lists Sony cashback. |
| Krëfel | `web_extract` | Blocks `urllib` (500). Free next-day delivery. |

## Tracked models (Coolblue product IDs)

| Model | ID | Nov-2026 price |
|---|---|---|
| Samsung S99H 65 | 978717 | € 2.499 |
| LG G6 65 | 977591 | € 2.199 |
| Sony Bravia 8 II 65 | 962908 | € 2.399 |
| Philips OLED951 65 | 981675 | € 2.969 |
| Sony Bravia 9 II 65 | 980691 | € 3.799 (out of stock) |
| LG C6 65 | 977596 | € 1.749 |
| Samsung S90H 65 | 978726 | € 1.699 |
| Hisense UR9S 65 | 979166 | € 1.499 |
| Philips OLED811 65 | 981672 | € 1.799 |
| TCL C8L / C89L 65 | 978446 | € 1.099 |

URL shape: `https://www.coolblue.be/en/product/<id>/<slug>.html` — the slug is cosmetic,
the numeric ID is what resolves.

## Review sources that hold up week to week

- **FWD.nl** (Eric Beeckmans) — lab measurements: nits on 2/5/10/100% windows, dimming
  zones, ANSI contrast, input lag. Best single source for Belgian-relevant models.
- **TechFi.nl** — same test rig, shorter form.
- **What Hi-Fi**, **TechRadar**, **Tom's Guide**, **FlatpanelsHD**, **Wired** — verdicts.
- **RTINGS** — blocked to plain fetches; use the search snippet or skip.

Anti-pattern: retailer "expert" pros/cons are marketing copy. Use only for stock/spec
facts, never as the basis of a ranking.
