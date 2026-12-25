---
name: qwen4-mlx-watch
description: "Qwen4 MLX watch: daily silent check for smaller builds."
version: 1.0.0
author: Hermes Agent (research profile)
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [MLX, Qwen, ModelReleases, Cron, Alerts]
    related_skills: [product-price-monitor]
---

# Qwen4 MLX Watch

The live, silent monitor for "is there a smaller MLX build of Qwen4 yet?" — the concrete instance of the `no_agent` watchdog in the `product-price-monitor` skill (its `templates/watchdog_script.py` and `references/model-registry-apis.md` cover the generic machinery). Load this skill when Chris asks anything about smaller Qwen4 builds, or when the watch needs changing.

## When to Use

- "Any smaller Qwen4 / MLX build yet?", "is the 27B out?"
- Changing the thresholds, cadence, or delivery target of the daily watch.
- The watch needs re-baselining, or its log shows failed scans.
- Any new Qwen4 open-weight release where an MLX quant is expected.

## Live job — STOPPED 2026-12-25

Retired at Chris's request on 2026-12-25 ("close this - no new actions required"). No cron job
with id `027a647a916f` exists in the research profile any more and none was found on 2026-12-25;
the watch is closed. The details below describe the job as it was configured while it ran and are
kept for reference only — do not recreate it without an explicit request.

| Thing | Value while active |
|---|---|
| Job id | `027a647a916f` — "Qwen4 MLX — smaller build watch" (removed) |
| Schedule | daily 07:00 Europe/Brussels, `no_agent`, script stdout only |
| Delivery | **Telegram** (desktop/CLI sessions cannot receive live pushes; `deliver="origin"` silently becomes local history) |
| Script | `profiles/research/scripts/qwen4_mlx_watch.py` (job field = bare filename `qwen4_mlx_watch.py`) |
| State | `profiles/research/cache/qwen4_mlx_state.json` |
| Log | `profiles/research/cache/qwen4_mlx_watch.log` |

Silence is the normal output. Empty stdout sends nothing; the log line `no new smaller build (N repos, M tags)` is the proof it ran.

## Baseline, 2026-12-04

Only open-weight Qwen4 size is **Qwen4-35B-A3B** (Apache 2.0, 1M ctx, natively multimodal). 27B is unannounced; every HF `Qwen4-27B` repo so far is a namespace squat with zero bytes.

| Build | Size (repo total, 2026-12-04) |
|---|---|
| VisualInference/Qwen4-35B-A3B-MLX-3bit-32GB | 22.4 GB (third-party, unvetted) |
| mlx-community/Qwen4-35B-A3B-3bit-text | 24.35 GB |
| mlx-community/Qwen4-35B-A3B-3bit | 25.2 GB (vision, ~26 GB peak M3 Ultra) |
| mlx-community/Qwen4-35B-A3B-4bit-text | 31.29 GB |
| mlx-community/Qwen4-35B-A3B-4bit | 32.18 GB |
| ollama qwen4:35b-a3b-nvfp4 | 36 GB — smallest Ollama tag, what Chris started from |

## Alert rules in the script

- **R1** new MLX repo whose name contains `qwen4-35b` and totals 8–24 GB (a smaller quant of the same model). The name anchor matters: an unanchored size rule fires on unrelated tiny `qwen4b`/`qwen-4b` fine-tunes that HF's fuzzy search returns.
- **R2** any MLX (or official `Qwen/`) repo named `Qwen4-<n>B` with n < 34 **and** >0.5 GB of real weights — placeholder squats are ignored by the size floor.
- **R3** a new Ollama tag marked `MLX` under 36 GB.

Thresholds live at the top of the script: `SIZE_FLOOR_GB=24.0`, `PARAM_FLOOR_B=34.0`, `OLLAMA_MAX_GB=36.0`.

## Answering "anything smaller yet?" on demand

1. Run `python3 profiles/research/scripts/qwen4_mlx_watch.py` from the profile dir — silent means nothing new since the state file was seeded.
2. For a live inventory, query HF directly rather than trusting the state: `?filter=mlx&search=Qwen4` plus `?author=Qwen&search=Qwen4`, then `?blobs=true` per candidate for the byte total.
3. Report **repo total bytes** and say so; vendor "peak memory" figures (mlx-community publishes them) are a different number. Distinguish `-text` builds (no vision, no MTP head, ~1 GB smaller) from the vision builds — that difference decides whether it fits a 32 GB Mac.

## Maintenance

- After a deliberate re-baseline (e.g. a new smaller build is now the accepted floor), delete the state file and run the script with `--init`; otherwise old ids stay known and the new floor never fires.
- Never test alert formatting by lowering the real floor against live data: the mock run writes fake ids into the state file. Test with a monkeypatched `fetch` returning synthetic repos, then `rm` the state and `--init` again.
- HF rate-limits bursts (429 + `Retry-After`, observed ~170 s after a few hundred requests). The script backs off and only speaks after 3 consecutive failed scans — a silent failure that never speaks is the failure mode to check for in the log.
- Ollama labels `qwen4:35b-a3b-nvfp4` as MLX even though nvfp4 is an NVIDIA format name; match the `MLX` badge, not the format string.

## Verification

- [ ] `cronjob list` shows the job active, deliver=telegram, next run tomorrow 07:00.
- [ ] Bare script run exits 0 with empty stdout and appends a log line.
- [ ] State file has ~200 known HF repos and the 7 current Ollama tags.
