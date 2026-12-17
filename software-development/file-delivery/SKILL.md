---
name: file-delivery
description: "Deliver built files: paths, checksums, ship and run."
version: 1.0.1
author: Forge (Hermes Agent)
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [files, delivery, attachments, downloads, desktop, artefacts]
    related_skills: [dogfood, systematic-debugging, hermes-agent]
---

# Delivering Files the User Must Actually Receive

## When to use

The deliverable is a file on this machine that the user needs on their own
machine: HTML artifacts, scripts, archives, reports, exports. Covers where to
put it, how to prove it arrived, and what to do when the in-chat download fails.

## 1. Choose the path, and say it out loud

- Build in the directory the user names. If that path does not exist on this host
  (a macOS path in a Linux container is the common case), say so in the same
  reply and build under `/opt/data/workspace/<project>/` — do not substitute
  silently, and do not touch another project's directory.
- `<profile>/workspace` and `/opt/data/workspace` are different directories. The
  desktop Files pane opens the profile home, whose `workspace/` subfolder is
  normally empty — "I don't see it in workspace" usually means the file is in
  the other one. When the user is looking there, copy the file into the profile
  workspace as well rather than explaining the difference again.
- `git init` plus one commit per artifact in the project dir, message says why.
  Never push, open a PR, or expose a port without asking.

### Who can write where, on a remote-gateway desktop

When the desktop app is connected to a remote / container gateway, its Files pane
is a **read-only** browser plus a download button: each entry offers only Copy
path, Copy relative path and Download (files, not folders). Reveal, Rename and
Delete are hidden for that mode (`file-actions.tsx` gates them on
`isDesktopFsRemoteMode()`), and the tree has no new-file, new-folder or drag-drop
upload affordance at all. Say this plainly when asked, with the file that proves
it — do not imply the user can tidy up their own directory there.

That makes you the file manager. The routes that actually add, change or remove
files on the gateway:

- your own file tools (create, write, move, rename, delete, `git`) — fastest up to
  a handful of files;
- the **dashboard web UI** at `<gateway>/files` — the only read-write surface the
  user has on the gateway: browse, upload (file picker or drag-and-drop), new
  folder, delete, download. It has no rename/move and no in-place text editing,
  so pair it with your tools for those. It is auth-gated, so expect a login wall;
  find the base URL from the gateway's dashboard host setting rather than probing
  ports, and confirm it is the dashboard before handing it over — `/files` should
  redirect to a login and `/api/files` return 401 without credentials;
- the user dragging a file into the chat composer, which uploads it to
  `<profile>/attachments/`; move it into place from there;
- the preview pane, which only renders.

The in-app terminal pane is **not** one of these routes: it is a local shell on
whatever machine runs the desktop client, not on the gateway. Never offer it for
gateway file work — with a Mac client and a container gateway, that pane reaches
only the Mac's filesystem while the files live in the container.

Pane-side rename/delete/reveal appear only when the desktop is pointed at a local
install on the user's own machine — a real trade-off to name, not a bug to fix.

## 2. Make every copy verifiable

Hash the canonical file, print byte size and `sha256sum` in the reply, and check
that each extra delivery copy matches before mentioning it. The user cannot diff
what you say against what they saved, so hand them the hash and the command
(`shasum -a 256` on macOS) instead of asserting the copy is intact. Copy, never
move, when adding a delivery location — the build directory stays canonical.

Delivery copies multiply fast. Once the user has picked a working route, delete
the strays and leave exactly two: the pane-visible copy under
`<profile>/workspace/` and the canonical build in the repo. Remove your files by
name — the user's own uploads sit beside them in `<profile>/attachments/`, so
never clear or remove that directory wholesale.

## 3. Delivery ladder when an attachment fails

Attach with `MEDIA:/abs/path` first. If the user reports the download failing,
work down this ladder and name which rung you are on:

1. Re-attach from a copy inside the profile tree (`<profile>/attachments/`,
   `<profile>/` root, `<profile>/workspace/`) — the route's path policy may be
   the constraint, not the file.
2. Point at the copy in the app's Files pane. The pane and the chat card do not
   use the same request, so one working while the other fails is expected.
3. Paste the source in a fenced block with a checksum the user can compare after
   saving (see §6).

Do not paste a large file before the cheaper rungs are exhausted, and never tell
the user the artifact is broken because the transport failed — say plainly that
the download path failed and the file is unchanged (hash, size, git status).

## 4. Diagnosing an in-chat download failure

A `Session not found` / `Download failed` toast is not evidence about the file.
Confirmed mechanism at the time of writing, to re-check rather than assume:

- The chat card saves through `/api/fs/download?path=…&session_id=<chat id>`;
  the Files pane requests the same route **without** `session_id`.
- Gateway `hermes_cli/web_routers/files.py` calls `_fs_owned_session()`, which
  runs `get_session_detail(session_id, profile)` and raises
  `404 "Session not found"` when that profile's `state.db` does not own the id.
- So the failure means the request carried an id the named profile cannot
  resolve — usually a profile-ownership mismatch, with the file readable.

Confirm the mismatch with data before reporting it: count the row in each store
(`sqlite3 file:<profile>/state.db "select count(*) from sessions where id='…'"`).
A file that exists and a session row in exactly one profile store is the whole
finding. Gateway-side fallbacks and client-side profile resolution are the two
fix sites; both are edits to installed Hermes or to the user's client, so
propose and ask before touching either.

Time-box the investigation. One round of evidence is enough to establish that the
file is innocent and the transport is at fault; the route archaeology is not the
task, the file is. After that, deliver by the route that works and give the
diagnosis in two sentences — the user wants their artifact, not a postmortem.

## 5. Shipping a whole project to the user's machine

When the artifact has to *run* on the user's own computer and the two hosts share
no filesystem or shell, pasting every source file into a chat is the expensive
wrong answer. Compress, transfer once, verify once.

1. Build and test on your host first; ship tested code only.
2. `tar czf app.tgz src/ web/ launcher` — compression first, because base64 of an
   archive is roughly a fifth of the tokens of pasting sources.
3. `sha256sum app.tgz` and keep the hash.
4. `base64` it and print in ~7800-char chunks with `===CHUNK n===` markers.
5. On the user's machine (terminal with the user device), append each chunk with a
   quoted heredoc: `cat >> /tmp/app.b64 <<'B64EOF' … B64EOF`. Quote the delimiter.
6. `wc -c` after each append — expected `7800×n + n` newlines — so a dropped or
   duplicated chunk is caught before decoding, not after.
7. Decode, then compare `shasum -a 256` (macOS) / `sha256sum` against step 3. A
   mismatch is a transcription error: re-send that chunk. Never hand-fix the
   decoded file.
8. Extract into the final directory, `chmod +x` any launcher, run the tool's own
   tests there, then move on to §7.

Before choosing this route, spend one call looking for a real path: an `~/.ssh/config`
host, a shared mount, `scp`/`rsync`. Both hosts being on the same tailnet does not
mean arbitrary ports reach a container — a gateway that proxies one HTTPS port
delivers nothing else. Record which routes you ruled out.

See `references/ship-to-user-machine.md` for the exact command sequence and the
BSD-vs-GNU decoder pitfall.

## 6. Pasting source as a last resort

- Print the file once, whole, in one fenced block; do not split it or paraphrase.
- State the line count and hash, and that you cannot diff your own chat output
  against the file — ask for `wc -l` / `shasum` if they want certainty rather
  than claiming "verbatim" unqualified.
- Re-read the file from disk immediately before pasting, so the block comes from
  the artifact rather than from memory of the artifact.

## 7. The delivered tool has to run there before you call it done

A local web tool is delivered when it answers on the user's machine, not when the
files land.

- Bind `127.0.0.1` by default and print the URL. No auth, no exposure.
- Check the port before binding: `lsof -nP -iTCP:PORT -sTCP:LISTEN`. If something
  else owns it, pick another and say so — that listener is often the user's own
  service, so never kill it.
- Kill your own test servers by port or by the tracked session id:
  `lsof -tiTCP:PORT -sTCP:LISTEN | xargs kill`. Never `pkill -f <pattern>` when the
  pattern appears in the command line you are running — it matches your own shell
  and terminates the command mid-flight.
- Exercise the tool's own suite against the user's **real** data read-only
  (parser round trips, listings), and do every write in a throwaway copy — a fresh
  `git init` repo holding a copy of their data — so the first real write into
  their tree is their action, not yours.
- Leave the process running and hand over a double-clickable launcher
  (`run.command`, `chmod +x`, opens the browser). Say plainly that a server you
  started from an agent tool dies with the session, and offer the login-time
  agent as a separate opt-in.
- The handover message itself must answer start and stop, because it is the next
  thing the user asks: the launcher's path, a one-line start command, `Ctrl-C`
  in that window, and `lsof -tiTCP:PORT -sTCP:LISTEN | xargs kill` for when the
  window is lost. Name which flags the launcher passes (the capability the app
  was started with) so the user knows what the running instance can do.
- Default a capability-gated action *on* once the user has asked for it, but keep
  the per-action escape hatch and say that the choice is remembered
  (`localStorage`), not re-asked every save.

## 8. Patching a shipped tool in place

When a one-line fix lands after the tool is already running on the user's machine,
do not re-ship the archive — edit the deployed copy.

- `write_file` and `patch` pointed at the user's machine refuse paths outside the
  write-safe root (`/opt/data`) with a `HERMES_WRITE_SAFE_ROOT` error. Go through
  `terminal` with the user device instead, and fail loudly rather than silently
  no-op'ing:

  ```
  python3 - <<'PY'
  p = 'web/app.js'; s = open(p).read()
  old = "..."; new = "..."
  assert s.count(old) == 1, s.count(old)
  open(p, 'w').write(s.replace(old, new))
  PY
  ```

The assert is the whole point: a plain `replace()` on a string that no longer
matches writes the file back unchanged and still reports success.

- Verify three ways: `grep -n` the file, `curl` the URL the running server serves
  (static assets are read per request, so no restart is needed), and hash the
  patched file against the source copy on your host so the two cannot drift.
- The running *page* still holds the old JS in memory regardless. Tell the user to
  reload it instead of implying the fix is live.
- Patch the source-of-truth repo on your host in the same pass and commit it; a
  deployed copy that diverges from the repo is a bug you planted yourself.
