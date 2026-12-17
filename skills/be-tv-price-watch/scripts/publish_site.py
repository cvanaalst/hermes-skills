#!/usr/bin/env python3
"""Publish the 65" TV price watch on the reports site.

`tv/index.html` is the current week: an 8-week price chart (one line per model),
a card per model with its own sparkline, and week pills linking to the archive.
Archives (`tv/<ISO week>.html`) are plain tables — no chart — and only the last
N weeks are kept.

`assets/history.json` stays the single source of truth for the price series; the
rendered pages are derived and overwritten.

Usage:
    python scripts/publish_site.py [--history assets/history.json]
                                   [--site /opt/data/reports] [--weeks 8]
                                   [--push] [--quiet]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SITE_URL = "https://cvanaalst.github.io/hermes-reports/tv/index.html"
BRIDGE = "http://127.0.0.1:3000/send"
WHATSAPP_TO = os.getenv("WHATSAPP_SELF", "32475250050@s.whatsapp.net")
COLORS = ["#d7321f", "#2563eb", "#067647", "#9333ea", "#b45309",
          "#0891b2", "#be185d", "#4d7c0f", "#57534e"]


def eur(value) -> str:
    if value is None:
        return "–"
    return "€ " + f"{int(round(value)):,}".replace(",", ".")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def weeks_with_data(models: list[dict]) -> list[str]:
    return sorted({w for m in models for w, v in (m.get("history") or {}).items() if v is not None})


# ------------------------------------------------------------------ chart
def sparkline(values, color: str, w: int = 64, h: int = 18) -> str:
    vals = [v for v in values if isinstance(v, (int, float))]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    px = [2 + i * (w - 4) / (len(vals) - 1) for i in range(len(vals))]
    py = [h - 2 - (v - lo) / span * (h - 4) for v in vals]
    d = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(zip(px, py)))
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-hidden="true">'
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round"/>'
        f'<circle cx="{px[-1]:.1f}" cy="{py[-1]:.1f}" r="1.8" fill="{color}"/></svg>'
    )


def chart_svg(models: list[dict], weeks: list[str], current: str) -> tuple[str, str]:
    """Return (svg, legend_html) for the multi-line price chart."""
    series = []
    for m in models:
        hist = m.get("history") or {}
        pts = [(w, hist[w]) for w in weeks if isinstance(hist.get(w), (int, float))]
        if len(pts) >= 2:
            series.append((m.get("name", ""), pts, m.get("status") == "dropped"))
    if not series:
        return "", ""

    all_values = [v for _, pts, _ in series for _, v in pts]
    lo, hi = min(all_values), max(all_values)
    pad = (hi - lo) * 0.08 or 1
    lo -= pad
    hi += pad

    W, H, pl, pr, pt, pb = 360, 250, 46, 10, 12, 26
    xs = {w: pl + i * (W - pl - pr) / max(1, len(weeks) - 1) for i, w in enumerate(weeks)}
    ys = lambda v: pt + (1 - (v - lo) / (hi - lo)) * (H - pt - pb)

    svg = []
    for frac in (0, 0.5, 1):
        val = lo + frac * (hi - lo)
        y = ys(val)
        svg.append(f'<line x1="{pl}" y1="{y:.1f}" x2="{W - pr}" y2="{y:.1f}" stroke="var(--line)" stroke-width="1"/>')
        svg.append(
            f'<text x="{pl - 6}" y="{y + 3.5:.1f}" fill="var(--muted)" font-size="9" '
            f'text-anchor="end">{eur(round(val / 50) * 50)}</text>'
        )
    for w in weeks:
        svg.append(f'<text x="{xs[w]:.1f}" y="{H - 8}" fill="var(--muted)" font-size="9" '
                   f'text-anchor="middle">{w.split("-")[1]}</text>')
    if current in xs:
        svg.append(f'<line x1="{xs[current]:.1f}" y1="{pt}" x2="{xs[current]:.1f}" y2="{H - pb}" '
                   f'stroke="var(--accent)" stroke-width="1" stroke-dasharray="3 3" opacity="0.8"/>')

    legend = []
    for i, (name, pts, dropped) in enumerate(series):
        color = COLORS[i % len(COLORS)]
        d = " ".join(f"{'M' if j == 0 else 'L'}{xs[w]:.1f},{ys(v):.1f}" for j, (w, v) in enumerate(pts))
        dash = ' stroke-dasharray="5 4"' if dropped else ""
        svg.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.8" '
                   f'stroke-linecap="round" opacity="{0.45 if dropped else 0.95}"{dash}/>')
        last_w, last_v = pts[-1]
        svg.append(f'<circle cx="{xs[last_w]:.1f}" cy="{ys(last_v):.1f}" r="2.6" fill="{color}"/>')
        short = name.replace(' 65"', "")
        legend.append(f'<span class="lg"><i style="background:{color}"></i>{html.escape(short)}</span>')
    return "".join(svg), "".join(legend)


# ------------------------------------------------------------------ rows
def model_row(m: dict, week: str, prev: str | None, color: str) -> str:
    hist = m.get("history") or {}
    price = hist.get(week)
    if price is None and prev:
        price = hist.get(prev)
    before = hist.get(prev) if prev else None
    delta = ""
    if isinstance(price, (int, float)) and isinstance(before, (int, float)) and price != before:
        diff = price - before
        cls = "down" if diff < 0 else "up"
        arrow = "▼" if diff < 0 else "▲"
        delta = f'<span class="delta {cls}">{arrow} {eur(abs(diff))}</span>'

    avail = (m.get("availability") or {}).get(week) or (m.get("availability") or {}).get(prev or "", "")
    dropped = m.get("status") == "dropped"
    pill = (f'<span class="pill{" dropped" if dropped else ""}">'
            f'{html.escape(str(avail) if avail else m.get("status", "active"))}</span>')
    reason = m.get("drop_reason") if dropped else m.get("why", "")
    spark = sparkline([hist[w] for w in sorted(hist) if isinstance(hist[w], (int, float))], color)
    return (
        f'<a class="rrow" href="{html.escape(m.get("url", ""))}" rel="noopener">'
        f'<div class="rname"><span class="rank">{m.get("rank") or ""}</span>{html.escape(m.get("name", ""))}</div>'
        f'<div class="rprice">{eur(price)} {delta}</div>'
        f'<div class="rmeta">{html.escape(m.get("panel", ""))} · {html.escape(m.get("shop", ""))} · {pill}'
        f'<span class="rspark">{spark}</span></div>'
        f'<div class="rwhy">{html.escape(reason or "")}</div>'
        f"</a>"
    )


def chips_html(models: list[dict], meta: dict, week: str) -> str:
    recs = meta.get("recommendation") or {}
    by_id = {m.get("id"): m for m in models}
    out = []
    for label, key in (("Best overall", "overall"), ("Best value", "value"), ("Budget", "budget")):
        rec = recs.get(key) or {}
        model = by_id.get(rec.get("model_id"))
        if not model:
            continue
        price = eur((model.get("history") or {}).get(week))
        out.append(f'<div class="chip">{label}<b>{html.escape(model.get("name", ""))} · {price}</b>'
                   f'{html.escape(rec.get("why", ""))}</div>')
    return f'<div class="chips">{"".join(out)}</div>' if out else ""


def rec_status(meta: dict, current: str) -> tuple[str, bool]:
    """(week the ranking was last re-derived, is it this week's).

    A stored recommendation is not a weekly verdict: unless the run re-derived it
    from current evidence, the page must say so instead of implying it holds.
    """
    derived = str(meta.get("recommendation_week") or "")
    # ISO week keys sort lexicographically within a year ("2026-W47" < "2026-W48"),
    # so a ranking derived ahead of the current week is fresh, an older one is stale.
    return derived, bool(derived) and derived >= current


# ------------------------------------------------------------------ pages
def page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="../assets/report.css">
</head><body>
{body}
</body></html>
"""


def render_current(history: dict, week: str, prev: str | None, weeks: list[str], when: datetime) -> str:
    meta = history.get("meta") or {}
    models = history.get("models") or []
    active = sorted([m for m in models if m.get("status") != "dropped"], key=lambda m: m.get("rank") or 99)
    dropped = [m for m in models if m.get("status") == "dropped"]

    prices = [p for m in active for p in [(m.get("history") or {}).get(week)] if isinstance(p, (int, float))]
    span = f"{eur(min(prices))} – {eur(max(prices))}" if prices else "–"
    verified = (meta.get("current_run") or {}).get("verified_utc", "")
    rec_week, rec_fresh = rec_status(meta, week)
    rec_note = (f'ranking re-derived {rec_week}' if rec_fresh else
                f'<span class="stale">ranking NOT re-derived this week (last {rec_week or "never"})</span>')

    svg, legend = chart_svg(active + dropped, weeks, week)
    pills = "".join(
        f'<a class="pill{" cur" if w == week else ""}" href="{w}.html">{w}</a>' for w in weeks
    )
    rows = "".join(model_row(m, week, prev, COLORS[i % len(COLORS)]) for i, m in enumerate(active))
    dropped_rows = "".join(model_row(m, week, prev, "#9ca3af") for m in dropped)

    body = f"""<header>
  <h1>65" TV price watch · {week}</h1>
  <div class="sub">{len(active)} models · {span} · verified {html.escape(verified) or when.strftime('%d %b %Y')} · published {when.strftime('%d %b %H:%M')} UTC</div>
  <div class="sub">{rec_note}</div>
  {chips_html(models, meta, week)}
</header>
{f'''<div class="chart">
<svg viewBox="0 0 360 250" width="100%" role="img" aria-label="Price history, last {len(weeks)} weeks">{svg}</svg>
<div class="lgwrap">{legend}</div>
</div>''' if svg else '<p class="note">The price chart appears once a second week has been collected.</p>'}
<h2 class="band">Weeks on the site <span>{len(weeks)}</span></h2>
<div class="weeks">{pills}</div>
<h2 class="band">Models <span>{len(active)}</span></h2>
<div class="rows">{rows}</div>
{f'<h2 class="band">Dropped <span>{len(dropped)}</span></h2><div class="rows">{dropped_rows}</div>' if dropped else ''}
<footer>{html.escape(meta.get('note', ''))}</footer>"""
    return page(f'65" TV price watch — {week}', body)


def render_archive(history: dict, week: str, weeks: list[str], when: datetime) -> str:
    """Plain table, no chart: one row per model, one column per week."""
    meta = history.get("meta") or {}
    models = sorted(history.get("models") or [],
                    key=lambda m: (m.get("status") == "dropped", m.get("rank") or 99))
    head = "".join(
        f'<th{" class=\"cur\"" if w == week else ""}>{w.split("-")[1]}</th>' for w in weeks
    )
    rows = []
    for m in models:
        hist = m.get("history") or {}
        cells = "".join(
            f'<td{" class=\"cur\"" if w == week else ""}>{eur(hist.get(w)) if hist.get(w) else "·"}</td>'
            for w in weeks
        )
        name = html.escape(m.get("name", ""))
        label = (f'<a href="{html.escape(m.get("url", ""))}" rel="noopener">{name}</a>'
                 if m.get("url") else name)
        out = ' <span class="pill dropped">out</span>' if m.get("status") == "dropped" else ""
        rows.append(f'<tr><td class="nw">{label}{out}</td>{cells}</tr>')

    body = f"""<header>
  <h1>65" TV price watch · {week}</h1>
  <div class="sub">Archive snapshot · {len(models)} models · {len(weeks)} weeks · published {when.strftime('%d %b %Y')}</div>
  {chips_html(models, meta, week)}
</header>
<div class="tablewrap">
<table class="grid-table">
<thead><tr><th>Model</th>{head}</tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</div>
<p class="sub" style="margin-top:14px"><a href="index.html">← current week</a></p>
<footer>{html.escape(meta.get('note', ''))}</footer>"""
    return page(f'65" TV price watch — {week} (archive)', body)


def update_index(site: Path, name: str, href: str, when: datetime) -> None:
    path = site / "index.json"
    entries = json.loads(path.read_text()) if path.exists() else []
    entries = [e for e in entries if e["href"] != href]
    entries.insert(0, {"name": name, "href": href, "when": when.strftime("%d %b %H:%M")})
    path.write_text(json.dumps(entries, indent=1))
    rows = "".join(
        f'<a class="row" href="{e["href"]}"><span class="name">{html.escape(e["name"])}</span>'
        f'<span class="when">{e["when"]}</span></a>'
        for e in entries
    ) or '<p class="empty">No reports yet.</p>'
    (site / "index.html").write_text(
        f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Hermes reports</title>
<link rel="stylesheet" href="assets/report.css">
</head><body>
<header><h1>Hermes reports</h1><div class="sub">Everything I generate, in one place</div></header>
<div class="list">{rows}</div>
<footer>Only the current report of each kind is kept; the TV watch keeps its last 8 weekly snapshots.</footer>
</body></html>
""",
        encoding="utf-8",
    )


def movers(models: list[dict], week: str, prev: str | None, limit: int = 3) -> str:
    """Biggest week-over-week moves, e.g. '▼ LG C6 −€100 · ▲ Samsung +€50'."""
    out = []
    for m in models:
        hist = m.get("history") or {}
        now, before = hist.get(week), hist.get(prev) if prev else None
        if not isinstance(now, (int, float)) or not isinstance(before, (int, float)) or now == before:
            continue
        diff = now - before
        arrow = "▼" if diff < 0 else "▲"
        out.append((abs(diff), f"{arrow} {m.get('name', '').replace(chr(32) + '65' + chr(34), '')} "
                               f"{'+' if diff > 0 else '−'}{eur(abs(diff)).replace('€ ', '€')}"))
    out.sort(reverse=True)
    return " · ".join(text for _, text in out[:limit])


def notify(text: str) -> bool:
    """Send the short WhatsApp line through the local bridge."""
    payload = json.dumps({"chatId": WHATSAPP_TO, "message": text}).encode()
    req = urllib.request.Request(BRIDGE, data=payload,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read() or b"{}").get("success", False)
    except Exception as exc:  # noqa: BLE001
        print(f"whatsapp notify failed: {exc}", file=sys.stderr)
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", default="assets/history.json")
    ap.add_argument("--site", default="/opt/data/reports")
    ap.add_argument("--weeks", type=int, default=8, help="weeks kept in the chart and the trail")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--notify", action="store_true", help="send the short WhatsApp message via the bridge")
    args = ap.parse_args()

    history = load(Path(args.history))
    models = history.get("models") or []
    when = datetime.now(timezone.utc)

    all_weeks = weeks_with_data(models)
    weeks = all_weeks[-args.weeks:]
    current = (history.get("meta") or {}).get("current_run", {}).get("week") or (weeks[-1] if weeks else "")
    prev = weeks[-2] if len(weeks) > 1 else None

    site = Path(args.site)
    tv = site / "tv"
    tv.mkdir(parents=True, exist_ok=True)

    (tv / "index.html").write_text(render_current(history, current, prev, weeks, when), encoding="utf-8")
    for w in weeks:
        (tv / f"{w}.html").write_text(render_archive(history, w, weeks, when), encoding="utf-8")

    keep = {f"{w}.html" for w in weeks} | {"index.html"}
    for stale in tv.glob("*.html"):
        if stale.name not in keep:
            stale.unlink(missing_ok=True)

    update_index(site, f"TV price watch ({current})", "tv/index.html", when)

    if args.push:
        env = dict(os.environ, GIT_SSH_COMMAND="ssh -F /opt/data/.ssh/config -o IdentitiesOnly=yes")
        subprocess.run(["git", "-C", str(site), "add", "-A"], check=False, env=env)
        subprocess.run(["git", "-C", str(site), "commit", "-q", "-m", f"tv: {current} {when:%Y-%m-%d %H:%M}"],
                       check=False, env=env)
        r = subprocess.run(["git", "-C", str(site), "push", "-q", "origin", "main"], env=env)
        print(f"pushed: tv {current}" + ("" if r.returncode == 0 else " (FAILED)"), file=sys.stderr)

    active_models = [m for m in models if m.get("status") != "dropped"]
    active = len(active_models)
    prices = [p for m in active_models for p in [(m.get("history") or {}).get(current)] if isinstance(p, (int, float))]
    span = f"{eur(min(prices))}–{eur(max(prices)).replace('€ ', '€')}" if prices else "–"
    move = movers(active_models, current, prev)
    message = f"📺 TV price watch {current} — {active} models · {span}"
    if move:
        message += f"\n{move}"
    message += f"\n{SITE_URL}"

    if args.notify:
        ok = notify(message)
        print(f"whatsapp: {'sent' if ok else 'FAILED'}", file=sys.stderr)

    print(f"TV price watch {current}: {active} models, {len(weeks)} weeks kept, chart + {len(weeks)} archive pages")
    rec_week, rec_fresh = rec_status(history.get("meta") or {}, current)
    if not rec_fresh:
        print(f"WARNING: ranking not re-derived for {current} (last derived {rec_week or 'never'}) "
              f"- re-derive it per SKILL.md weekly workflow step 2 before the report claims it holds",
              file=sys.stderr)
    if not args.quiet:
        print(SITE_URL)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
