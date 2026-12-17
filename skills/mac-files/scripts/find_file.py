#!/usr/bin/env python3
"""mac-files: locate files on this Mac (Spotlight + find) and on mounted NAS shares.

Stdlib only. Prints a markdown hit list: local hits first, then NAS hits, newest first.
"""
import argparse, os, re, shutil, subprocess, sys, time

NAS_HOST = "NAS._smb._tcp.local"
SKIP_MOUNT_RE = re.compile(r"/(\.timemachine|Back.ups van MacBook)", re.IGNORECASE)


def run(cmd, timeout):
    """Run cmd; return (stdout, timed_out)."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout or "", False
    except subprocess.TimeoutExpired as e:
        out = e.stdout or b""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return out, True
    except FileNotFoundError:
        return "", False


def nas_mounts():
    out, _ = run(["mount"], 10)
    res = {}
    for line in out.splitlines():
        if "(smbfs" not in line or " on " not in line:
            continue
        left, rest = line.split(" on ", 1)
        mp = rest.split(" (", 1)[0].strip()
        share = left.rsplit("/", 1)[-1]
        if SKIP_MOUNT_RE.search(mp):
            continue
        res[share] = mp
    return res


def ensure_mount(share, wait=20):
    cur = nas_mounts()
    if share in cur:
        return cur[share]
    url = "smb://%s/%s" % (NAS_HOST, share.replace(" ", "%20"))
    subprocess.run(["open", "-g", url], capture_output=True)
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(1)
        cur = nas_mounts()
        if share in cur:
            return cur[share]
    return None


def ext_ok(path, exts):
    if not exts:
        return True
    s = path.lower()
    return any(s.endswith("." + e.lower().lstrip(".")) for e in exts)


def human(n):
    f = float(n)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if f < 1024 or u == "TB":
            return ("%.0f %s" if u == "B" else "%.1f %s") % (f, u)
        f /= 1024.0
    return str(n)


def clean(p):
    home = os.path.expanduser("~")
    return p.replace(home, "~", 1) if p.startswith(home) else p


def fmt(p):
    try:
        st = os.stat(p)
        mt = time.strftime("%Y-%m-%d", time.localtime(st.st_mtime))
        if os.path.isdir(p):
            return "dir        %s  %s/" % (mt, clean(p))
        return "%-10s %s  %s" % (human(st.st_size), mt, clean(p))
    except OSError:
        return "%-10s %-10s  %s" % ("-", "-", clean(p))


def local_search(q, exts, under, timeout, deep):
    hits, timed_out = set(), False
    qq = q.replace('"', '\\"')
    query = 'kMDItemFSName == "*%s*"c' % qq
    if exts:
        query += " && (" + " || ".join('kMDItemFSName == "*.%s"c' % e.lstrip(".") for e in exts) + ")"
    if not deep and shutil.which("mdfind"):
        cmd = ["mdfind"]
        if under:
            cmd += ["-onlyin", os.path.expanduser(under)]
        cmd.append(query)
        out, timed_out = run(cmd, timeout)
        for line in out.splitlines():
            if line and os.path.exists(line) and (os.path.isdir(line) or ext_ok(line, exts)):
                hits.add(line)
    if deep or len(hits) < 5:
        roots = [under] if under else ["~"]
        pats = ["*" + q + "*.%s" % e.lstrip(".") for e in exts] if exts else ["*" + q + "*"]
        for root in roots:
            r = os.path.expanduser(root)
            for pat in pats:
                cmd = ["find", r, "-maxdepth", "7", "-iname", pat,
                       "-not", "-path", "*/Library/Caches/*", "-not", "-path", "*/.Trash/*",
                       "-not", "-path", "*/node_modules/*", "-print"]
                out, to = run(cmd, timeout)
                timed_out = timed_out or to
                for line in out.splitlines():
                    if line and os.path.exists(line):
                        hits.add(line)
    return hits, timed_out


def nas_search(q, exts, mounts, depth, timeout):
    hits, timed_out, partial = set(), False, []
    pats = ["*" + q + "*.%s" % e.lstrip(".") for e in exts] if exts else ["*" + q + "*"]
    for share, mp in mounts.items():
        if not os.path.isdir(mp):
            continue
        for pat in pats:
            cmd = ["find", mp, "-maxdepth", str(depth), "-iname", pat, "-print"]
            out, to = run(cmd, timeout)
            if to:
                timed_out = True
                partial.append(share)
            for line in out.splitlines():
                if line and os.path.exists(line):
                    hits.add(line)
    return hits, timed_out, partial


def section(title, files, limit):
    if not files:
        return
    print("\n**%s**" % title)
    for p in files[:limit]:
        print("- " + fmt(p))
    if len(files) > limit:
        print("- ... %d more in %s (raise --limit)" % (len(files) - limit, title))


def main():
    ap = argparse.ArgumentParser(description="Find files on this Mac and the mounted NAS shares")
    ap.add_argument("query", help="name fragment (case-insensitive)")
    ap.add_argument("--ext", action="append", default=[], help="extension filter, repeated ok (pdf, jpg)")
    ap.add_argument("--under", help="restrict the local search to a folder (e.g. ~/Documents)")
    ap.add_argument("--nas", action="store_true", help="also search the mounted NAS shares")
    ap.add_argument("--local-only", action="store_true", help="Mac only (default when --nas is not given)")
    ap.add_argument("--nas-only", action="store_true", help="NAS only, skip Spotlight/find")
    ap.add_argument("--mount", default="", help="comma list of NAS shares to mount first (photo,music,...)")
    ap.add_argument("--depth", type=int, default=2, help="NAS find depth (default 2)")
    ap.add_argument("--limit", type=int, default=20, help="max hits to print (default 20)")
    ap.add_argument("--timeout", type=int, default=25, help="seconds per search step (default 25)")
    ap.add_argument("--deep", action="store_true", help="force the find fallback on the Mac")
    ap.add_argument("--reveal", action="store_true", help="reveal the first hit in Finder")
    a = ap.parse_args()

    exts = []
    for e in a.ext:
        exts += [x.strip().lower() for x in e.split(",") if x.strip()]
    notes, lhits, nhits = [], set(), set()
    mounts = nas_mounts()
    for s in [x.strip() for x in a.mount.split(",") if x.strip()]:
        mp = ensure_mount(s)
        if mp:
            mounts[s] = mp
            notes.append("mounted %s at %s" % (s, mp))
        else:
            notes.append("could NOT mount share %r" % s)

    local_to = nas_to = False
    if not a.nas_only:
        lhits, local_to = local_search(a.query, exts, a.under, a.timeout, a.deep)
    if (a.nas or a.nas_only) and not a.local_only:
        nhits, nas_to, partial = nas_search(a.query, exts, mounts, a.depth, a.timeout)
        if partial:
            notes.append("find timed out on %s (partial results)" % ", ".join(sorted(set(partial))))

    lf = sorted((p for p in lhits if os.path.exists(p)), key=lambda p: os.stat(p).st_mtime, reverse=True)
    nf = sorted((p for p in nhits if os.path.exists(p)), key=lambda p: os.stat(p).st_mtime, reverse=True)
    print("### %d hit(s) for %r%s" % (len(lf) + len(nf), a.query, (" [." + ",".join(exts) + "]") if exts else ""))
    section("Mac", lf, a.limit)
    if (a.nas or a.nas_only) and not a.local_only:
        section("NAS", nf, a.limit)
    if not lf and not nf:
        print("- (nothing found%s)" % (" — " + "; ".join(notes) if notes else ""))
    if notes and (lf or nf):
        print("\nNotes: " + "; ".join(notes))
    if local_to:
        print("Note: local search timed out — narrow with --under.")
    if nas_to:
        print("Note: a NAS find timed out at depth %d — results are partial; lower --depth or search a subfolder." % a.depth)
    first = (lf or nf or [None])[0]
    if a.reveal and first:
        subprocess.run(["open", "-R", first], capture_output=True)


if __name__ == "__main__":
    main()
