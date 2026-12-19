# hermes-skills

Chris's private Hermes Agent skills — the custom ones that encode how the VPS agents work.

One copy of each, kept here so the six profiles stop drifting. Installed per profile as a
**skills tap**; updates are one commit + `hermes skills update`.

## Layout

Category folder / skill folder / `SKILL.md` — the same shape Hermes uses in a profile's
`skills/` directory. A skill may carry `references/`, `scripts/`, `templates/`.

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

## Adding a skill

1. New folder at `category/name/` with a `SKILL.md` (frontmatter: name, description).
2. Commit and push.
3. In each profile that should have it:
   `hermes -p <profile> skills install --force skills-sh/cvanaalst/hermes-skills/<name>`
   (or `hermes -p <profile> skills update` for ones already installed).

   The `skills-sh/` prefix is how Hermes resolves a GitHub-resident skill; the bare
   `cvanaalst/hermes-skills/<name>` form falls back to the same index and works too when
   the entry is fresh. `--force` is needed because the skill-security scanner flags
   `os.environ` reads in our scripts (dump_all_env / python_os_environ /
   agent_config_ref) — our own scripts read their credentials from .env, so the scan
   verdict is expected. Review the finding list before forcing anything else.

Two skills are mirrored here but stay installed locally rather than tap-installed:
`design-taste-frontend` (≈1000 files / 40 MB of assets — per-file API install is
impractical) and `be-tv-price-watch` (skills.sh index entry for this repo is stale;
it is also the one-off slated to be merged into `product-watch`).

## Editing a skill

Edit here, commit, push, then `hermes -p <profile> skills update` in the profiles that use it.
Never edit the copy inside `profiles/<p>/skills/` — it will be overwritten on the next update.
