#!/usr/bin/env python3
"""Zet de gegenereerde nota's om naar inbox-nota's met 'Proposed content for'.

    python3 stage_inbox_notes.py STAGINGDIR INBOXDIR TARGETBASE

TARGETBASE = de vault-map waar de nota's moeten landen, bv.
memory/sports-health/labs. De inbox-nota bevat frontmatter plus de volledige
inhoud onder '## Proposed content for `<doelpad>`', zodat
consolidate-vault/scripts/apply_proposed_notes.py ze in één pass plaatst.
"""
import os
import re
import sys
from datetime import datetime, timezone

FRONT = """---
agent: hermes
date: {datum}
folder: sports-health
project: {slug}
type: reference
---

Labo-nota gegenereerd uit de PDF-reeks; inhoud staat hieronder volledig klaar.

## Proposed content for `{target}`
"""


def slugify(p):
    return re.sub(r"[^a-z0-9]+", "-", p.lower().rsplit("/", 1)[-1].replace(".md", "")).strip("-")


def main(staging, inbox, base):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
    datum = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    os.makedirs(inbox, exist_ok=True)
    n = 0
    for root, _dirs, files in os.walk(staging):
        for f in sorted(files):
            if not f.endswith(".md"):
                continue
            src = os.path.join(root, f)
            rel = os.path.relpath(src, staging)
            target = f"{base}/{rel}"
            slug = slugify(rel)
            with open(src, encoding="utf-8") as fh:
                body = fh.read()
            out = os.path.join(inbox, f"{stamp}-labo-{slug}.md")
            with open(out, "w", encoding="utf-8") as fh:
                fh.write(FRONT.format(datum=datum, slug=slug, target=target) + "\n" + body)
            n += 1
    print(f"{n} inbox-nota's geschreven in {inbox}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
