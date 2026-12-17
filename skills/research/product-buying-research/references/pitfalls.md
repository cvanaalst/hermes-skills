# Pitfalls — product-buying-research

Full list, moved out of SKILL.md on 2026-11-28 to keep the always-on body small.
Read this before shortlisting a category or ranking a model.

- Assuming brand = platform. Vendors migrate OS wholesale and previous-year models keep the old one — check the model, not the brand.
- Recommending a model no retailer can ship. Verify stock for every recommended entry, and demote out-of-stock flagships to "available to order, no stock today" with the date.
- Treating cross-market aliases as different products; it inflates the "top 10" with duplicates and produces contradictory prices.
- Quoting a cashback price as the shelf price. Say "€1,999, or €1,899 after the €100 claim".
- Trusting extracted markdown for prices. If the price is missing, the structured data is usually still there — parse that instead of guessing.
- Reading `scripts/coolblue_scan.py` prices literally on the Belgian site: Coolblue BE emits Dutch decimal commas, and the script's `replace('.','').replace(',','.')` turns `39,99` into `3999`. Keep the raw price string and decide by comma-vs-dot before comparing models.
- Believing `?page=N` on a Coolblue BE category that has fewer than a page of products: the parameter is ignored and every "page" returns the same 22 items. Dedupe by product URL and treat a repeated count as the real catalogue size.
- Assuming a category is the market. Coolblue BE's `/nl/radios` holds only 22 radios (Kenwood, Philips, JBL, Denver, Roberts) and stocks no Ruark, Pure, TechniSat, Sangean or Sonoro at all — premium brands sit on bol.com and specialist dealers. Scan bol.com (`/be/nl/s/?searchtext=<model>`) per candidate; web_extract works there, but rapid successive calls return 403, so space them and retry.
- Treating a German test winner as buyable in Belgium. Albrecht, Hama and several TechniSat DigitRadio models win DE/AT tests and are absent from bol.com, Coolblue and Krëfel; check a Belgian listing before ranking, and say plainly when the answer is "import only".
- Padding the list with weak brands to reach the requested count. A market with two credible brands gets a ten-model list from two brands, with the exclusions explained.
- Losing the spec cliff at the cheap end: call out the 50 Hz / 8-bit / direct-lit model hiding behind a familiar badge, and say why it is not the budget pick.
- Restating the spec sheet as a review. "Supports Dolby Vision" is not a finding; "highlights clip in bright HDR scenes, measured ~330 nits SDR" is.
- Applying a headline measurement to a size that does not have that panel. Vendors fit the best panel only to the largest sizes (brighter multi-layer OLED stacks, extra zones) while the review quotes the 77/83-inch numbers — check the claim is made about the size being bought, and say which size it came from.
- Ranking a flagship off a hands-on preview. A launch piece with no lab measurements (no nits, zones, or input lag) is not a review; quote it as "no independent review yet" and rank on what is measured elsewhere.
- Treating same-panel sibling tiers as separate contenders. Vendors sell one panel in two or three trims (design, art frame, one-connect box, tuner); check the vendor's own comparison, then rank the cheaper trim and name the dearer one inline instead of occupying two list slots.
- Comparing review scores across outlets. FWD scores out of 10, FlatpanelsHD as a percentage against a moving maximum, What Hi-Fi in stars — the scales have no common denominator, and ordering or averaging them invents a ranking. Rank on the measured figures (nits per window size, zones, input lag, port bandwidth) and cite each score only as that outlet's own verdict.
- Assuming the review winner is built in the size being bought. Vendors restrict flagships to the large sizes, so a set can top every 2026 list and exist only in 75/85/98 inches. Check the vendor's size list before shortlisting it, and if the size is absent say so in one line — the reader will otherwise wonder why the "best TV of the year" is missing from the table.
- **Treating a hand-over registry as the market.** Once a shortlist lives in a watch file, nothing in the watch discovers new models: it re-prices what it was given. If the recurring job does not call back into this skill's review protocol each run, the ranking silently ages and a better set released two months later is invisible. The tell is `added_week: null` on every model plus a single `recommendation_history` entry.
- **Reading a retailer listing as availability.** Coolblue shows a model in its brand×year listing while every variant is `OutOfStock`; the listing is a catalogue, not stock. Check `availability` per variant before ranking it.

