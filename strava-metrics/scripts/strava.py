#!/usr/bin/env python3
"""Minimal read-only Strava client. Stdlib only.

Commands:
  auth-url                 print the OAuth authorize URL
  exchange <code>          swap an authorization code for tokens, store the refresh token
  token                    print a fresh access token (cached)
  athlete                  the connected athlete
  activities --days N [--type TYPE] [--limit N]
  activity <id>            one activity in detail
  stats                    athlete totals
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TOKEN_URL = "https://www.strava.com/oauth/token"
API = "https://www.strava.com/api/v3"
REDIRECT = "http://localhost/exchange_token"
SCOPE = "read,activity:read_all"


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def env(name: str) -> str:
    val = (os.environ.get(name) or "").strip()
    if not val:
        die(f"{name} is not set in this profile's .env")
    return val


def hermes_home() -> Path:
    return Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))


def load_env_file() -> None:
    """Populate os.environ from $HERMES_HOME/.env (existing vars win).

    Hermes does not export profile .env values into subprocesses, so the
    script has to read them itself.
    """
    f = hermes_home() / ".env"
    try:
        lines = f.read_text().splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        if k.startswith("export "):
            k = k[len("export "):].strip()
        v = v.strip().strip('"').strip("'")
        if k and v and not (os.environ.get(k) or "").strip():
            os.environ[k] = v


def cache_path() -> Path:
    p = hermes_home() / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p / "strava_token.json"


def post_form(url: str, data: dict) -> dict:
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        die(f"HTTP {e.code} on {url}: {e.read().decode()[:400]}")
    except urllib.error.URLError as e:
        die(f"network error on {url}: {e.reason}")


def get_json(path: str, params: dict | None = None) -> dict | list:
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    req = urllib.request.Request(
        f"{API}{path}{q}",
        headers={"Authorization": f"Bearer {access_token()}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        die(f"HTTP {e.code} on {path}: {e.read().decode()[:400]}")
    except urllib.error.URLError as e:
        die(f"network error on {path}: {e.reason}")


def access_token() -> str:
    cp = cache_path()
    if cp.is_file():
        try:
            cached = json.loads(cp.read_text())
        except (ValueError, OSError):
            cached = {}
        if cached.get("expires_at", 0) - time.time() > 300 and cached.get("access_token"):
            return cached["access_token"]

    payload = post_form(
        TOKEN_URL,
        {
            "client_id": env("STRAVA_CLIENT_ID"),
            "client_secret": env("STRAVA_CLIENT_SECRET"),
            "grant_type": "refresh_token",
            "refresh_token": env("STRAVA_REFRESH_TOKEN"),
        },
    )
    cp.write_text(json.dumps({
        "access_token": payload.get("access_token"),
        "expires_at": payload.get("expires_at"),
    }))
    if not payload.get("access_token"):
        die(f"token exchange returned no access_token: {payload}")
    return payload["access_token"]


def store_refresh_token(refresh_token: str) -> str:
    env_file = hermes_home() / ".env"
    lines = env_file.read_text().splitlines() if env_file.is_file() else []
    out, replaced = [], False
    for line in lines:
        if line.startswith("STRAVA_REFRESH_TOKEN="):
            out.append(f"STRAVA_REFRESH_TOKEN={refresh_token}")
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.append(f"STRAVA_REFRESH_TOKEN={refresh_token}")
    env_file.write_text("\n".join(out) + "\n")
    try:
        env_file.chmod(0o600)
    except OSError:
        pass
    return str(env_file)


def fmt_dur(sec: int | None) -> str:
    sec = int(sec or 0)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def cmd_activities(days: int, kind: str | None, limit: int) -> None:
    after = int(time.time()) - days * 86400
    rows = get_json("/athlete/activities", {"after": after, "per_page": min(limit, 200)})
    if not isinstance(rows, list):
        die(f"unexpected response: {rows}")
    if kind:
        rows = [r for r in rows if (r.get("type") or "").lower() == kind.lower()
                or (r.get("sport_type") or "").lower() == kind.lower()]
    if not rows:
        print(f"No activities in the last {days} days" + (f" of type {kind}" if kind else "") + ".")
        return
    for r in rows:
        print(
            f"{r.get('start_date_local','?')[:16]}  {r.get('sport_type') or r.get('type','?'):<12} "
            f"{(r.get('name') or '')[:40]:<42} "
            f"{(r.get('distance') or 0)/1000:7.2f} km  {fmt_dur(r.get('moving_time')):>8}  "
            f"HR {r.get('average_heartrate') or '-'}  id {r.get('id')}"
        )
    print(f"\n{len(rows)} activities, {sum((r.get('distance') or 0) for r in rows)/1000:.1f} km total.")


def cmd_activity(aid: str) -> None:
    d = get_json(f"/activities/{aid}")
    keys = ["name", "sport_type", "start_date_local", "distance", "moving_time", "elapsed_time",
            "total_elevation_gain", "average_heartrate", "max_heartrate", "average_watts",
            "weighted_average_watts", "suffer_score", "average_cadence", "calories", "description"]
    for k in keys:
        if k in d and d[k] not in (None, ""):
            print(f"{k:24} {d[k]}")


def cmd_stats() -> None:
    athlete = get_json("/athlete")
    aid = (athlete or {}).get("id")
    if not aid:
        die(f"could not read athlete id: {athlete}")
    s = get_json(f"/athletes/{aid}/stats")
    print(f"athlete {aid}")
    for block in ("recent_run_totals", "recent_ride_totals", "recent_swim_totals", "ytd_run_totals"):
        b = (s or {}).get(block) or {}
        if b:
            print(f"{block:22} {b.get('count',0)} sessions  {b.get('distance',0)/1000:.1f} km  "
                  f"{fmt_dur(b.get('moving_time'))}  elev {b.get('elevation_gain',0)} m")


def main() -> None:
    load_env_file()
    ap = argparse.ArgumentParser(description="Read-only Strava client")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth-url")
    ex = sub.add_parser("exchange")
    ex.add_argument("code")
    sub.add_parser("token")
    sub.add_parser("athlete")
    sub.add_parser("stats")
    ac = sub.add_parser("activities")
    ac.add_argument("--days", type=int, default=28)
    ac.add_argument("--type")
    ac.add_argument("--limit", type=int, default=60)
    on = sub.add_parser("activity")
    on.add_argument("id")
    a = ap.parse_args()

    if a.cmd == "auth-url":
        print("https://www.strava.com/oauth/authorize?" + urllib.parse.urlencode({
            "client_id": env("STRAVA_CLIENT_ID"),
            "redirect_uri": REDIRECT,
            "response_type": "code",
            "approval_prompt": "auto",
            "scope": SCOPE,
        }))
    elif a.cmd == "exchange":
        payload = post_form(TOKEN_URL, {
            "client_id": env("STRAVA_CLIENT_ID"),
            "client_secret": env("STRAVA_CLIENT_SECRET"),
            "code": a.code,
            "grant_type": "authorization_code",
        })
        rt = payload.get("refresh_token")
        if not rt:
            die(f"no refresh_token in response: {payload}")
        where = store_refresh_token(rt)
        print(f"refresh token stored in {where}")
        print(f"athlete: {((payload.get('athlete') or {}).get('firstname'))} "
              f"{((payload.get('athlete') or {}).get('lastname'))}")
    elif a.cmd == "token":
        print(access_token())
    elif a.cmd == "athlete":
        d = get_json("/athlete")
        print(json.dumps({k: d.get(k) for k in
                          ("id", "firstname", "lastname", "city", "country", "weight", "ftp")},
                         indent=2))
    elif a.cmd == "activities":
        cmd_activities(a.days, a.type, a.limit)
    elif a.cmd == "activity":
        cmd_activity(a.id)
    elif a.cmd == "stats":
        cmd_stats()


if __name__ == "__main__":
    main()
