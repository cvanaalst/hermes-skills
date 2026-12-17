# Review sources that publish measurements

Ranking a shortlist needs numbers. These outlets publish the figures that justify one model above another, and most of them survive a plain fetch. Prefer two independent measurement sources per recommended model; use verdict-only outlets only for pros/cons colour.

## Tier 1 — measurements, full text retrievable

| Outlet | What it gives | Notes |
|---|---|---|
| fwd.nl (Eric Beeckmans) | zones, nits on 2/5/10/100% windows, native ANSI contrast and with local dimming, P3/Rec.2020 coverage, input lag at 4K60 and 2K120, HDMI port bandwidth class, scores out of 10 with plus/minus lists | The single richest source for TVs sold in the Benelux; Dutch. Reviews flow through `web_extract` in full. |
| techfi.nl | same test bench and author as fwd.nl, same measurement set | Use when fwd.nl has not covered the model; useful for the LG/Sony flagship comparisons. |
| hifi.nl | zones, nits, contrast, 144/288 Hz modes, plus/minus | Same author again; occasional age-gate interstitial, body text still extractable. |
| flatpanelshd.com | panel generation (e.g. which sizes get the multi-layer stack), peak and full-field nits, power draw, HDMI feature set | Best source for "is this the same panel as the bigger size?" questions. Publishes a percentage scale (total / picture quality / features / user experience) against a moving maximum — quote it as a percentage, never beside a /10 score. |
| choose.tv | scored subsections (contrast, HDR, calibration, motion, gaming, sound), often translated from Polish tests | Good for everyday-use complaints (software stability, USB playback) that lab tests miss. |
| imtest / hifitest / lesnumeriques / CHIP | lab figures and ranked test winners | lesnumeriques body copy is partly gated; the pros list and verdict usually leak into search snippets. |

## Tier 2 — verdict boxes only

What Hi-Fi, TechRadar, Tom's Guide, Wired, Expert Reviews, The Verge, Trusted Reviews, AVForums. A fetch typically returns the verdict, the reasons-to-buy/avoid bullets, and the price paragraph — enough for a pro/con line, not for a ranking on its own. Use them for the sentence a buyer recognises, not for the number.

## Tier 3 — blocked or headline-only

RTINGS returns little more than the title through a plain fetch; treat its scores as corroboration found via search snippets, never as a citation you claim to have read. Aggregators (beslist, vergelijk, Pricewatch, geizhals) are for checking that a price is not a one-shop outlier.

## Fetching notes

- Text-extracting raw HTML: strip `<style>` as well as `<script>`. fwd.nl, hifi.nl and techfi.nl inline large CSS blocks, so a tag-strip that only removes scripts returns kilobytes of rule text that reads like a broken page. `web_extract` already handles this; hand-rolled `urllib` parsing must remove both.
- If an outlet returns the same short preview whatever `char_limit` you pass, that is a preview gate, not truncation. Take the verdict plus reasons-to-buy/avoid block and stop — refetching with a bigger budget will not reveal the measurements.
- fwd.nl sometimes answers `web_extract` with a bot interstitial ("Please wait while your request is being verified…") instead of the article, while the same URL fetched minutes later returns fine. Retry once; if it repeats, open the URL in the browser tool and read `document.body.innerText` — the measurements are plain body text ("Op het 10%-venster meten we 3975 nits", "51×30 zones (1530)") and the score plus the plus/minus block sit at the end of the page.
- One fetch per outlet per model. A failed refetch costs more than the figure it might have contained; if Tier 1 is gated, drop to the Tier 2 verdict and say the ranking rests on a verdict.

## Categories with no measurement bench (radios, speakers, small appliances)

Large parts of the consumer market are never lab-tested. For radios, Bluetooth speakers and small kitchen appliances there is no equivalent of fwd.nl and nobody publishes sensitivity (dBµV), THD or frequency response. Do not manufacture a Tier 1 for them and do not silently rank on marketing copy: drop to the outlets that publish a **scored ranking table**, and say in the report that the ranking is verdict-weighted.

| Outlet | What it gives | Notes |
|---|---|---|
| Stiftung Warentest (test.de) | German school notes (1,0–5,5) from a lab test of a small panel of models, with per-criterion sub-grades (air humidification, handling, germ load, environmental impact) and annual running costs | The one genuine lab bench for small appliances sold in the Benelux. The ranking table is behind the paywall but the **press release** (`/presse/pressemitteilungen/...`) states the count tested, which models got which grade, and the headline weaknesses — enough to rank and to quote one measured finding. Cite the test issue (e.g. "test 10/2025") and never the article's update date. |
| computerbild.de/bestenlisten | numbered ranking with German school notes (1,1 "sehr gut" … 2,6), 3 pros + 3 cons per model, test date | The full table survives `web_extract`. Best single source for a mid-market ranking across many models at once. |
| netzwelt.de/vergleich | comparison table: score per model, per-model sound description ("etwas quäkig", "hohl", "dumpf"), mono/stereo, display size, presets, power source, test-time price | Excellent for "which of these €100 boxes is least bad"; the sound phrasing is specific enough to quote. |
| hifi.de | numeric test seal (e.g. 9.1/10), pros/cons, source list, plus a *bestenliste* page naming its three picks | Body text fetches in full; good for use-case complaints (mains-only, no stereo, app quality). |
| What Hi-Fi, Trusted Reviews | 5-star subscores (sound / features / build) or verdict + pros/cons; no figures | Enough for a pro/con line and a "best overall" badge, not for ranking two close models. |

Rules for this case:

- One clause in the report stating the ranking is verdict-weighted, and what that costs the reader. That sentence is the honesty the missing numbers would have bought.
- Weight by *agreement between independent outlets*, not by the size of a single score. Two outlets calling a model "hollow" beats one 9.1/10.
- A model with no independent test at all is **not ranked** — list it under "unranked, no review found" with its specs, so the reader knows it exists and why it is absent from the table.
- Test winners are national. German/Austrian winners (Albrecht, Hama, some TechniSat models) frequently have no Benelux distribution; check a local listing before ranking, and say "import only" when that is the answer.
- Review dates matter more here than for TVs: a model can sit in a 2026 round-up on a 2023 test. Quote the test date, not the page's update date.
- **A lab test settles the technology, not only the model.** When one measured comparison shows a whole construction type failing (all ultrasonic nebulisers blowing tank germs into the room; every evaporator clean), lead the report with that division and let it drive the ranking — it is stronger, more durable evidence than any single model's grade, and it survives the tested SKU being unsold here.
- **The tested SKU is usually not the SKU on the shelf.** A lab tests one revision; the retailer lists a sibling (tested LW25 vs sold LW45, tested HU4816 vs sold HU4813, tested PH04 vs sold PH2). Never let the tested score travel to the sibling unlabelled: rank the sibling, attribute the grade to the model that earned it in the same sentence, and mark the confidence as low for the sibling itself. Where the tested model is not sold in the market at all, say that in one line under gaps — it is often the real reason the shortlist looks weaker than the reviews suggest.

## How to use the split

1. Search the model name plus `review` and read the snippets first — they often reveal whether a measurement outlet covered it before you spend a fetch.
2. Pull the Tier 1 review for numbers, then one Tier 2 review for the human verdict.
3. If only Tier 2 exists, say so and demote the model rather than ranking it on marketing copy.
4. Cross-check the tested size against the size being recommended; the measurement belongs to the size the reviewer had.
