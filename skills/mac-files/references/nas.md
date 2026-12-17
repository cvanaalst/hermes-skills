# NAS reference (mac-files)

Host: `NAS._smb._tcp.local` — SMB 3.1.1, user `chris`, credentials in the login keychain.

## Shares (`smbutil view -N //chris@NAS._smb._tcp.local`)

| Share | Note | Mount point |
|---|---|---|
| video | default shared folder, 10 TB, 5.8 TB used, Spotlight **disabled** | /Volumes/video |
| photo | default shared folder (photos; "Volvo P1800", "Digitale_fotos", …) | /Volumes/photo |
| HD Video | movies | /Volumes/HD Video |
| music | default shared folder | on demand |
| home / homes | home directory of chris | on demand |
| Plex, PlexMediaServer | Plex metadata / media | on demand |
| NetBackup | default shared folder | on demand |
| Time Machine | Apple Time Machine backup — never search | — |
| docker, his-app | service shares | on demand |

## Mount a share (no password prompt — keychain)

```bash
open -g "smb://NAS._smb._tcp.local/<share>"      # spaces in the name → %20
# e.g. open -g "smb://NAS._smb._tcp.local/HD%20Video"
```

Wait until it appears in `ls /Volumes`, or just use the script: `find_file.py <query> --nas --mount photo`.

## Unmount (only if asked; Finder re-mounts on demand)

```bash
umount "/Volumes/<share>"      # or: diskutil unmount "/Volumes/<share>"
```

## What not to do

- Never run an unbounded `find /Volumes/<share>` — 5.8 TB over SMB. Always `-maxdepth` (2–4).
- Never search `/Volumes/.timemachine/...` or `/Volumes/Back‑ups van MacBook Air van Chris*`.
- Spotlight does not index the NAS shares; `mdfind -onlyin /Volumes/video` returns nothing.
