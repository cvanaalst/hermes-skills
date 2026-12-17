# Ship-and-run: exact commands

For §5/§7 of the skill: the tool must run on the user's computer, your host and
theirs share no filesystem, and both have a shell.

## On your host

```
cd <project> && tar czf /tmp/app.tgz src web run.command README
sha256sum /tmp/app.tgz            # keep this hash
base64 /tmp/app.tgz | tr -d '\n' > /tmp/app.b64
wc -c /tmp/app.b64                # expect ~4/3 of the archive size
python3 - <<'PY'
d = open('/tmp/app.b64').read()
n = 7800
for i in range(0, len(d), n):
    print('===CHUNK%d===' % (i // n + 1))
    print(d[i:i + n])
PY
```

## On the user's machine (terminal with the user device)

```
mkdir -p ~/app && cat >> /tmp/app.b64 <<'B64EOF'
<chunk>
B64EOF
wc -c /tmp/app.b64                # 7800×n + n newlines after chunk n
```

Repeat per chunk, checking the count each time. Then:

```
base64 -d -i /tmp/app.b64 -o /tmp/app.tgz        # BSD/macOS syntax
base64 -d /tmp/app.b64 > /tmp/app.tgz            # GNU/Linux syntax
shasum -a 256 /tmp/app.tgz                       # must equal the hash above
cd ~/app && tar xzf /tmp/app.tgz && chmod +x run.command
```

## Pitfalls

- The decoder flags differ: `-i <in> -o <out>` is macOS/BSD; GNU takes a positional
  file plus a redirect. Try the BSD form first on a Mac and fall back.
- Verify the archive hash *before* extracting. An extracted-but-corrupt tree looks
  like a code bug and sends you debugging the wrong layer.
- Four medium commands beat one huge one: keep each heredoc around 8 KB of base64
  and confirm `wc -c` after each append.
- Quote the heredoc delimiter (`<<'B64EOF'`) so the shell never expands anything
  inside the payload.
- Remove the `.b64` and the archive from `/tmp` on their machine once extracted
  and verified.

## Then run it

Start on localhost, check the port first, verify with a real request
(`curl -s http://127.0.0.1:<port>/api/state`), run the tool's test suite against
their real data read-only, and only then say it is live — with the URL and the
launcher path.