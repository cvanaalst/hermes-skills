#!/usr/bin/env python3
"""Publish the weekly TV price report as a markdown note into the shared vault inbox.

Writes ONE file:
    <vault>/inbox/hermes/<UTC yyyy-mm-dd-HHMM>-be-tv-price-watch.md

with vault frontmatter (agent/date/folder/project/type) so the daily
`consolidate-vault` job folds it into `memory/reports/be-tv-price-watch.md`.

No HTML, no SVG is written to the vault: the report IS the markdown table.
The optional local HTML dashboard stays in the research profile's reports dir
for chat previews and is never committed to the vault.

Usage:
    python scripts/publish_vault.py --history assets/history.json \
        --vault /opt/data/obsidian-vault [--week 2026-W47] [--weeks 6] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import eur, spark, status_of  # noqa: E402

INBOX = Path("inbox") / "hermes"
SLUG = "be-tv-price-watch"
FOLDER = "reports"
PROJECT = "be-tv-price-watch"  # the week is appended: be-tv-price-watch-2026-W47
COMMIT_MSG = "chore(hermes): add inbox note"


def git(vault, *args):
    return subprocess.run(["git", "-C", str(vault), *args], capture_output=True, text=True)


def build_markdown(data, weeks, current, prev_week, n_weeks, now):
    models = sorted(data["models"], key=lambda m: (m.get("status") == "dropped", m.get("rank", 99)))
    active = [m for m in models if m.get("status") != "dropped"]
    display_rank = {m["id"]: i + 1 for i, m in enumerate(active)}
    show = weeks[-n_weeks:]

    head = "| # | Model | Panel | " + " | ".join(w.split("-")[1] for w in show) + " | Δ 1wk | Trend | Status |"
    sep = "|---:|---|---|" + "---:|" * len(show) + "---:|---|:--|"
    rows = []
    for m in models:
        h = m["history"]
        price = h.get(current)
        prev = h.get(prev_week) if prev_week else None
        if price is not None and prev is not None and abs(price - prev) >= 50:
            delta = f"{int(price - prev):+d}"
        else:
            delta = "–"
        series = [h[w] for w in weeks if h.get(w) is not None][-8:]
        name = f"[{m['name']}]({m.get('url', '')})" if m.get("url") else m["name"]
        if m.get("status") == "dropped":
            # drop-outs stay in the main table, struck through
            name = f"~~{name}~~"
        cells = [str(display_rank.get(m["id"], "–")), name, m.get("panel", "")]
        cells += [eur(h.get(w)) if h.get(w) else "·" for w in show]
        cells += [delta, spark(series), status_of(m, current, prev_week, price)]
        rows.append("| " + " | ".join(cells) + " |")

    rec = data.get("meta", {}).get("recommendation", {})
    rec_lines = []
    for key, label in (("overall", "Best overall"), ("value", "Best value"), ("budget", "Budget")):
        r = rec.get(key)
        if not r:
            continue
        if isinstance(r, str):
            rec_lines.append(f"> - **{label}** — {r}")
            continue
        m = next((x for x in data["models"] if x["id"] == r.get("model_id")), None)
        if m:
            why = f" — {r['why']}" if r.get("why") else ""
            rec_lines.append(f"> - **{label}** — {m['name']} ({eur(m['history'].get(current))}){why}")

    dropped_lines = []
    for m in models:
        if m.get("status") != "dropped":
            continue
        last = max((w for w, p in m["history"].items() if p is not None), default=None)
        dropped_lines.append(
            f"- ~~{m['name']}~~ — left {m.get('dropped_week', '?')}, "
            f"last {eur(m['history'].get(last)) if last else 'n/a'} · {m.get('drop_reason', 'dropped')}"
        )

    move_lines = []
    if prev_week:
        moves = []
        for m in data["models"]:
            if m.get("status") == "dropped":
                continue
            p0, p1 = m["history"].get(prev_week), m["history"].get(current)
            if p0 and p1 and abs(p1 - p0) >= 50:
                moves.append((abs(p1 - p0), m["name"], p1 - p0))
        for _, name, d in sorted(moves, reverse=True)[:5]:
            arrow = "▼" if d < 0 else "▲"
            move_lines.append(f"- {arrow} {name}: {eur(abs(d))}")

    prices = [m["history"][current] for m in active if m["history"].get(current)]
    title = data.get("meta", {}).get("title", '65" TV price watch')

    parts = [
        "---",
        "agent: hermes",
        f"date: {now.date().isoformat()}",
        f"folder: {FOLDER}",
        # week-suffixed project slug: consolidation then writes one memory file per week
        # (memory/reports/be-tv-price-watch-2026-W47.md) instead of overwriting a single file
        f"project: {PROJECT}-{current}",
        "type: reference",
        "week: " + current,
        f"generated: {now.strftime('%Y-%m-%d %H:%M')} UTC",
        f"models: {len(active)}",
        "price_range: " + (f"{eur(min(prices))} – {eur(max(prices))}" if prices else "n/a"),
        "---",
        "",
        f"# {title} · {current}",
        "",
        f"Prices in EUR incl. 21% VAT · week **{current}** · source: Coolblue.be product pages "
        "(cross-checked MediaMarkt / Vanden Borre).",
        "",
        "> [!tip] Recommendation",
        *(rec_lines or ["> - none set"]),
        "",
        f"## Price history (last {len(show)} week{'s' if len(show) != 1 else ''}, current week = {current})",
        "",
        head,
        sep,
        *rows,
        "",
        "**Legend** — last column = this week · ● no move · ▼/▲ move ≥ € 50 · "
        "**OUT** = left the list, kept for history.",
        "",
        "## Out of the list",
        "",
        *(dropped_lines or ["- none"]),
    ]
    if move_lines:
        parts += ["", "## Moves this week (≥ € 50)", "", *move_lines]
    parts += [
        "",
        "> [!info] How this note is made",
        "> Generated weekly by the `be-tv-price-watch` skill (Hermes cron, Sundays ~12:00 Europe/Brussels).",
        "> It lands in `inbox/hermes/` and the daily `consolidate-vault` job folds it into "
        f"`memory/reports/{PROJECT}-{current}.md`. Do not edit by hand — discuss changes in the chat.",
        "",
    ]
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", default="assets/history.json")
    ap.add_argument("--vault", required=True)
    ap.add_argument("--week", default=None)
    ap.add_argument("--weeks", type=int, default=6)
    ap.add_argument("--now", default=None, help="override UTC timestamp, for tests")
    ap.add_argument("--dry-run", action="store_true", help="print the note, write nothing")
    args = ap.parse_args()

    vault = Path(args.vault).expanduser()
    if not (vault / ".obsidian").exists():
        sys.exit(f"not an Obsidian vault: {vault}")
    if not (vault / INBOX).is_dir():
        sys.exit(f"missing inbox dir: {vault / INBOX}")

    data = json.loads(Path(args.history).read_text(encoding="utf-8"))
    weeks = sorted({w for m in data["models"] for w in m["history"]})
    current = args.week or weeks[-1]
    prev_week = weeks[weeks.index(current) - 1] if weeks.index(current) > 0 else None
    now = datetime.strptime(args.now, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) if args.now \
        else datetime.now(timezone.utc)

    note = build_markdown(data, weeks, current, prev_week, args.weeks, now)
    if args.dry_run:
        print(note)
        return

    if not git(vault, "remote").stdout.strip():
        sys.exit(f"vault has no git remote: {vault}")
    pull = git(vault, "pull", "--rebase", "--autostash")
    print("pull:", (pull.stdout or pull.stderr).strip()[:200])

    target = vault / INBOX / f"{now.strftime('%Y-%m-%d-%H%M')}-{SLUG}.md"
    target.write_text(note, encoding="utf-8")
    print("wrote:", target)

    # section path only — never `git add -A`: another agent's work must not ride along
    git(vault, "add", str(target.relative_to(vault)))
    staged = git(vault, "diff", "--cached", "--name-only").stdout.strip().splitlines()
    if not staged:
        print("nothing staged — aborting")
        return
    commit = git(vault, "commit", "-m", COMMIT_MSG)
    print("commit:", (commit.stdout or commit.stderr).strip().splitlines()[0][:160])
    push = git(vault, "push", "origin", "HEAD")
    print("push:", (push.stdout or push.stderr).strip()[-300:])

    # prove it landed on the remote, not just locally. `origin/main` can be stale for a second
    # while Obsidian-Git pushes its own backup commit, so read the remote ref directly and
    # retry rather than trusting a just-fetched tracking ref.
    rel = str(target.relative_to(vault))
    for attempt in range(3):
        remote = git(vault, "ls-remote", "origin", "refs/heads/main").stdout.split()
        if remote and git(vault, "cat-file", "-e", f"{remote[0]}:{rel}").returncode == 0:
            print("on origin/main: YES —", remote[0][:9], rel)
            return
        time.sleep(2)
    print("on origin/main: NOT VERIFIED —", rel, "(push said ok; check the remote by hand)")


if __name__ == "__main__":
    main()
