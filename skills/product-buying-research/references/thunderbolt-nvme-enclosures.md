# Thunderbolt 4 / 5 NVMe enclosures (single-bay) — buying notes

For briefs like "NVMe-SSD-behuizing voor mijn Mac, Thunderbolt 4 of 5, België". Re-verify prices, stock and
review evidence every run; the physics and the checks below are stable.

## Speed reality

- 40 Gb/s (TB4/USB4) enclosures measure 3.0–3.8 GB/s; 80 Gb/s (TB5/USB4 v2) measure 6.0–6.5 GB/s.
- The relevant 80 Gb/s controller, Intel JHL9480, reaches the SSD over PCIe 4.0 x4 → ~8,000 MB/s raw ceiling.
  PCIe 5.0 SSDs add nothing; UGREEN and Wavlink state Gen5 is unsupported or to be avoided.
- 80 Gb/s needs a TB5 host (M4 Pro/Max; M5 Pro has 3× TB5). On a TB4 host an 80G box runs at 40 Gb/s; some
  80G models fall back to USB 10 Gb/s on TB3.
- macOS Finder copies can sit near 3 GB/s even on an 80 Gb/s box (Macworld, macOS 15.6.1). For video-editing
  advice quote the editor's own I/O, not Finder, and re-check the macOS version caveat.
- Large copies hit the SSD, not the box: ~5.5 GB/s until the SLC cache fills, then ~1.4 GB/s (Eclectic Light).
  For 100 GB+ work, name the SSD requirement (2–4 TB TLC, PCIe 4.0, single-sided if the enclosure demands it).
- 4K ProRes 422 HQ 30p is 884 Mb/s ≈ 110 MB/s (Apple ProRes white paper): TB4 is ample for ordinary 4K editing;
  TB5 buys large transfers and 8K/RAW multicam.
- A € 150 budget buys a good 40 Gb/s enclosure; 80 Gb/s starts around € 155. Say that in one line — the
  budget decides the answer.

## Checks before recommending

- Manufacturer "up to" vs measured: OWC Express 1M2 (40G) claims 3,836 MB/s, measured ~3,000; ORICO X50 Pro
  claims 5,800, Notebookcheck measured ~3,000 on an M5 MacBook Pro. Label claim vs measured (SKILL.md).
- The included cable may negotiate 40 Gb/s only (PCWorld saw it on a TerraMaster D1 Pro) — verify in macOS:
  System Settings → General → System Report → Thunderbolt/USB4.
- 80 Gb/s fanless boxes get hot under sustained load: big fins (TerraMaster D1 SSD Pro, OWC 1M2 80G) vs
  micro-fan (Satechi DotDisk, audible) vs fan (UGREEN, Acasis, Wavlink).
- Single-sided vs double-sided M.2 support matters before recommending a 4 TB/8 TB SSD (Satechi DotDisk is
  single-sided only per TechFuelHQ); some 80G boxes drop the USB 3.x fallback.
- Bus-powered: USB4/TB5 enclosures ship without a PSU — confirm it on the listing anyway.
- €/GB/s on the measured read figure is a fair tie-breaker (≈ € 25–42/GB/s in the Dec 2026 market); caption it
  as order-of-magnitude whenever claims and measurements are mixed.
- Prefer the model with an independent measured test over one with a better rating but no test; rank an
  untested model last in its tier and say why ("confidence low").

## Belgian stockists (checked Dec 2026 — re-check)

- Amazon.com.be: widest range (OWC, UGREEN, TerraMaster, Acasis, Wavlink, Satechi, FIDECO, GLOTRENDS, Qwiizlab,
  ORICO). Mostly third-party sellers dispatched by Amazon — record seller and delivery date; read via browser
  (see `belgian-retailers.md`).
- MegaMac.be: OWC (Express 1M2 40G and 80G) and Satechi; Shopify JSON-LD; free shipping from € 199, UK shop with
  an EU warehouse.
- Axitech.be (Mechelen): OWC, small stock, € 6.95 shipping.
- Coolblue.be, Alternate.be: no Thunderbolt enclosures (zero search results — a verified gap, not a failed lookup).
- bol.com: listings exist (Acasis, Wavlink, OWC 4M2) but the site blocks reads; prices cannot be verified.
- Galaxus.be, Cameranu.be: 403 to fetch; a search snippet is not a verified price.
- "Dispatches from Amazon / Sold by X": warranty and returns go through X — say so when the price is from a
  marketplace seller.

## If the ask becomes a weekly (Wednesday) routine

- Build only after the user approves the report format; the watch is **script-only** (`no_agent`), so it
  must stay deterministic. Instance: `watches/nvme-behuizing-tb.json`, `scripts/nvme_behuizing_watch.py`,
  page `/nvme-behuizing-tb/` on the reports site, cron Wednesday 09:30 Europe/Brussels.
- Registry: the 10 SKUs with every BE offer (Amazon ASIN, MegaMac URL, Axitech URL), baseline price, shop,
  threshold (≥ € 5 or ≥ 5 %), `ranking_week`, plus 4 alternates that are priced but not ranked.
- Prices: Amazon via the mobile endpoint with a cookie jar, MegaMac via Shopify JSON-LD, Axitech via its
  price meta (see `belgian-retailers.md`). Per model take the cheapest **in-stock** offer; carry a failed
  read forward so a blocked page never fakes a move.
- A script-only watch cannot re-derive the ranking. Put the ranking week on the page and keep the order
  until a material change: alert when a TB5 model crosses the budget, when the cheapest in-budget pick
  changes, or when an alternates drops under budget — then re-rank by hand (SKILL.md steps 5–7) before
  claiming a new order.
- Price evolution: one record per ISO week in `weeks[]` (same-week re-run updates that record; older weeks
  are never touched), rendered as a week matrix + sparkline per model + a line chart once there are ≥ 2 weeks.
- Alerts: ≥ € 5 / 5 % per model (or a non-best offer), stock flip, budget crossing, candidate to re-rank.
  Unchanged = silent; the page is refreshed every run. Mechanics and pitfalls: `recurring-watch-wiring.md`.
