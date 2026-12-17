# Delivering a report from the container to the user's Mac

Applies to every artifact this agent writes under `/opt/data`: the user works on macOS, the agent
runs in Docker, and the two are separated by a bind mount plus a permission wall. Get this wrong
and the user is told to open a path they cannot reach.

## 1. The permission wall (read first)

Profile directories are `0700` and owned by the container's uid (e.g. `10000 hermes`). The bind
mount carries the same inode onto the host, so `/docker/<stack>/data/profiles/...` is **not
readable by the host login account** — only root. Consequences:

- Never tell the user to browse, SFTP or `http.server` the container path directly and expect it to work.
- Publish a readable copy first, on the host:

```bash
sudo mkdir -p /srv/tv-reports
sudo cp "$SRC/report-latest.html" /srv/tv-reports/
sudo chown -R "$USER" /srv/tv-reports
```

- Keep the copy fresh with a host cron a little after the container job (e.g. `30 12 * * 0`), or the
  user quietly reads last week's file. Copy + chown in the same command line.

## 2. Finding the host-side path

Read it, don't remember it. From inside the container:

```bash
awk '$5=="/opt/data"{print $4}' /proc/self/mountinfo
```

The container hostname is a random id and changes on rebuild; anything durable must be derived from
mountinfo at run time, not pasted from an earlier session.

## 3. macOS reality check

Finder's **Connect to Server** (⌘K) supports SMB, AFP, NFS, FTP (read-only) and WebDAV. It does
**not** mount SFTP. So "I want the folder in Finder like my NAS" has exactly two shapes: put a
share on the server, or use a mount app that speaks SFTP.

## 4. Route A — Cyberduck over SFTP (one-off downloads)

The user may already have Cyberduck. Steps: Open Connection (⌘O) → protocol **SFTP** → server =
the Docker host (not the container IP) → port 22 → their SSH user → password or "Use Public Key".
Then ⌘⇧G to the published folder, drag the file to the Desktop, double-click.

Certificate of failure to expect: `Permission denied` on the container path — that is the 0700 wall
from §1, not a bad password. Bookmark with ⌘⇧B once it works.

## 5. Route B — Mountain Duck (SFTP as a Finder volume, no server change)

Same vendor as Cyberduck. Version 5 mounts through the macOS **File Provider API**, so it appears in
the Finder sidebar like iCloud Drive rather than as a network volume, and installs no kernel
extension. Licensed per seat as a one-time purchase (roughly $49 / €49) with a trial, and the vendor
advertises ~30% off for existing Cyberduck registration keys. It reads `~/.ssh/config` and keys, so
an existing Cyberduck bookmark translates directly.

Pick this when the user wants Finder integration and should not have to touch the server.

## 6. Route C — SMB share (the actual NAS experience)

On the host:

```bash
sudo apt install -y samba
sudo tee -a /etc/samba/smb.conf >/dev/null <<'EOF'

[tv-reports]
   path = /srv/tv-reports
   browseable = yes
   read only = yes
   valid users = youruser
EOF
sudo smbpasswd -a youruser
sudo systemctl restart smbd
```

Mac: ⌘K → `smb://<host-ip>/tv-reports`, save the password to Keychain, then add the mounted volume
under System Settings → General → Login Items so it reconnects at login. This is the closest match to
an existing NAS mount and needs no third-party app.

## 7. Route D — WebDAV via rclone (free, Finder-native, no Samba config)

```bash
sudo apt install -y rclone
rclone serve webdav /srv/tv-reports --addr 0.0.0.0:8081 \
  --user tv --pass "<secret>" --read-only
```

Mac: ⌘K → `http://<host-ip>:8081`. Wrap the command in a systemd unit with `Restart=always` so it
survives reboots. Fewer moving parts than Samba when all that is needed is one read-only folder.

## 8. Avoid — sshfs / macFUSE

Free, but on Apple Silicon it is a kernel extension: installing it means booting into Recovery and
lowering startup security. macFUSE's FSKit backend on macOS 26 removes that for some filesystems,
but SSHFS support there is still settling. Not worth it for a folder read once a week.

## 9. Security defaults for any of routes C/D

Read-only, authenticated, and bound to the LAN interface or firewalled. Never publish `0.0.0.0` on a
host with a public IP just so a report can be downloaded.

## 10. One-liners worth keeping

```bash
docker cp <container>:/opt/data/profiles/research/reports/tv-price-watch/report-latest.html ~/Desktop/
scp you@host:/srv/tv-reports/report-latest.html ~/Desktop/
ssh you@host "sudo cat $SRC/report-latest.html" > ~/Desktop/report.html
```

Answer the question the user asked ("can I see it in Finder") with the two or three routes that fit
their client, then one sentence on cost or server work needed. Do not dump all ten sections at them.
