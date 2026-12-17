#!/usr/bin/env python3
"""Deliver a research report into the shared Obsidian vault inbox.

Routing rule (user-decided 2026-11-28): `product-buying-research` output goes to the
**vault**, `be-tv-price-watch` output goes to the **reports site**. This script is the
vault half. It never writes outside `<vault>/inbox/hermes/`, never touches `memory/`,
and stages exactly one path.

Usage:
    python scripts/vault_note.py --source report.md --project tv-2026-w48 --title "65\" TV, BE"
    python scripts/vault_note.py --source report.md --project tv-2026-w48 --dry-run
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_VAULT = "/opt/data/obsidian-vault"
INBOX = "inbox/hermes"


def sh(args: list[str], check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(args, text=True, check=check, capture_output=True)


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:60] or "note"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="markdown body file (the research report)")
    ap.add_argument("--project", required=True, help="project slug, e.g. product-buying-research-tv-2026-W48")
    ap.add_argument("--title", default="", help="optional H1; the source's own H1 is kept when blank")
    ap.add_argument("--folder", default="reports", help="target subfolder under memory/ (default: reports)")
    ap.add_argument("--type", default="finding", choices=["decision", "finding", "status", "bugfix", "reference"])
    ap.add_argument("--vault", default=DEFAULT_VAULT)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-push", action="store_true", help="write and commit, skip the push")
    args = ap.parse_args()

    vault = Path(args.vault)
    inbox = vault / INBOX
    if not inbox.is_dir():
        print(f"ERROR: {inbox} does not exist - refusing to create a vault structure", file=sys.stderr)
        return 2

    body = Path(args.source).read_text(encoding="utf-8").strip("\n")
    if args.title and not body.startswith("# "):
        body = f"# {args.title}\n\n{body}"

    when = datetime.now(timezone.utc)
    stamp = when.strftime("%Y-%m-%d-%H%M")
    name = f"{stamp}-{slugify(args.project)}.md"
    target = inbox / name

    front = (
        "---\n"
        "agent: hermes\n"
        f"date: {when.strftime('%Y-%m-%d')}\n"
        f"folder: {args.folder}\n"
        f"project: {args.project}\n"
        f"type: {args.type}\n"
        "---\n\n"
    )
    note = front + body + "\n"

    if args.dry_run:
        print(f"--- would write {target} ({len(note)} chars) ---")
        print(note[:1500] + ("\n... [truncated]" if len(note) > 1500 else ""))
        return 0

    if target.exists():
        print(f"ERROR: {target} already exists - a note was written in this minute; rename instead of overwriting",
              file=sys.stderr)
        return 3

    # the vault is shared with other agents: rebase before writing
    r = sh(["git", "-C", str(vault), "pull", "--rebase"])
    if r.returncode != 0:
        print(f"pull --rebase failed, continuing on the local branch:\n{r.stderr.strip()}", file=sys.stderr)

    target.write_text(note, encoding="utf-8")

    rel = f"{INBOX}/{name}"
    sh(["git", "-C", str(vault), "add", rel])                     # this path only - never -A

    # a fresh clone or a container can lack a git identity; fall back explicitly
    ident = []
    if not sh(["git", "-C", str(vault), "config", "user.email"]).stdout.strip():
        ident = ["-c", "user.name=Hermes Agent", "-c", "user.email=hermes@localhost"]
    c = sh(["git"] + ident + ["-C", str(vault), "commit", "-q", "-m", "chore(hermes): add inbox note"])
    if c.returncode != 0:
        print(f"commit failed:\n{c.stderr.strip() or c.stdout.strip()}", file=sys.stderr)
        return 4
    print(f"committed: {rel}")

    if args.no_push:
        print("push skipped (--no-push)")
        return 0

    p = sh(["git", "-C", str(vault), "push"])
    head = sh(["git", "-C", str(vault), "rev-parse", "HEAD"]).stdout.strip()
    remote = sh(["git", "-C", str(vault), "ls-remote", "origin", "refs/heads/main"]).stdout.split()
    on_main = bool(remote) and remote[0] == head
    has_file = sh(["git", "-C", str(vault), "cat-file", "-e", f"{head}:{rel}"]).returncode == 0
    print(f"push: {'ok' if p.returncode == 0 else 'FAILED'}")
    print(f"on origin/main: {'YES' if on_main else 'NOT VERIFIED'} - {head[:9]} {rel if has_file else '(file missing!)'}")
    return 0 if (p.returncode == 0 and on_main and has_file) else 5


if __name__ == "__main__":
    raise SystemExit(main())
