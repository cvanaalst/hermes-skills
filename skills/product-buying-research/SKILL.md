---
name: product-buying-research
description: "Shortlist best products in a market: prices, stock, links."
version: 0.4.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Shopping, Prices, Availability, Reviews, Belgium]
    related_skills: [product-price-monitor, grounded-citations]
---

# Product Buying Research

Produce a defensible purchase shortlist for one product category in one market: "top 10 X for me, with pros/cons, price, links, and a recommendation." This is a one-off research deliverable, not a watch — for recurring price alerts use `product-price-monitor`.

## When to Use

- "What's the best 65-inch TV / washing machine / laptop I can buy in <country>?"
- "Top 10 models, pros & cons, price, quality, links including shipping."
- "I want brand X running OS Y, available online or in store here."

## Procedure

### 1. Pin the constraints in one line, then start

Size/spec, required platform or ecosystem, market, budget band, channel (online and/or physical store), and any non-negotiables (HDMI count, mounting, warranty). Do not ask for clarification when the request already implies the default reading — research the default and flag the assumption in the answer.

If an earlier brief from the same user carried a hard requirement (an OS, a brand, a budget) and this brief does not mention it, research the brief as written but say in one line what that requirement would have bought and offer the constrained shortlist as a re-rank. Do not silently enforce the old constraint, and do not silently drop it: the user usually forgot they stated it, and the answer changes which models are eligible.

### 2. Establish platform reality before shortlisting

A brand is not a platform. Verify the OS on the manufacturer's own product page for the current model year, because vendors migrate platforms wholesale and the migration is invisible in listicles. If the requirement is "runs Android/Google TV", first enumerate which brands still ship it in that market, then say in one line why the obvious brands are excluded. Getting this wrong invalidates the whole list; it is cheap to check and expensive to miss.

### 3. Enumerate the market from a retailer category filter, not from search results

A large retailer's filtered category page (by size + platform + price) is a complete census of *that retailer's* range, and on JS storefronts it usually carries machine-readable prices — but it is not the market. In shallow categories (radios, small appliances, accessories) the big-box catalogue can hold ~20 SKUs and stock none of the premium brands at all. Use the category as the spine, run the brand and review-winner list through bol.com's search page per candidate, and add one specialist dealer before concluding a model is unavailable here. Prefer 3–5 retailers total; more adds noise, not coverage. If a category URL parses to zero products its grid is client-rendered — switch to the brand × model-year variant of the same catalogue (`/televisions/<brand>/<year>?page=N`), which is server-rendered and paginates ~22 products a page. Dedupe by product URL before ranking.

### 4. Pull price and stock per candidate from the product page

Read the embedded structured data (`application/ld+json` → `Product.offers.price` / `availability`) rather than the rendered price text: markdown extraction of JS storefronts frequently returns the page with the price missing. See `references/belgian-retailers.md` for which fetch method works per Belgian retailer, and `scripts/coolblue_scan.py` for a ready-made category scraper.

### 5. Verify availability separately from price

A price on the page is not stock. Check the stock/lead-time string for every model you intend to recommend, and check a second retailer before believing an outlier. A flagship can be listed at the same price by four shops and be unobtainable at all four — if so, say it plainly and do not build the recommendation on it. In a sale week (Black Friday through Cyber Monday) re-read `availability` on the day you write: stock flags move within 48 hours, and several tracked models flipping to `OutOfStock` between two reads is normal churn, not a sign that the model is leaving the market.

### 6. Source the review quality, not just the spec sheet

Prefer outlets that publish measurements (dimming-zone counts, nits on 10%/full-field windows, contrast, input lag, HDMI bandwidth class) over verdict-only reviews. Verdicts are fine for pros/cons; numbers are what justify ranking one model above another. Watch for review text describing *last year's* model under a similar name.

Some categories have a measurement bench and some do not: TVs and monitors do; radios, speakers and small appliances do not, and no outlet publishes sensitivity, distortion or frequency response for them. There, rank on published scoring tables and on agreement between independent verdicts, say in one line that the ranking is verdict-weighted, and leave any model with zero independent tests unranked with the reason. `references/review-sources.md` maps both cases.

### 7. Reconcile model references across retailers and markets

One TV often sells as three codes (e.g. C8L / C89L / QM8L). Confirm equivalence via the manufacturer's local site and a review that names both codes, then present one line per product with both references — never as two separate candidates, and never as two price points in a table that claims to compare models. When a measurement bench tests two codes as one unit but the storefront sells them at different prices, keep one row per SKU, say in the entry that the bench covers the pair, and do not average or merge the two prices — the delta is probably a bundled accessory, and inventing one price for two SKUs is the error worth avoiding.

### 8. Normalise the money before comparing

Include VAT, delivery cost, installation fee, and the timing of any cashback (a post-purchase claim is not a discount — quote both the price paid and the net after cashback). During sale periods, label prices as promotional with the check date and the date the promotion ends.

### 9. Re-running when the user relaxes a constraint

Dropping a requirement (an OS, a brand, a budget ceiling) is not a filter to loosen over the old list — it changes which brands are even eligible at the top, so re-enumerate the market and re-rank from scratch. Reuse the previous answer only for what survives: cross-market aliases, cashback mechanics, retailer logistics, and whichever model is still the best value pick. Say in one line what the relaxed constraint actually buys them, because that is the question behind the rerun.

### 10. If the ask becomes a recurring watch

A shortlist that the user wants re-run on a schedule is a different deliverable: same registry, growing history.
Hand the shortlist over as a machine-readable registry (id, name, panel, shop URL, one-line `why`, rank) rather than
re-researching each run, then:

If `watches/` is missing when a scheduled sweep runs, do not return a no-op: transcribe the open
decisions from the vault `memory/research/` notes into `watches/<slug>.json` (baseline price, date,
source URL, 10% threshold, `status: open`), flag that the file was created from the note, then sweep.
- one ISO-week key per run, appended — never rewrite earlier weeks;
- dropped models stay in the file with `dropped_week` + `drop_reason` and render greyed out, so the report shows what
  left the market and when;
- keep the recommendation as `{model_id, why}` so the renderer resolves the price live;
- show the user a **dummy table built from invented weeks** (cut, entrant, two drop-outs) before scheduling anything.

Belgian-TV instance with working scraper, renderer and cron wiring: `be-tv-price-watch`. Threshold alerts on a single
item are `product-price-monitor`, not this skill.

Mechanics of a shortlist-to-watch build — registry JSON, the no_agent script, the reports-site page with
price evolution, cron creation and the verification pitfalls: `references/recurring-watch-wiring.md`.
Non-TV instance: the Thunderbolt NVMe enclosure watch (`watches/nvme-behuizing-tb.json`, `scripts/nvme_behuizing_watch.py`, page `/nvme-behuizing-tb/`).

#### The ranking is a one-off job — the recurring run must re-derive it

A registry handed over once freezes the answer: the watch then re-prices ten models forever and calls the cheapest
ranking "the best TV". So the recurring skill calls **back into this one every run**, not just at hand-over. The
contract, both directions:

- The watch enumerates the market (`scan_market.py` in `be-tv-price-watch`) and passes the diff —
  `new_since_last_scan`, `pending_untracked`, `disappeared_since_last_scan`.
- This skill's steps 5–7 (stock, measured review, alias reconciliation) are applied to those candidates **and** to the
  models the current recommendation rests on. Re-checking a tracked model's evidence is part of the weekly job, not a
  new research project: a review that landed, or a measured figure that turns out to be from the 77-inch panel, can
  change the ranking with no price move at all.
- Only a candidate with **both** an independent measured review and a verified buyable price enters. Anything else is
  named in the report as unranked, with the reason.
- The re-derived ranking is written to the watch's `meta.recommendation` **and**
  `meta.recommendation_history[<week>]`, with `meta.recommendation_week` set. "Unchanged, re-checked" is a valid and
  desirable outcome; silence is not.
- Budget the run accordingly: enumerating is seconds, review verification is minutes. Limit review work to the
  contenders that could plausibly win a tier — not all 20 candidates.
- A deterministic (`no_agent`) watch cannot do this re-derivation. Then the page must carry the ranking
  week (`rang 2026-W52`) and say the order stands until a material change; the script only flags (candidate
  under budget, new cheapest, ≥ € 5 / 5 % move) so the next research pass re-ranks. Never let a
  script-only page imply the ranking was re-derived that week.

### 11. Diagnosing a watch that skipped the research step

A watch running for weeks with `added_week: null` on every model and a single `recommendation_history` entry is a
frozen registry, not a market report. Say so plainly when asked, then re-run steps 1–8 from scratch before trusting
the series: the prices are real, the shortlist is not. Fix the order of the recurring job (scan → re-derive → collect)
before the next run, not after it.

## Output Shape

1. **Bottom line first**, two sentences: the model to buy and its price, plus the step-up alternative. The reader must be able to stop there.
2. **The platform/market caveat** in a short block — which brands still meet the stated requirement, and what was therefore excluded.
3. **Comparison table**: `# | model | panel/type | price | shop link — shipping`. One link per model, at the retailer whose price you verified; add the second retailer inline only when it differs.
4. **Ranked entries**, each with 2–3 pros, 2–3 cons drawn from reviews with the outlet named, and one line on who it suits. Include a concrete number where one exists (zones, nits, HDMI 2.1 port count).
5. **Recommendation by scenario** (best value / best under a budget / dark-room or specialist use), 3 bullets maximum.
6. **Practical market notes**: VAT, delivery and installation costs, cashback mechanics, vouchers, sale end date.
7. **One honest sentence on what the requirement costs them** (e.g. the strong OLEDs at the same money run a different OS).
8. **The vault note is the delivery, not an optional extra** (user-decided 2026-11-28). The report lands as a note in `inbox/hermes/` — frontmatter, the verdict as a callout, the table, the numbered findings, the explicit gaps section, and the paths/citations. Obsidian is where the user reads and searches; a markdown file on disk that you merely mention is not delivery. Write it in the same turn you deliver, not when asked.
9. **Budget tiering, claim vs measured, € per GB/s.** When the user has stated a hard budget ceiling, rank the models that fit first (1…n) and the above-budget step-ups as a separate block with its own numbering, saying so in one line above the table: an over-budget faster model never outranks an in-budget pick in the numbered ranking. Mark every performance figure as `measured` (tester + host + SSD named) or `claim` (manufacturer), never a blend. When only one class has tests, a `€/GB/s` column computed from the best available read figure is an order-of-magnitude aid only, captioned as such; when no test exists on the user's machine, say so in the gaps section.
10. **If the brief asks for "a Hermes report" (a file), write it too.** Full report to the profile's `reports/<slug>-YYYY-MM-DD.md` with the PDF rendered beside it (`scripts/md_to_pdf_report.py`, or the `pdf` skill when it is richer), put the path in chat with a 3-line answer, and still write the vault note in the same turn (`vault_note.py`). A file in `reports/` never replaces the vault note.

Cite the specific claim with the specific link; no link pile at the bottom. State the date prices were checked.

## Delivery routing: vault for the report, reports site for an approved watch

Channel assignment is fixed and is not a per-task choice:

| Deliverable | Goes to | Never |
|---|---|---|
| `product-buying-research` (this skill) | Obsidian vault, `<vault>/inbox/hermes/`; and, once the shortlist is approved as a recurring watch (or the user says "op Hermes reports"), a watch page on the reports site `<slug>/index.html` | the reports site *instead of* the vault note; a local file that is merely named in chat |
| `be-tv-price-watch` | reports site (`/opt/data/reports`) | the vault |

- Deliver with `python scripts/vault_note.py --source <report.md> --project <slug> --title "<H1>"`.
  It rebases the shared vault, writes `inbox/hermes/<UTC>-<slug>.md` with the required frontmatter
  (`agent: hermes`, `date`, `folder: reports`, `project`, `type: finding`), stages **that path only**,
  commits `chore(hermes): add inbox note`, pushes, and prints `on origin/main: YES/NO`. Quote that
  line; a failed push is reported, never retried blindly.
- The project slug carries the topic **and** the ISO week (`product-buying-research-tv-2026-W48`) so
  daily consolidation gives each run its own memory file instead of overwriting last week's.
- Never write outside `inbox/hermes/`, never touch `memory/` outside consolidation, never
  `git add -A` in the vault — another agent's half-finished work would ride along in this commit.
- One artifact per channel: the vault carries the research report; the reports site carries the live watch
  page. Once the user approves the shortlist as a weekly routine the watch page repeats the verdict,
  pros/cons and price evolution (that is what the user asked for), while the vault note is still written
  from the same markdown source on the day of the research.
- When the brief says "Hermes report" or otherwise asks for a file: write the full report to
  `reports/<slug>-YYYY-MM-DD.md` with the PDF rendered beside it (`scripts/md_to_pdf_report.py`), hand the
  path over in chat (PDF as `MEDIA:<abs path>`) and still write the vault note from the same markdown
  source. "Hermes report" in a brief is that file, not the reports site. "Zet het op Hermes reports" /
  "op de reports site" means publishing the watch page (`<slug>/index.html`) and the hub entry instead —
  see `references/recurring-watch-wiring.md`.

## Pitfalls (always on)

- **Brand is not a platform.** Check the OS on the manufacturer's model page for that model year.
- **Never rank a model no retailer can ship.** Stock is checked separately from price, per model. `BackOrder` is not stock: LG.com/BE's schema.org offers use `BackOrder` for a TV that cannot be bought yet — treat it as out of stock and never let it win a best-deal total.
- **One product, one line.** Cross-market aliases (C8L / C89L / QM8L) are the same SKU and are never separate candidates. Retailer-specific sibling codes (e.g. LG `OLED65G67LW` vs `OLED65G68LW`) are separate SKUs: keep one row per code, and track both only when the user explicitly names or accepts both.
- **A spec sheet is not a review.** Rank on measured figures (nits at the size being bought, zones,
  input lag, HDMI bandwidth); a hands-on preview with no measurements is not evidence.
- **"Up to" is a claim until someone measured it.** Put `claim` next to a manufacturer's figure and
  `measured` (tester + host + SSD) next to a test result; never blend the two into one number, and never
  let a claim win a ranking against a comparable measured figure.
- **The tested SKU is usually not the SKU on the shelf.** When the retailer lists a sibling revision,
  rank the sibling but attribute the grade to the model that earned it in the same sentence; a lab score
  never travels to a different code unlabelled.
- **Comparators are keyed by EAN, not by the marketing name.** A comparator page for "LG G6 65 inch"
  can be the G67LW or G69LS while the brief names the G68LW: match the EAN/model code before quoting any
  price, and never aggregate a sibling's cheaper price into the requested code's total. Sibling codes
  are a footnote or a named alternative, not the answer.
- **Accessories-only search results are an availability answer.** A retailer search for `<brand> <model>`
  that returns filters, mats or cleaning fluid means the unit is not listed — record it as a verified gap,
  not a failed lookup, and never fill the slot with a lookalike.
- **Deliver the report to the vault** (plus the `reports/` file when the brief asks for one); a watch page goes
  on the reports site only once the shortlist is approved as a recurring routine — see "Delivery routing".

Everything else — decimal-comma parsing, `?page=N`, category-vs-market, cashback vs shelf price,
outlet score incomparability, size-mismatched measurements, frozen registries — is in
`references/pitfalls.md`.

## Verification

- [ ] If this answer becomes a watch: either the run re-derives the ranking (agent run, steps 5–7), or the page
      carries the ranking week and flags candidates for the next research pass (script-only watch).
- [ ] A stored ranking older than the current week is labelled stale, not presented as current.
- [ ] Every recommended model is confirmed available (stock or dated lead time) at a named Belgian retailer.
- [ ] Every price carries currency, VAT basis, delivery cost, and the date checked.
- [ ] No model appears twice under two references.
- [ ] Each pro/con traces to a named review or a measured figure, not to the manufacturer's copy.
- [ ] Each measurement is tied to the size that will actually be bought, not to the larger unit the reviewer had.
- [ ] Where the category has no lab measurements, the report says so in one line and every ranked model has at least one independent test (no test = listed unranked).
- [ ] Out-of-stock or software-buggy models are flagged rather than quietly ranked high.
- [ ] The final answer opens with a buyable recommendation and a price.
- [ ] The report was delivered with `vault_note.py` and printed `on origin/main: YES` — not pasted into the reports site, not left as a local file only.
- [ ] The project slug carries the ISO week, so this run's note cannot overwrite an earlier week's.
- [ ] A watch page published on the reports site: `HEAD == origin/main` and the public URL served this
      run's unique build marker (retry ~2 min for Pages lag; a repeated date string proves nothing).

## Support Files

- `references/belgian-retailers.md` — fetch method, delivery cost and gotchas per Belgian retailer; where the price hides.
- `references/review-sources.md` — which outlets return measured reviews (TVs) and which publish scored tables where no measurement bench exists (radios, audio, small appliances).
- `scripts/coolblue_scan.py` — scan any Coolblue category/filter URL into a sortable price+stock listing.
- `scripts/vault_note.py` — deliver a finished report into `<vault>/inbox/hermes/` with frontmatter, single-path commit, push and `origin/main` verification (see "Delivery routing").
- `references/thunderbolt-nvme-enclosures.md` — Thunderbolt 4/5 NVMe enclosure domain notes: controller ceilings, measured-vs-claimed speeds, checks before buying, which Belgian shops carry them, and the weekly-run checklist.
- `references/recurring-watch-wiring.md` — approved shortlist → weekly watch on the Hermes reports site: registry, no_agent script, page with price evolution, cron, verification pitfalls.
- `scripts/md_to_pdf_report.py` — render a finished markdown report to an A4 PDF (headings, bullets, tables) beside the `.md`.
