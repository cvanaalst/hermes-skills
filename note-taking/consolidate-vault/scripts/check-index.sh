#!/usr/bin/env bash
# Compare memory/index.md wikilinks against the files actually in memory/.
# Usage: bash check-index.sh [vault-root]   (default /opt/data/obsidian-vault)
# Exit 0 = index matches, 1 = drift found, 2 = no index. No GNU-only find
# flags, so it works on macOS too; paths with spaces are handled.
set -uo pipefail
vault="${1:-/opt/data/obsidian-vault}"
idx="$vault/memory/index.md"
if [ ! -f "$idx" ]; then echo "no index at $idx" >&2; exit 2; fi

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

# files: every note except the index itself, vault-relative, no .md suffix
( cd "$vault/memory" && find . -name '*.md' ! -name 'index.md' ) \
  | sed -e 's#^\./##' -e 's#\.md$##' | sort -u > "$tmp/files"

# links: [[folder/name]], [[folder/name|alias]], [[folder/name#heading]]
grep -oE '\[\[[^]]+\]\]' "$idx" \
  | sed -e 's#^\[\[##' -e 's#\]\]$##' -e 's#|.*$##' -e 's##.*$##' -e 's#\.md$##' \
  | sed 's#^/##' | sort -u > "$tmp/links"

files=$(wc -l < "$tmp/files" | tr -d ' ')
links=$(wc -l < "$tmp/links" | tr -d ' ')
echo "memory notes: $files   index wikilinks: $links"

status=0
if comm -23 "$tmp/links" "$tmp/files" > "$tmp/dead" && [ -s "$tmp/dead" ]; then
  echo "DEAD (linked, no file):"
  while IFS= read -r p; do echo "  $p"; done < "$tmp/dead"
  status=1
fi
if comm -13 "$tmp/links" "$tmp/files" > "$tmp/miss" && [ -s "$tmp/miss" ]; then
  echo "UNINDEXED (file, no link):"
  while IFS= read -r p; do echo "  $p"; done < "$tmp/miss"
  status=1
fi
[ "$status" -eq 0 ] && echo "index is current"
exit "$status"
