# Unblocking `needs_input`: "the branch is committed, but there is no remote to push to"

Symptom: the worker reports R1..Rn implemented, tests passing, commit on a branch in the
workspace repo, then `blocked` (`needs_input`) because `git remote -v` is empty. The workspace
repo is a local git repo created by the worker; nobody ever created a GitHub repo for it.

Supply the remote yourself, push, then deploy/verify — the worker does not need to be
re-dispatched.

## 1. Creating the remote

- **A fine-grained `GITHUB_TOKEN` usually cannot create repos.** `POST /user/repos` returns
  `404` for a token without repository-administration rights (GitHub hides the reason as
  404). Check what the token is first: `GET https://api.github.com/user` with
  `Authorization: Bearer <token>` — a 200 with the user name and rate limit 5000 means the
  token is valid for reads; a 404 on create means only the user's web UI can open the repo.
- **Ask the user to create an empty private repo** (github.com/new — no README, no
  .gitignore, no licence). Hand over the exact settings; do not invent a repo URL.
- **A deploy key gives write access without touching anyone's PAT.** Generate on the VPS:

  ```bash
  ssh-keygen -t ed25519 -f $HERMES_HOME/.ssh/<name>_deploy -N '' -C 'hermes-vps <repo> deploy'
  chmod 600 $HERMES_HOME/.ssh/<name>_deploy
  # append to $HERMES_HOME/.ssh/config:
  # Host github-<name>
  #   HostName github.com
  #   User git
  #   IdentityFile $HERMES_HOME/.ssh/<name>_deploy
  ```

  Print the `.pub` content and have the user add it under **Settings → Deploy keys**, with
  **Allow write access** ticked. GitHub asks for a sudo-mode re-confirmation (passkey /
  authenticator / password) even when they are signed in — that prompt is normal, tell them
  to click through it.

## 2. Push and verify

```bash
cd <workspace>
git remote add origin git@github-<name>:<owner>/<repo>.git   # or set-url if it existed
GIT_SSH_COMMAND="ssh -F $HERMES_HOME/.ssh/config -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" \
  git push -u origin master <work-branch>
GIT_SSH_COMMAND="ssh -F $HERMES_HOME/.ssh/config -o IdentitiesOnly=yes" git ls-remote origin
```

Push the base branch (`master`/`main`) alongside the work branch so the diff on GitHub is
clean, then read the refs back from `ls-remote` — that, not the push output, is proof.

## 3. Close the task with evidence

```bash
hermes kanban comment <id> --author default "Unblocked: remote <owner>/<repo> created with deploy key; master <sha> and <branch> <sha> pushed (ls-remote confirms)."
hermes kanban complete <id> --result "<branch> <sha> pushed; deployed to the Mac; tests N/N; smoke API returns <marker>."
```

`complete` fails without `--result`/`--summary` (`completion blocked: … has no result or
summary evidence`) — a comment is not evidence.

## 4. Deploy the pushed code to the user's machine

When the app also lives on the Mac as a plain folder (no git), the branch push does not
repair the Mac copy:

1. Prefer HTTPS for the clone — `git ls-remote https://github.com/<owner>/<repo>.git` on the
   Mac usually works through the keychain credential helper, while SSH may fail
   `Host key verification failed`.
2. `cp -a <app-dir> <app-dir>.bak-<YYYYMMDD-HHMM>` — keep the backup.
3. Clone the branch into a temp dir; copy only the files that differ from the base branch
   (`git diff --stat master <branch>` names them; web assets untouched stay untouched).
4. Run the project's own tests with the Mac's real data path (e.g. the vault under
   `~/Documents/…`, not the VPS vault path).
5. Smoke-test by starting the app's server from a python heredoc (`subprocess.Popen(...,
   start_new_session=True)`, probe the HTTP API, `os.killpg` in `finally` — `terminal(device="user")`
   rejects `&`). Confirm the new field/behaviour in the JSON response.
6. Tell the user to restart the app through its normal launcher; the launcher may be
   unchanged.
