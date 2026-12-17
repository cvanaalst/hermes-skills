#!/usr/bin/env python3
"""Render the weekly 65" TV price report: terminal table + HTML with charts.

Usage:
    python scripts/render.py --history assets/history.json \
        --out /opt/data/profiles/research/reports/tv-price-watch/report-2026-W47.html \
        [--weeks 6] [--week 2026-W47]

The terminal table shows the last N weeks; the HTML keeps the full history.
One new week-column is appended automatically by whoever updates history.json.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

SPARK = "▁▂▃▄▅▆▇█"
CUR_MARK = "◀"


def eur(value):
    if value is None:
        return "–"
    return "€ " + f"{int(round(value)):,}".replace(",", ".")


def spark(values):
    values = [v for v in values if v is not None]
    if not values:
        return ""
    lo, hi = min(values), max(values)
    if hi == lo:
        return SPARK[3] * len(values)
    out = []
    for v in values:
        idx = round((v - lo) / (hi - lo) * (len(SPARK) - 1))
        out.append(SPARK[idx])
    return "".join(out)


def pad(text, width, align="left"):
    text = str(text)
    # visual width: east-asian wide chars count 2 (box drawing counts 1)
    w = sum(2 if ord(c) > 0x2E80 and not (0x2500 <= ord(c) <= 0x257F) else 1 for c in text)
    if w > width:
        while w > width - 1:
            text = text[:-1]
            w = sum(2 if ord(c) > 0x2E80 and not (0x2500 <= ord(c) <= 0x257F) else 1 for c in text)
        text += "…"
        w += 1
    fill = " " * max(0, width - w)
    return fill + text if align == "right" else text + fill


def week_label(iso_week, current):
    num = iso_week.split("-")[1].lstrip("W").lstrip("0") or "0"
    return f"W{num}" + (CUR_MARK if iso_week == current else "")


def rec_line(data, key, current):
    """Resolve meta.recommendation[key] to 'Name — € price (why)' with a live price."""
    rec = data.get("meta", {}).get("recommendation", {}).get(key)
    if not rec:
        return ""
    if isinstance(rec, str):
        return rec
    model = next((m for m in data["models"] if m["id"] == rec.get("model_id")), None)
    if not model:
        return rec.get("why", "")
    price = model["history"].get(current)
    tail = f" ({rec['why']})" if rec.get("why") else ""
    return f"{model['name']} — {eur(price)}{tail}"


def status_of(model, week, prev_week, price):
    if model.get("status") == "dropped":
        return "OUT"
    if model.get("status") == "new" and model.get("added_week") in (week,):
        return "NEW"
    if price is None or prev_week is None:
        return "●"
    prev = model["history"].get(prev_week)
    if prev is None:
        return "●"
    if price - prev <= -50:
        return "▼"
    if price - prev >= 50:
        return "▲"
    return "●"


def terminal_report(data, weeks, current, prev_week, n_weeks):
    show = weeks[-n_weeks:]
    models = sorted(data["models"], key=lambda m: (m.get("status") == "dropped", m.get("rank", 99)))

    cols = [("#", 3), ("Model", 26), ("Panel", 13)] + [(week_label(w, current), 8) for w in show]
    cols += [("Δ 1wk", 9), ("Trend", 9), ("Status", 6)]

    top = "┌" + "┬".join("─" * (w + 2) for _, w in cols) + "┐"
    head = "│" + "│".join(" " + pad(h, w, "right" if h.startswith("W") or h.startswith("Δ") else "left") + " " for h, w in cols) + "│"
    rule = "├" + "┼".join("─" * (w + 2) for _, w in cols) + "┤"
    bot = "└" + "┴".join("─" * (w + 2) for _, w in cols) + "┘"

    display_rank = {m["id"]: i + 1 for i, m in enumerate(models) if m.get("status") != "dropped"}

    lines = [top, head, rule]
    for m in models:
        hist = m["history"]
        price = hist.get(current)
        prev = hist.get(prev_week) if prev_week else None
        delta = "–" if price is None or prev is None else (
            "▼ " + str(abs(int(price - prev))) if price - prev <= -50
            else "▲ " + str(int(price - prev)) if price - prev >= 50
            else "—")
        series = [hist[w] for w in weeks if w in hist][-8:]
        row = [
            str(display_rank.get(m["id"], "–")),
            m["name"],
            m.get("panel", ""),
        ] + [eur(hist.get(w)) for w in show] + [delta, spark(series), status_of(m, current, prev_week, price)]
        cells = []
        for (h, w), val in zip(cols, row):
            align = "right" if (h.startswith("W") or h.startswith("Δ")) else "left"
            cells.append(" " + pad(val, w, align) + " ")
        lines.append("│" + "│".join(cells) + "│")
    lines.append(bot)
    lines.append("◀ current week  ·  ● no move  ·  ▼/▲ move ≥ € 50  ·  OUT left the list (kept for history)")

    dropped = [m for m in models if m.get("status") == "dropped"]
    if dropped:
        lines.append("")
        lines.append("OUT of the list:")
        for m in dropped:
            last_wk = max((w for w in m["history"] if m["history"][w] is not None), default=None)
            lines.append(
                f"  ✕ {m['name']} — last seen {m.get('dropped_week', '?')} at "
                f"{eur(m['history'].get(last_wk)) if last_wk else 'n/a'} · {m.get('drop_reason', 'dropped')}"
            )

    moves = []
    for m in data["models"]:
        if m.get("status") == "dropped" or current not in m["history"] or not prev_week:
            continue
        p0, p1 = m["history"].get(prev_week), m["history"].get(current)
        if p0 and p1 and abs(p1 - p0) >= 50:
            moves.append((abs(p1 - p0), m["name"], p1 - p0))
    if moves:
        lines.append("")
        lines.append("Moves this week (≥ € 50):")
        for _, name, d in sorted(moves, reverse=True)[:5]:
            lines.append(f"  {'▼' if d < 0 else '▲'} {name}: {eur(abs(d))}")

    prices = [m["history"][current] for m in data["models"]
              if m.get("status") != "dropped" and current in m["history"]]
    if prices:
        lo, hi = min(prices), max(prices)
        lines.append("")
        lines.append("Price ladder (current week):")
        for m in sorted(data["models"], key=lambda m: m["history"].get(current) or 0):
            p = m["history"].get(current)
            if not p or m.get("status") == "dropped":
                continue
            bar = "█" * max(1, round((p - lo) / (hi - lo) * 34)) if hi > lo else "█" * 17
            lines.append(f"  {pad(m['name'], 26)} {pad(eur(p), 8, 'right')} {bar}")

    rec = data.get("meta", {}).get("recommendation", {})
    if rec:
        lines.append("")
        derived = str(data.get("meta", {}).get("recommendation_week") or "")
        if derived < current:
            lines.append(f"Recommendation (WARNING: not re-derived for {current}; "
                         f"last derived {derived or 'never'}):")
        else:
            lines.append(f"Recommendation (re-derived {derived}):")
        for key, label in (("overall", "Best overall"), ("value", "Best value"), ("budget", "Budget")):
            line = rec_line(data, key, current)
            if line:
                lines.append(f"  {pad(label, 13)} {line}")
    return "\n".join(lines)


COLORS = ["#7dd3fc", "#f0abfc", "#fca5a5", "#fcd34d", "#86efac", "#a5b4fc", "#fdba74", "#5eead4", "#f9a8d4", "#c4b5fd"]


def html_report(data, weeks, current, prev_week, out_path):
    models = sorted(data["models"], key=lambda m: (m.get("status") == "dropped", m.get("rank", 99)))
    active = [m for m in models if m.get("status") != "dropped"]
    prices = [m["history"][current] for m in active if current in m["history"]]
    lo = min(prices) if prices else 0
    hi = max(prices) if prices else 1

    # ---- SVG line chart ----
    W, H, pad_l, pad_r, pad_t, pad_b = 980, 340, 70, 210, 20, 40
    xs = {w: pad_l + i * (W - pad_l - pad_r) / max(1, len(weeks) - 1) for i, w in enumerate(weeks)}
    ys = lambda p: pad_t + (1 - (p - lo) / max(1, hi - lo)) * (H - pad_t - pad_b)
    svg = []
    for frac in (0, 0.25, 0.5, 0.75, 1):
        p = lo + frac * (hi - lo)
        y = ys(p)
        svg.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{W - pad_r}" y2="{y:.1f}" stroke="#243244" stroke-width="1"/>')
        svg.append(f'<text x="{pad_l - 10}" y="{y + 4:.1f}" fill="#7c8da6" font-size="11" text-anchor="end">{eur(p)}</text>')
    for i, w in enumerate(weeks):
        svg.append(f'<text x="{xs[w]:.1f}" y="{H - 12}" fill="#7c8da6" font-size="11" text-anchor="middle">{week_label(w, current).replace(CUR_MARK, "")}</text>')
    if current in xs:
        svg.append(f'<line x1="{xs[current]:.1f}" y1="{pad_t}" x2="{xs[current]:.1f}" y2="{H - pad_b}" stroke="#38bdf8" stroke-width="1" stroke-dasharray="4 4" opacity="0.7"/>')
    for idx, m in enumerate(models):
        color = COLORS[idx % len(COLORS)]
        pts = [(weeks.index(w), m["history"][w]) for w in weeks if w in m["history"] and m["history"][w] is not None]
        if not pts:
            continue
        d = " ".join(f"{'M' if i == 0 else 'L'}{xs[weeks[g]]:.1f},{ys(p):.1f}" for i, (g, p) in enumerate(pts))
        dropped_line = m.get("status") == "dropped"
        dash = ' stroke-dasharray="7 5"' if dropped_line else ""
        op = 0.45 if dropped_line else 1
        svg.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" opacity="{op}"{dash}/>')
        g, p = pts[-1]
        svg.append(f'<circle cx="{xs[weeks[g]]:.1f}" cy="{ys(p):.1f}" r="3.4" fill="{color}"/>')
        svg.append(f'<text x="{xs[weeks[g]] + 8:.1f}" y="{ys(p) + 4:.1f}" fill="{color}" font-size="11">{m["name"]}</text>')

    # ---- table ----
    head = "".join(f'<th class="{"cur" if w == current else ""}">{week_label(w, current)}</th>' for w in weeks)
    display_rank = {m["id"]: i + 1 for i, m in enumerate(models) if m.get("status") != "dropped"}
    rows = []
    for m in models:
        hist = m["history"]
        cls = " class=\"out\"" if m.get("status") == "dropped" else ""
        cells = []
        for w in weeks:
            p = hist.get(w)
            cell_cls = "cur" if w == current else ""
            cells.append(f'<td class="{cell_cls}">{eur(p) if p else "·"}</td>')
        series = [hist[w] for w in weeks if w in hist][-10:]
        badge = {"dropped": "OUT", "new": "NEW"}.get(m.get("status"), "●")
        rows.append(
            f'<tr{cls}><td class="rank">{display_rank.get(m["id"], "–")}</td>'
            f'<td class="name"><a href="{m.get("url", "#")}">{m["name"]}</a>'
            f'<span class="why">{m.get("why", "")}</span></td>'
            f'<td>{m.get("panel", "")}</td>' + "".join(cells) +
            f'<td class="spark">{spark(series)}</td><td class="status {badge.lower()}">{badge}</td></tr>'
        )

    cards = "".join(
        f'<div class="card"><div class="k">{k}</div><div class="v">{v}</div></div>'
        for k, v in (("Models tracked", len(active)),
                     ("Cheapest", eur(lo) if prices else "–"),
                     ("Most expensive", eur(hi) if prices else "–"),
                     ("Dropped", len(models) - len(active)))
    )
    html = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>{data.get("meta", {}).get("title", "65-inch TV price watch")} · {current}</title>
<style>
:root{{--bg:#0b1220;--panel:#111a2b;--line:#1f2c42;--txt:#e6edf7;--dim:#8ba0bd;--accent:#38bdf8;--good:#4ade80;--bad:#f87171;--warn:#fbbf24}}
*{{box-sizing:border-box}}
body{{margin:0;background:radial-gradient(1200px 600px at 20% -10%,#16233a 0%,var(--bg) 55%);color:var(--txt);font:14px/1.5 ui-sans-serif,-apple-system,Segoe UI,Roboto,Helvetica,Arial}}
.wrap{{max-width:1240px;margin:0 auto;padding:28px 22px 60px}}
header{{display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:18px}}
h1{{font-size:22px;margin:0;letter-spacing:.2px}}
.sub{{color:var(--dim);font-size:13px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0 22px}}
.card{{background:linear-gradient(180deg,#131f33,#0f1728);border:1px solid var(--line);border-radius:12px;padding:12px 14px}}
.card .k{{color:var(--dim);font-size:12px;text-transform:uppercase;letter-spacing:.08em}}
.card .v{{font-size:20px;font-weight:650;margin-top:4px}}
.chart{{background:#0e1727;border:1px solid var(--line);border-radius:14px;padding:10px 8px 4px;margin-bottom:22px}}
table{{width:100%;border-collapse:separate;border-spacing:0;font-variant-numeric:tabular-nums}}
th,td{{padding:9px 10px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2),th:nth-child(3),td:nth-child(3){{text-align:left}}
th{{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--dim);font-weight:600;position:sticky;top:0;background:var(--panel)}}
th.cur,td.cur{{background:rgba(56,189,248,.10);color:#dff3ff;font-weight:650}}
.name a{{color:var(--txt);text-decoration:none;border-bottom:1px dotted #33506f}}
.name a:hover{{color:var(--accent)}}
.why{{display:block;color:var(--dim);font-size:11.5px;margin-top:2px;white-space:normal;max-width:330px}}
tr.out td{{opacity:.42}}
tr.out .name a{{text-decoration:line-through}}
.spark{{color:#93c5fd;letter-spacing:1px;font-size:15px}}
.status{{font-weight:700;font-size:11px;letter-spacing:.06em}}
.status.out{{color:var(--bad)}} .status.new{{color:var(--good)}} .status.●{{color:var(--dim)}}
.rec{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-top:24px}}
.rec div{{background:linear-gradient(180deg,#10243a,#0d1a2b);border:1px solid #1e3a55;border-radius:12px;padding:14px 16px}}
.rec b{{color:var(--accent);font-size:11px;letter-spacing:.09em;text-transform:uppercase}}
footer{{color:var(--dim);font-size:12px;margin-top:26px;border-top:1px solid var(--line);padding-top:12px}}
</style></head><body><div class="wrap">
<header><div><h1>{data.get("meta", {}).get("title", "65-inch TV price watch")}</h1>
<div class="sub">Week {current} · prices EUR incl. 21% VAT · generated {date.today().isoformat()}</div></div>
<div class="sub">Belgium · Coolblue / MediaMarkt / Vanden Borre</div></header>
<div class="cards">{cards}</div>
<div class="chart"><svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Price history">{"".join(svg)}</svg></div>
<table><thead><tr><th>#</th><th>Model</th><th>Panel</th>{head}<th>Trend</th><th>Status</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<div class="rec">{_rec_cards(data, current)}</div>
<footer>{data.get("meta", {}).get("note", "")}</footer>
</div></body></html>'''
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    # stable filename so the reader never has to guess the ISO week
    latest = out.parent / "report-latest.html"
    latest.write_text(html, encoding="utf-8")
    return out


def _rec_cards(data, current):
    rec = data.get("meta", {}).get("recommendation", {})
    derived = str(data.get("meta", {}).get("recommendation_week") or "")
    note = (f'<p class="note">Ranking re-derived {derived}.</p>' if derived >= current else
            f'<p class="note">Ranking NOT re-derived for {current} (last {derived or "never"}).</p>')
    if not rec:
        return ""
    out = [note]
    for key, label in (("overall", "Best overall"), ("value", "Best value"), ("budget", "Budget")):
        if rec.get(key):
            out.append(f'<div><b>{label}</b><div>{rec_line(data, key, current)}</div></div>')
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", default="assets/history.json")
    ap.add_argument("--out", default="report.html")
    ap.add_argument("--weeks", type=int, default=6)
    ap.add_argument("--week", default=None, help="current ISO week, e.g. 2026-W47")
    args = ap.parse_args()

    data = json.loads(Path(args.history).read_text(encoding="utf-8"))
    weeks = sorted({w for m in data["models"] for w in m["history"]})
    current = args.week or weeks[-1]
    prev_week = weeks[weeks.index(current) - 1] if weeks.index(current) > 0 else None

    print(terminal_report(data, weeks, current, prev_week, args.weeks))
    path = html_report(data, weeks, current, prev_week, args.out)
    print(f"\nHTML: {path}")


if __name__ == "__main__":
    main()
