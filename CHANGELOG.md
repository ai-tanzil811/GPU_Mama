# Changelog

All notable changes to **GPU Mama** are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project uses
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-28

First public release of **GPU Mama** - run notebooks and scripts on Kaggle GPUs/TPUs from your
terminal, with a guided TUI and the complete Kaggle toolbox.

### Added

- **Interactive TUI** (`gpu-mama` with no arguments on a terminal; `gpu-mama tui`):
  - First-run **onboarding wizard** with an animated pixel-art rocket, a guided tour of the workflow,
    an about-the-maker section (from [aitanzil.me](https://aitanzil.me)), live Kaggle credential
    verification, workspace/outputs setup, optional GitHub connection and run defaults.
  - **Ship** tab: searchable notebook/script list, GPU / TPU / CPU selector, internet / private /
    GitHub toggles, advanced options (title, slug, local data upload, dataset / competition / kernel /
    model sources, machine shape, timeout, `--no-run`, requirements.txt) and one-button Push & Run.
  - **Runs** tab: live job list with status, accelerator, kernel version and timestamps; detail pane
    with pipeline log, Kaggle execution log, *Re-fetch outputs*, *Open outputs* and *Kaggle page*.
  - **Toolbox** tab: every catalogued Kaggle operation as a generated form with confirmation prompts
    for destructive actions.
  - **About** and **Guide** tabs: author profile and an in-app how-to.
  - Settings modal, keyboard shortcuts (`Ctrl+R`, `Ctrl+S`, `F1`, `Ctrl+Q`), toast + desktop
    notifications when runs finish.
- **Kaggle Toolbox** (`gpu_mama.ops`, `gpu-mama op --list`, `gpu-mama op <id>`):
  42 operations covering kernels (list, status, logs + follow, output, pull, init, push, topics,
  delete), datasets (list, files, download, upload/update, version, create, metadata, status, topics,
  delete), competitions (list, files, download, submit, submissions, submission, leaderboard,
  submission-download, submission-limits, team-submissions), models (list, get, variations, files,
  versions list/download), search, quota, config (view/set/unset) and a `raw` escape hatch.
  Every op also accepts `--extra "..."` raw arguments.
- **Raw passthrough**: `gpu-mama kaggle <args...>` forwards anything to the official Kaggle CLI
  with the saved credentials.
- **Core pipeline** (`push`, `status`, `fetch`, `logs`, `onboard`): packages a notebook or script,
  optionally commits and pushes it to GitHub, launches it on Kaggle with GPU / TPU / CPU, resumes
  tracking across restarts and downloads outputs when the run finishes.
- **Dataset auto-upload**: `--local-data FOLDER` (TUI: Advanced, web: Advanced) uploads a local folder
  as a Kaggle dataset (or a new version of it), waits for it to be ready, and attaches it to the run.
  A temporary `dataset-metadata.json` is staged only while uploading and the user's own file is
  restored afterwards.
- **requirements.txt handling**: if a `requirements.txt` sits next to the notebook/script or in the
  workspace root, the *uploaded copy* gets a tiny base64-embedded `pip install` cell/header. The
  original file is never modified. Control it with `--requirements` / `--no-requirements` or the
  `install_requirements` setting.
- **Versioned outputs**: each run downloads into `.kaggle-outputs/<kernel>/v<N>/` and mirrors the
  newest version to `.kaggle-outputs/<kernel>/latest/`. The kernel version is parsed from the push
  output (with a previous-version fallback), stored on the job and written to `run-summary.txt`.
- **Kernel logs**: execution logs are saved as `kernel.log` next to the outputs and can be refreshed
  on demand (`gpu-mama logs <job> --kernel-log`, TUI Runs tab).
- **Desktop notifications** (`gpu_mama.notify`): Windows toast, macOS notification, Linux
  `notify-send`, plus a terminal bell when a run completes/fails. Disable with the `notify` setting or
  `GPU_MAMA_NOTIFY=0`.
- **`watch` daemon**: `gpu-mama watch [--interval 20] [--once] [--forever] [--quiet]` polls pending
  runs and fetches outputs as they finish - suitable for cron / Task Scheduler.
- **Model sources** (`--model-sources`, TUI/Web Advanced).
- **`--no-run`**: save a kernel version on Kaggle without running it.
- **`about` command**: author bio from aitanzil.me as text, Markdown or JSON.
- **Web GUI** (`gpu-mama gui`): local browser UI on `127.0.0.1` with the same advanced run options
  (local data folders, model sources, requirements.txt, `--no-run`, notifications/requirements
  defaults in Settings).
- **PyPI packaging**: `pyproject.toml` (hatchling), `LICENSE` (MIT), `CHANGELOG.md`, `examples/`,
  GitHub Actions publish workflow (Trusted Publishing + token fallback), `twine check`-clean sdist and
  wheel for both the `gpu-mama` and `gpumama` console scripts.
- **Single-file zipapp** (`build_zipapp.py` -> `release/gpu-mama.pyz` + `release/GpuMama.cmd`).
- **Tests**: offline pytest suite for the toolbox catalog, dataset upload staging, requirements
  injection, versioned outputs, kernel logs, CLI, GUI parity and a headless Textual TUI walkthrough,
  plus an end-to-end smoke test.

### Configuration

- Kaggle credentials in `~/.kaggle/kaggle.json` (standard Kaggle CLI location).
- Settings in `~/.gpu-mama/config.json`; job history in `<workspace>/.gpu-mama/jobs.json`.
- Environment overrides use the `GPU_MAMA_*` prefix (`GPU_MAMA_HOME`, `GPU_MAMA_KAGGLE_JSON`,
  `GPU_MAMA_KAGGLE_EXE`, `GPU_MAMA_GITHUB_BASE`, `GPU_MAMA_NOTIFY`, `GPU_MAMA_POLL_INTERVAL`,
  `GPU_MAMA_DATASET_WAIT`, `GPU_MAMA_DATASET_POLL`).
- Tokens are scrubbed from logs and never written to `.git/config`.
- GitHub push excludes cover `dataset-metadata.json` staged during dataset uploads.

### Fixed during development

- Programmatic tab switches in the TUI (after Push & Run, F1 Guide) move focus into the newly
  visible pane so Textual no longer snaps back to the old tab.
- The zipapp builder is not named `build.py`, so it cannot shadow the installed `build` package for
  `python -m build`; zipapp output lives in `release/`, keeping `dist/` for PyPI artifacts only.
- The smoke test uses a portable fake `kaggle` executable and cleanup that works on Python 3.9+.
