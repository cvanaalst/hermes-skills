# hermes-skills

Chris's private Hermes Agent skills — the custom ones that encode how the VPS agents work.

One copy of each, kept here so the six profiles stop drifting. Installed per profile as a
**skills tap**; updates are one commit + `hermes skills update`.

## Layout

Flat: `skills/<name>/SKILL.md` — one top-level directory per skill, no category folders
(the tap reader lists only the top-level dirs of `skills/`; a category subfolder is
silently skipped). A skill may carry `references/`, `scripts/`, `templates/`.

| Skill | Used by | What it is |
|---|---|---|
| `note-taking/consolidate-vault` | default (James, cron 08:00) | Merge vault inbox notes into memory/ with a field-level merge |
| `productivity/static-report-publishing` | default | Publish and verify a generated static report |
| `productivity/apple-personal-data` | assistant (Ada) | Apple Calendar + Contacts via the Mac bridge (osascript) |
| `strava-metrics` | coach | Read-only Strava client |
| `weekly-plan` | coach | Write and publish the ISO-week training plan |
| `apple-health-import` | coach | Import Apple Health export, compute trends |
| `health/lab-results-tracking` | coach | Track lab PDFs over time |
| `software-development/file-delivery` | developer (Forge) | Deliver files to Chris via the desktop app |
| `design-taste-frontend` | developer | Front-end taste rules |
| `decode-vin` | research | Decode a VIN (build year, plant, engine) |
| `creative/archify` | research | Architecture diagrams for reports |
| `research/product-buying-research` | research | Buy-decision research with checked prices |
| `research/be-tv-price-watch` | research | Belgian TV price watch (one-off — to be merged into product-watch) |
| `research/qwen4-mlx-watch` | research | Local-model release watch (one-off — same) |
| `travel/trip-planning` | trip-planner (Atlas) | End-to-end trip planning procedure |
| `travel/trip-tracker` | trip-planner (Atlas) | Cross-trip register + weekly Monday review (change diff, price checks only for unbooked items, one-shot deadline/check-in reminders, PDF build + keep-newest-5 rotation) |
| `mac-files` | local Mac Hermes | Find files on the Mac and the NAS shares (Spotlight + find, SMB mounts) — backup copy; installed locally |
| `watchers-recipes` | research | Official `watchers` skill content plus this install's silent `no_agent` cron + report-publish lessons; renamed so the tap install does not collide with `official/devops/watchers` |

## Adding a skill

1. New folder at `skills/<name>/` (flat, no category) with a `SKILL.md` (frontmatter: name, description).
2. Commit and push.
3. In each profile that should have it:
   `hermes -p <profile> skills install --yes --force cvanaalst/hermes-skills/skills/<name>`
   (or `hermes -p <profile> skills update` for ones already installed).

   Use the bare `owner/repo/skills/<name>` path: since Hermes 1.1 the `skills-sh/` prefix
   is refused (skills.sh is a retired source). `--force` is needed because the
   skill-security scanner flags `os.environ` reads and subprocess calls in our scripts
   (python_os_environ, agent_config_ref, python_subprocess) — our own scripts read their
   credentials from .env, so the scan verdict is expected. Review the finding list before
   forcing anything else. Before a `--force` reinstall of a skill that earned local lessons,
   sync the profile copy into this repo first — the reinstall overwrites it.

`watchers-recipes` is the tap-installable copy of the official `watchers` skill with local lessons
added. It is renamed because installing under the name `watchers` resolves to `official/devops/watchers`
and replaces the copy with official stock; a distinct name avoids the collision.

Two skills are mirrored here but stay installed locally rather than tap-installed:
`design-taste-frontend` (≈1000 files / 40 MB of assets — per-file API install is
impractical) and `be-tv-price-watch` (skills.sh index entry for this repo is stale;
it is also the one-off slated to be merged into `product-watch`).

## Editing a skill

Edit here, commit, push, then `hermes -p <profile> skills update` in the profiles that use it.
Never edit the copy inside `profiles/<p>/skills/` — it will be overwritten on the next update.
