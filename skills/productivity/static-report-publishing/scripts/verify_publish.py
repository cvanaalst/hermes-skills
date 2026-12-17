#!/usr/bin/env python3
"""Verify a static report publish in three layers.

Usage: verify_publish.py <site-repo> <public-url> <marker>

1. local HEAD vs origin/<branch>   -> proves the commit reached the remote
2. GET <public-url>                -> what the host serves
3. GET <public-url>?x=<epoch>      -> what the host serves on a cache miss

Exit 0 only when the remote matches AND the marker is present on the
cache-busted fetch. Uses urllib, not curl (some setups deny curl shell-out).
"""
import subprocess
import sys
import time
import urllib.request


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "verify-publish/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    repo, url, marker = sys.argv[1:4]
    failures = 0

    git(repo, "fetch", "-q", "origin")
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or "main"
    remote = git(repo, "rev-parse", "origin/%s" % branch).stdout.strip()
    if head and head == remote:
        print("remote:      MATCH      HEAD == origin/%s (%s)" % (branch, head[:8]))
    else:
        failures += 1
        print("remote:      MISMATCH   HEAD=%s origin/%s=%s" % (head[:8] or "?", branch, remote[:8] or "?"))

    sep = "&" if "?" in url else "?"
    for label, target in (("plain", url), ("cache-bust", "%s%sx=%d" % (url, sep, int(time.time())))):
        try:
            body = fetch(target)
        except Exception as exc:  # network, 404, auth
            failures += 1
            print("url %-10s ERROR      %s: %s" % (label, type(exc).__name__, exc))
            continue
        if marker in body:
            print("url %-10s FOUND      %r" % (label, marker))
        else:
            failures += 1
            print("url %-10s MISSING    %r not in %d bytes" % (label, marker, len(body)))

    print("RESULT:", "PASS" if failures == 0 else "FAIL (%d)" % failures)
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
