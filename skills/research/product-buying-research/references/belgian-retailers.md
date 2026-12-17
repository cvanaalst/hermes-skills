# Belgian retailers — how to fetch prices, and what delivery costs

Prices checked in Belgium include 21% VAT. Delivery is free on large electronics at every major chain below; installation/wall-mounting is a separate paid service.

| Retailer | Fetch method | Delivery | Notes |
|---|---|---|---|
| Coolblue (coolblue.be, same backend as .nl) | raw `urllib` with a desktop UA for category pages (embedded `ItemList` JSON) and product pages (`ld+json`); markdown extraction drops the price | Free delivery; large TVs to the doorstep / ground floor if no lift; installation ~€69; free returns | Two page templates: brand × model-year listings (`/en/televisions/sony/2026`, ~22 products a page, append `?page=N`) carry the `ItemList`; some top-level filters (`/en/televisions/oled`, `/en/televisions/65-inch`) render the grid client-side and parse to zero products. Product page JSON-LD gives `offers.price` + `availability` (InStock / OutOfStock) |
| MediaMarkt (mediamarkt.be) | `web_extract` (raw fetch is refused) | Free shipping above €50 | Anchor on `Art.-Nr.` — the price is the first `€X.XXX,00` after it; a bare euro regex over the whole page picks up carousel and related-product prices. The page states delivery feasibility separately: "Helaas geen bezorging mogelijk" means listed but unshippable — treat as out of stock. `search.html` and the category grids are 403 / client-rendered, so the MediaMarkt assortment cannot be censused — check individual product URLs if they surface in a search, otherwise declare it an unchecked gap rather than implying full market coverage |
| Vanden Borre (vandenborre.be, Fnac group) | raw `urllib` works; brand listing pages are server-rendered with name + price + stock in text | Free home delivery; slot shown per postcode | Shows cashback lines as "Cashback Sony: €100 — na cashback €X" — read the net, not the headline. On a product page the shelf price repeats immediately after the model name and again in the "Diensten en garantie" block; the real stock signal is the delivery sentence there ("Levering aan huis: vanaf do. 26 november", "Binnen 3-7 dagen"), not a badge. Nav rails and cross-sell bundles inject dozens of unrelated € values — anchor on the model code. Fnac BE (nl.fnac.be) carries the same group assortment but refuses plain fetches; read the model on vandenborre.be rather than fighting the block |
| Krëfel (krefel.be) | `web_extract` (raw fetch errors) | Free, next day before 22:00 | Category pages follow `/nl/c/<slug>` (`/nl/c/dab-radios`, `/nl/c/radios-en-wekkers`) and are server-rendered: brand counts in the filter rail, price plus strikethrough promo, and "Beschikbaar in N winkels" per product. Also flags "Nooit meer leverbaar" on discontinued models — useful for spotting last-year stock |
| Frans De Smet (fransdesmet.be / fransdesmet.ccvshop.be) | raw `urllib` works | Free delivery option, or pick up | Independent TV specialist; aggressive pricing, 5-year warranty ~€100, quote-based |
| bol.com (bol.com/be) | `web_extract` on the **search** page `/be/nl/s/?searchtext=<query>`; it carries name, price, rating, the stock sentence ("Op voorraad. Voor 14:30 uur besteld, morgen in huis") and "Verkoop door <seller>" per row. Product pages are useless for price: `web_extract` returns the description with the buybox missing (JS-rendered), and raw `urllib` is refused (403), so there is no `ld+json` route | Free from €25, 30-day returns | The premium-brand spine of the Belgian market when Coolblue/Krëfel do not stock a brand. Rapid successive fetches return **403**: run search fetches sequentially with ~8s between them and retry once after a further ~6s — a batched/parallel call fails while the same URLs succeed one at a time. Distinguish "Verkoop door bol" from a marketplace seller: warranty and returns differ, and a marketplace lead time ("Uiterlijk 7 december in huis") is not the bol next-day promise. |
| Amazon.com.be | `web_extract` | Varies by seller | Good for brands without Belgian retail distribution; check seller and warranty, not just price |
| beslist.be / vergelijk.be / tweakers Pricewatch | `web_search` snippets | — | Lowest-price aggregators; use to confirm a price is not a one-shop outlier, not as the citation |

## Where the price hides on bol.com

Two markdown templates come back from the same search URL, so parse both: some pages render blocks as `## Title` on its own line, others as `[## Title](product-url)`. `re.split(r'\[?##\s', text)` matches both; inside each block, the price is `prijs van dit product is '(\d+)' euro en '(\d+)'`, stock is `Op voorraad|Uiterlijk <date> in huis|Meer verkopers vanaf`, and the seller is a `Verkoop door` line (absent = bol itself).

A fetch can return a full navigation shell (category tree, "Choisissez votre bol") with zero product blocks — that is a template the parser does not cover, not an empty assortment; refetch once before concluding anything.

**An accessories-only result set means the appliance is not listed.** bol's search fuzzy-matches every token, so searching `<brand> <model>` and receiving replacement filters, hygienic solution or mats (and unrelated products) is the answer to "is it on bol": no. Treat that as a verified gap, not a failed search, and say so in the report. This is the normal outcome for strong German-market models — the tested SKU is often absent while a sibling revision is on the shelf.

## Where the price hides on Coolblue

Category pages embed a schema.org `ItemList` of ~22 products per page (append `?page=2`, `?page=3` …) with `name`, `price`, `availability` and canonical URL per product. `scripts/coolblue_scan.py` parses it. Product pages carry a separate `ld+json` `Product` block; the visible price is rendered by JS and does not survive markdown extraction. Escaped JSON inside the page source also carries financing examples ("Net credit amount €…", instalments) — never read those as the price; the `ld+json` `offers.price` is the only reliable one.

The product URL is slug-derived and the `ItemList` carries the canonical one (`/product/<id>/<brand>-<model>.html`). Take it verbatim — do not build `/product/<id>/x.html` or invent a slug from the model name. A placeholder URL 404s, and a URL you never opened is a citation you cannot make.

## Belgium-specific practicalities

- Sale calendar: Black Friday weeks start early November (Black Friday itself is the last Friday of November); most "-X%" prices revert within days of the end. Always date-stamp.
- Ecocheques badges appear on some electronics listings (MediaMarkt, Vanden Borre) — worth a line in the answer if the user is Flemish.
- Cashback promotions (Sony, Samsung, LG) are post-purchase claims through the manufacturer, with a claim window; quote shelf price and net separately.
- Physical chains (Krëfel, Vanden Borre, MediaMarkt) price-match and run store-only bundles; the online price is not always the store price.
