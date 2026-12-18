---
name: mac-files
description: Find files on this Mac and the NAS shares and hand them over.
version: 1.0.0
category: productivity
tags: [macos, files, search, spotlight, mdfind, nas, smb, find, deliver]
related_skills: [macos-disk-usage, apple-photos, obsidian]
---

# mac-files — find a file on this Mac or the NAS

## When to Use

- "Where is …", "find the file …", "which folder has …", a filename or a fragment of one,
  "the invoice from …", "the tax PDF from 2024".
- A file on the NAS: photos, videos, music, old MacBook backups (`/Volumes/...`).
- The user wants the file itself in the webapp / iPhone app.

## What exists on this machine (checked 2026-12-17)

- Macintosh HD (boot), `/Volumes/Data` (local 2 TB data disk, Spotlight-indexed),
  `/Volumes/Back‑ups van MacBook Air van Chris*` (Time Machine snapshots — never search).
- NAS `NAS._smb._tcp.local` (user chris, keychain stored), 13 shares. Mounted at login:
  `video` (5.8 TB / 10 TB), `photo`, `HD Video`. Others: `music`, `home`/`homes`, `Plex`,
  `PlexMediaServer`, `NetBackup`, `Time Machine`, `docker`, `his-app`.
  Details in `references/nas.md`.
- Spotlight (`mdfind`) covers the Mac and `/Volumes/Data`. It does **not** index the NAS
  shares (`mdutil`: indexing disabled on `/Volumes/video`) — NAS search is `find`, shallow.

## Procedure

1. **Pin the query** — name fragment, extension, rough date, folder. Ask only when two
   candidates can't be told apart by name.
2. **Run the script** (stdlib python3, on the Mac):

   ```bash
   python3 ~/.hermes/skills/productivity/mac-files/scripts/find_file.py "<query>" \
       [--ext pdf] [--under ~/Documents] [--nas] [--mount photo] [--depth 2] [--limit 20]
   ```

   - default: Spotlight on the Mac (plus a `find` fallback when few hits) — fast, ~0.2 s
   - `--nas`: also search the **mounted** NAS shares with `find` (depth 2 by default)
   - `--mount photo,music`: mount a share on demand (`open -g smb://…`, keychain, 10–20 s), then search it
   - `--depth N` (NAS depth; TV/movie episodes sit 3–4 levels down on `video` → `--nas --depth 4` costs ~1 s;
     `photo` at depth 3 takes ~10 s and depth 4 times out — keep `photo` at depth 2)
   - `--local-only`, `--nas-only`, `--deep` (forces `find` on the Mac for unindexed spots), `--reveal` (Finder)
3. **Report** the top hits (size, date, path), newest first; local section then NAS section.
   If nothing matched, say where you looked and what you pruned (depth, extension), then
   offer the next step (raise `--depth`, mount the share that should hold it, other spelling).
4. **Deliver** — to show a file in the webapp / iPhone app, put `MEDIA:<absolute path>` on
   its own line in the reply; the gateway turns it into an attachment (images/videos render
   inline, anything else becomes a file card). ~20 MB is the comfortable ceiling.
   - For a big NAS video: **don't attach it** — give the path and offer a clip or thumbnail:
     `qlmanage -t -s 800 -o <outdir> <file>` (writes a `.png` preview), then attach the PNG.
   - Never `--reveal` unless the user is sitting at the Mac.

## Rules

- **Never enumerate a NAS share without `-maxdepth`.** 5.8 TB over SMB makes an unpruned
  `find` look hung. The script caps depth (2) and wall time (25 s per step) and says when
  results are partial.
- **Don't `mdfind -onlyin`** inside a `.photoslibrary`, a Time Machine snapshot volume, or
  `/Volumes/Back‑ups …` — Spotlight can't see in. Use `apple-photos` for Photos.
- **One query, one script run.** Don't chain `find /` and wait; if a share timed out, say so
  and narrow.
- Local results include system paths (`/System`, `/usr`) — ignore them unless the user is
  asking about system files; prefer hits under `~` and `/Volumes/Data`.
- Paths with spaces are normal on the NAS (`HD Video`) — always quote them.
- Extensions: `--ext` takes one or repeated values (`--ext pdf --ext docx` or `--ext pdf,docx`),
  case-insensitive, without the dot.
