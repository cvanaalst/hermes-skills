#!/usr/bin/env python3
"""Audit the shared Obsidian vault: index drift, broken links, inbox backlog, git state.

Read-only. Never writes to the vault, the index or git history.
Exit 0 = healthy, 1 = drift or backlog found, 2 = vault missing / not a git repo.

Usage:
    python3 vault_health.py [--vault PATH] [--json] [--fetch] [--stale-days N]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

WIKILINK = re.compile(r"\[\[([^\]]+)\]\]")
INBOXES = ("claude", "hermes", "kilo")


def sh(args: list[str], cwd: Path) -> tuple[int, str]:
    p = subprocess.run(args, cwd=str(cwd), capture_output=True, text=True)
    return p.returncode, (p.stdout or "").strip()


def strip_link(raw: str) -> str:
    t = raw.split("|", 1)[0].split("#", 1)[0].strip()
    if t.endswith(".md"):
        t = t[:-3]
    return t.lstrip("/")


def audit(vault: Path, stale_days: int) -> dict:
    mem = vault / "memory"
    index = mem / "index.md"
    out: dict = {"vault": str(vault), "problems": []}

    if not index.is_file():
        out["problems"].append(f"no index at {index}")
        return out

    # ---- notes and index links -------------------------------------------
    # Index files are memory/index.md plus every folder sub-index (*/index.md,
    # e.g. memory/sports-health/index.md); their wikilinks are pooled.
    note_paths = sorted(
        (str(p.relative_to(mem))[:-3].replace(os.sep, "/"), p)
        for p in mem.rglob("*.md")
        if p != index
    )
    notes = [k for k, _ in note_paths]
    index_files = sorted(mem.rglob("index.md"))
    link_text = "\n".join(p.read_text(encoding="utf-8") for p in index_files)
    links = sorted({strip_link(m) for m in WIKILINK.findall(link_text)} - {""})
    note_set, link_set = set(notes), set(links)

    dead = sorted(link_set - note_set)
    unindexed = sorted(note_set - link_set)

    # ---- links inside notes that point nowhere ---------------------------
    broken: list[tuple[str, str]] = []
    for rel, npath in note_paths:
        body = npath.read_text(encoding="utf-8", errors="replace")
        for raw in WIKILINK.findall(body):
            tgt = strip_link(raw)
            if not tgt or tgt.startswith(("http", "#")):
                continue
            # placeholders and template examples are not links: [[<folder>/<file>]], [[family/...]]
            if any(x in tgt for x in ("...", "<", ">")) or tgt.endswith("/"):
                continue
            stem_ok = tgt in note_set or Path(tgt).name in {Path(n).name for n in note_set}
            if not stem_ok:
                broken.append((rel, raw))

    # ---- inbox backlog ----------------------------------------------------
    today = dt.date.today()
    inbox: dict[str, dict] = {}
    for name in INBOXES:
        d = vault / "inbox" / name
        if not d.is_dir():
            continue
        notes_in = sorted(p for p in d.glob("*.md"))
        oldest = None
        ages = []
        for p in notes_in:
            try:
                day = dt.date.fromisoformat(p.name[:10])
            except ValueError:
                day = dt.date.fromtimestamp(p.stat().st_mtime)
            ages.append((today - day).days)
            if oldest is None or (today - day).days > oldest[1]:
                oldest = (p.name, (today - day).days)
        inbox[name] = {"count": len(notes_in), "oldest": oldest}

    # ---- git state --------------------------------------------------------
    git: dict = {}
    if (vault / ".git").exists():
        if os.environ.get("VAULT_HEALTH_FETCH") == "1":
            sh(["git", "fetch", "--prune", "--quiet"], vault)
        rc, st = sh(["git", "status", "--porcelain"], vault)
        git["dirty_files"] = len([l for l in st.splitlines() if l.strip()]) if rc == 0 else None
        rc, counts = sh(["git", "rev-list", "--left-right", "--count", "HEAD...@{u}"], vault)
        if rc == 0 and counts:
            ahead, behind = counts.split()
            git["ahead"], git["behind"] = int(ahead), int(behind)
        else:
            git["upstream"] = False
        rc, log = sh(["git", "log", "-1", "--format=%h %cI %s"], vault)
        if rc == 0:
            git["head"] = log
        rc, clog = sh(
            ["git", "log", "-1", "--format=%h %cI %s", "--grep=consolidat"], vault)
        if rc == 0 and clog:
            git["last_consolidation"] = clog
            stamp = clog.split()[1]
            try:
                when = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                git["consolidation_age_hours"] = round(
                    (dt.datetime.now(dt.timezone.utc) - when).total_seconds() / 3600, 1)
            except Exception:
                pass

    # ---- verdict ----------------------------------------------------------
    problems = out["problems"]
    if dead:
        problems.append(f"{len(dead)} dead index link(s)")
    if unindexed:
        problems.append(f"{len(unindexed)} unindexed note(s)")
    if broken:
        problems.append(f"{len(broken)} broken wikilink(s) inside notes")
    for name, info in inbox.items():
        if info["count"] and info["oldest"] and info["oldest"][1] > stale_days:
            problems.append(
                f"inbox/{name}: {info['count']} note(s), oldest {info['oldest'][1]}d")
    if git.get("dirty_files"):
        problems.append(f"vault working tree has {git['dirty_files']} uncommitted change(s)")
    if git.get("behind"):
        problems.append(f"local branch is {git['behind']} commit(s) behind origin")
    if git.get("ahead"):
        problems.append(f"local branch is {git['ahead']} commit(s) ahead of origin (not pushed)")

    out.update({
        "notes": len(notes),
        "index_links": len(links),
        "dead_links": dead,
        "unindexed": unindexed,
        "broken_wikilinks": broken[:50],
        "inbox": inbox,
        "git": git,
        "problems": problems,
        "healthy": not problems,
    })
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vault", default=os.environ.get("OBSIDIAN_VAULT_PATH",
                                                      "/opt/data/obsidian-vault"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fetch", action="store_true", help="git fetch before comparing")
    ap.add_argument("--stale-days", type=int, default=3,
                    help="inbox note age that counts as backlog (default 3)")
    a = ap.parse_args()
    if a.fetch:
        os.environ["VAULT_HEALTH_FETCH"] = "1"
    vault = Path(a.vault)
    if not vault.is_dir():
        print(f"vault not found: {vault}", file=sys.stderr)
        return 2
    res = audit(vault, a.stale_days)
    if a.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("healthy") else 1

    print(f"vault: {res['vault']}")
    print(f"notes in memory/: {res.get('notes', 0)}   index wikilinks: {res.get('index_links', 0)}")
    g = res.get("git", {})
    if g:
        print(f"git: {g.get('head', 'unknown')}")
        if g.get("last_consolidation"):
            print(f"last consolidation: {g['last_consolidation']} "
                  f"({g.get('consolidation_age_hours', '?')} h ago)")
        if "ahead" in g:
            print(f"branch: {g['ahead']} ahead / {g['behind']} behind origin; "
                  f"{g.get('dirty_files', 0)} uncommitted file(s)")
    for name, info in res.get("inbox", {}).items():
        oldest = info["oldest"]
        extra = f" — oldest {oldest[0]} ({oldest[1]}d)" if oldest else ""
        print(f"inbox/{name}: {info['count']} note(s){extra}")
    if res.get("dead_links"):
        print("DEAD (linked in index, no file):")
        for d in res["dead_links"]:
            print(f"  {d}")
    if res.get("unindexed"):
        print("UNINDEXED (file, no index link):")
        for d in res["unindexed"]:
            print(f"  {d}")
    if res.get("broken_wikilinks"):
        print("BROKEN wikilinks inside notes:")
        for src, raw in res["broken_wikilinks"]:
            print(f"  {src} -> [[{raw}]]")
    if res.get("healthy"):
        print("vault is healthy")
    else:
        print("problems:")
        for p in res["problems"]:
            print(f"  - {p}")
    return 0 if res.get("healthy") else 1


if __name__ == "__main__":
    sys.exit(main())
