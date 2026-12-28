# GPU Mama

**Turn your terminal into a launch pad for Kaggle.** Write code in any IDE, pick a file in the
guided terminal UI, press one button, and your notebook or script runs on Kaggle's **GPU / TPU / CPU**
servers. Close your laptop (or switch off your PC) - the run keeps going on Kaggle, and the outputs
come home automatically next time you open GPU Mama.

[![PyPI version](https://img.shields.io/pypi/v/gpu-mama.svg)](https://pypi.org/project/gpu-mama/)
[![Python versions](https://img.shields.io/pypi/pyversions/gpu-mama.svg)](https://pypi.org/project/gpu-mama/)
[![License: MIT](https://img.shields.io/badge/license-MIT-6366f1.svg)](LICENSE)
[![Downloads](https://img.shields.io/pypi/dm/gpu-mama.svg)](https://pypi.org/project/gpu-mama/)

```text
▄▀▀▀▄ █▀▀▀▄ █   █       █▄ ▄█ ▄▀▀▀▄ █▄ ▄█ ▄▀▀▀▄
█ ▄▄▄ █▄▄▄▀ █   █       █ ▀ █ █▄▄▄█ █ ▀ █ █▄▄▄█
█   █ █     █   █       █   █ █   █ █   █ █   █
 ▀▀▀  ▀      ▀▀▀        ▀   ▀ ▀   ▀ ▀   ▀ ▀   ▀
```

Made by [Ashraful Islam Tanzil](https://aitanzil.me) - AI/ML pipelines and full-stack software.

---

## Why GPU Mama?

- **One-command workflow** - `gpu-mama push train.py --accelerator gpu --wait` (or press
  *Push & Run* in the TUI). Packaging, metadata, GitHub push, Kaggle launch, polling and output
  download are all handled.
- **A TUI that onboards you** - first launch opens a guided wizard with an animated pixel-art rocket:
  a tour of how it works, a short bio of the maker, live Kaggle credential verification, workspace
  and outputs setup, optional GitHub, defaults, then launch.
- **The whole Kaggle API, not just kernels** - 42 toolbox operations for kernels, datasets,
  competitions, models, search, quota and config, plus a raw `kaggle` passthrough. Anything another
  Kaggle extension can do, you can do here from the terminal.
- **Outputs come home** - versioned folders `.kaggle-outputs/<kernel>/v<N>/` (with a `latest/`
  mirror), `kernel.log`, and `run-summary.txt`. Re-open the app later and pending runs resume
  tracking automatically.
- **Data + requirements handled** - upload local data folders as Kaggle datasets and attach them to
  a run; `requirements.txt` is pip-installed inside the run without touching your original file.
- **Stay in your IDE** - VS Code, PyCharm, Jupyter, Cursor, Neovim... GPU Mama runs in a terminal
  beside it and never asks you to copy code into a web editor.
- **Yours alone** - credentials live in `~/.kaggle/kaggle.json`, settings in `~/.gpu-mama/`, run
  history in `<workspace>/.gpu-mama/`. Tokens are scrubbed from logs and never written to
  `.git/config`.

## Install

Requires **Python 3.9+** and the official Kaggle CLI (installed automatically as a dependency).

```bash
pip install gpu-mama
```

or with [pipx](https://pipx.pypa.io/) for an isolated CLI install:

```bash
pipx install gpu-mama
```

Upgrade later with `pip install -U gpu-mama`. From a checkout:

```bash
pip install .
# development (editable + test tools)
pip install -e ".[dev]"
```

Two console scripts are installed: `gpu-mama` and the shorter `gpumama`.

### Standalone installer (no terminal, no Python install)

If you can't (or don't want to) use `pip`, download the installer from the
**Releases** page and run it:

- **Windows** — `GPU-Mama-Setup-<version>.exe` — a standard installer wizard (no
  admin rights needed). It installs per-user to `%LOCALAPPDATA%\Programs\GPU Mama`,
  adds a **Start Menu** shortcut (plus optional Desktop shortcut) and an
  **Uninstall** entry in *Settings → Apps*.
- **macOS** — `GPU-Mama-<version>.dmg` — open it and drag **GPU Mama** to
  *Applications*, then double-click it. (The app is unsigned; the first launch
  needs right-click → **Open** or *System Settings → Privacy & Security → Open Anyway*.)

On first launch the app opens its local web UI in your default browser at
`127.0.0.1:8765` (you can still run `gpu-mama tui` / `gpu-mama onboard` in a
terminal if you prefer). The onboarding wizard walks you through entering your
Kaggle API key, picking a workspace and setting defaults — all through software,
never the terminal.

Build the installers yourself from a checkout:

```bash
# Windows -> release/GPU-Mama-Setup-<version>.exe   (run on Windows)
#   auto-downloads portable NSIS into .build-tools/ if you don't have it installed
python build_exe.py

# macOS   -> release/GPU-Mama-<version>.dmg          (run on macOS; uses hdiutil)
python build_exe.py
```

Publishing a GitHub Release also runs `.github/workflows/installers.yml`, which
builds both installers on `windows-latest` / `macos-latest` and attaches them to
the release assets.

The zipapp (`release/gpu-mama.pyz` + `release/GpuMama.cmd`) is still built for
machines that already have Python 3.9+.

## Quick start

1. **Get a Kaggle API token** - go to [kaggle.com/settings](https://www.kaggle.com/settings) -> **API**
   -> **Create New Token**. A `kaggle.json` file downloads with your `username` and `key`.
2. **Launch the TUI** in a terminal (Windows Terminal, iTerm2, GNOME Terminal, VS Code terminal...):

   ```bash
   gpu-mama
   ```

3. **Follow the onboarding wizard** (first run only):
   *Welcome & tour* -> *Kaggle credentials* (verified live) -> *Workspace & outputs* ->
   *GitHub (optional)* -> *Defaults*. It finishes on the main dashboard with five tabs:

   | Tab | What it does |
   | --- | --- |
   | **Ship** | Pick an `.ipynb` / `.py` from your workspace, choose GPU / TPU / CPU, flip internet / private / GitHub / requirements switches, expand **Advanced** for local data, sources, machine shape, timeout or `--no-run`, then press **Push & Run on Kaggle**. |
   | **Runs** | Live status of every run, pipeline log, Kaggle execution log (refresh on demand), *Re-fetch outputs*, *Open outputs* and *Kaggle page*. |
   | **Toolbox** | Every other Kaggle operation as a form - kernels, datasets, competitions, models, search, quota, config and raw commands. Destructive actions ask for confirmation. |
   | **About** | A little about the author, from [aitanzil.me](https://aitanzil.me). |
   | **Guide** | The in-app how-to. |

4. **Workflow**: edit your file in your IDE -> save -> in GPU Mama press **Push & Run** -> close
   the terminal if you like. When you come back, finished runs are fetched (or press *Re-fetch
   outputs*) and saved under `.kaggle-outputs/`.

Keyboard shortcuts: `Ctrl+R` refresh files and runs, `Ctrl+S` Settings, `F1` Guide, `Ctrl+Q` quit,
`Ctrl+Enter` run the selected Toolbox operation.

Prefer a browser UI? `gpu-mama gui` opens the local web app on `127.0.0.1` with the same advanced
run options.

## CLI in 30 seconds

Everything the TUI does is also a scriptable command:

```bash
# one-time setup (scriptable; the TUI wizard is the friendlier option)
gpu-mama onboard --username you --key ... --workspace . --accelerator gpu

# run a Python script or notebook on a Kaggle GPU and wait for the outputs
gpu-mama push train.py --accelerator gpu --wait

# attach datasets, competitions, other kernels or models
gpu-mama push train.py --datasets owner/dataset --competitions titanic \
    --kernel-sources owner/kernel --model-sources owner/model/framework/variation

# upload a local data folder as a dataset and attach it automatically
gpu-mama push train.py --local-data data/train

# requirements.txt next to the file (or in the workspace root) is installed automatically
gpu-mama push train.py --no-requirements   # opt out for this run

# save a kernel version without running it
gpu-mama push train.py --no-run

# check on runs / fetch finished outputs / follow logs
gpu-mama status
gpu-mama fetch
gpu-mama watch --interval 30         # poll until active runs finish, then exit (cron-friendly)
gpu-mama logs <job-id>
gpu-mama logs <job-id> --kernel-log  # fetch the Kaggle execution log

# about the author
gpu-mama about
```

`push` prints the job id immediately and returns; use `--wait` to block until the kernel finishes and
its outputs are downloaded (add `--json` for machine-readable output, `--wait-timeout SECONDS` to
stop waiting while the run keeps going on Kaggle).

### Example outputs

```
$ gpu-mama push examples/train_mnist.py --accelerator gpu --wait
Queued job j20261228-101500-a1b2 for examples/train_mnist.py (gpu, internet=True, private=True)
[10:15:02] packaging
[10:15:05] launching
[10:15:12] running (queued)
[10:15:32] running (running)
[10:29:40] fetching
[10:29:52] complete
Final status: complete
Kernel: https://www.kaggle.com/code/you/train-mnist (version 1)
Outputs: /path/to/project/.kaggle-outputs/train-mnist/v1
Latest:  /path/to/project/.kaggle-outputs/train-mnist/latest
```

Outputs folder layout:

```text
.kaggle-outputs/
  train-mnist/
    v1/                  # files returned by Kaggle for version 1
      model.pt
      kernel.log         # Kaggle execution log (best effort)
      run-summary.txt    # kernel, version, URL, status, files, datasets, requirements
    v2/
    latest/              # mirror of the newest fetched version
```

## The Toolbox: every Kaggle feature

The official Kaggle CLI has many corners. GPU Mama wraps them in a declarative catalog (the same
catalog drives the TUI forms and the CLI):

```bash
gpu-mama op --list                      # 42 operations, grouped by category
gpu-mama op kernels.logs --help         # options for one operation
gpu-mama op kernels.logs --kernel you/train-mnist --follow
gpu-mama op datasets.files --dataset owner/dataset
gpu-mama op competitions.leaderboard --competition titanic --show
gpu-mama op competitions.submit --competition titanic --file submission.csv --message "baseline"
gpu-mama op models.list --search llama
gpu-mama op quota
gpu-mama op search --query "time series" --type dataset,notebook
gpu-mama op config.view

# raw passthrough to the official CLI with your saved credentials
gpu-mama kaggle datasets list --mine --page-size 5
gpu-mama kaggle auth login
```

| Category | Operations |
| --- | --- |
| **Kernels** | `kernels.list`, `kernels.status`, `kernels.files`, `kernels.logs` (`--follow`), `kernels.output`, `kernels.pull`, `kernels.init`, `kernels.push` (`--accelerator`, `--timeout`, `--no-run`), `kernels.topics`, `kernels.delete` |
| **Datasets** | `datasets.list`, `datasets.files`, `datasets.download`, `datasets.upload` (create **or** new version, wait until ready), `datasets.version`, `datasets.create`, `datasets.metadata`, `datasets.status`, `datasets.topics`, `datasets.delete` |
| **Competitions** | `competitions.list`, `competitions.files`, `competitions.download`, `competitions.submit`, `competitions.submissions`, `competitions.submission`, `competitions.leaderboard`, `competitions.submission-download`, `competitions.submission-limits`, `competitions.team-submissions` |
| **Models** | `models.list`, `models.get`, `models.variations.list`, `models.variations.files`, `models.variations.versions.list`, `models.variations.versions.download` |
| **Account & search** | `search`, `quota`, `config.view`, `config.set`, `config.unset`, `raw` |

Every operation also accepts `--extra "raw args"` appended verbatim, and `gpu-mama op <id> --help`
prints its fields. `op` flags: `--workspace DIR` (resolves relative paths / default download folders)
and `--json`.

## Feature deep-dive

### Local data folders -> Kaggle datasets

List one or more folders relative to the workspace (TUI: *Advanced -> Local data folders*; CLI:
`--local-data data/train`; web GUI: *Advanced*). Before launching the kernel, each folder is:

1. validated and given a Kaggle dataset id (default `<your-username>/<folder-name>`, shortened or
   padded to fit Kaggle's 6-50 character slug rule),
2. uploaded with `datasets create`, or `datasets version` if that dataset already exists,
3. polled with `datasets status` until Kaggle reports it ready,
4. appended to the kernel's `dataset_sources`.

Kaggle requires a `dataset-metadata.json` inside an uploaded folder. GPU Mama writes one (or
reuses yours, preserving your title, license and id) only for the duration of the upload and restores
the folder to its original state afterwards. Failed uploads abort the run with a clear error in the
job log.

### requirements.txt

If `requirements.txt` exists next to the notebook/script (first choice) or in the workspace root,
GPU Mama embeds it in the **uploaded copy** of your file and installs it at the very start of the
run:

- notebooks get a small code cell prepended (base64-embedded requirements, written to
  `/kaggle/working/requirements.txt`, then `sys.executable -m pip install -q -r ...`);
- scripts get the equivalent header.

Your original file is never modified. Controls: `--requirements` / `--no-requirements`, the
`install_requirements` setting, or the TUI/web switch. If internet is off for the run, the install is
skipped and a note is logged. Kaggle's push only uploads the `code_file`, which is why the
requirements are embedded rather than attached as a separate file.

### Versioned outputs

`kaggle kernels push` reports `Kernel version N successfully pushed`; GPU Mama stores `N` on the
job (falling back to `max(previous versions) + 1` for the same kernel slug if Kaggle's wording
changes). Outputs download to `.kaggle-outputs/<kernel>/v<N>/`, then mirror to `.../latest/`.
Re-fetching a job clears both destinations first so stale files never linger. `run-summary.txt`
records the version, URL, status, files, datasets and requirements used.

### Kernel logs

When a run reaches a terminal state, GPU Mama tries `kaggle kernels logs <kernel>` and saves it as
`kernel.log` next to the outputs (and in the job's `kaggle_log` field). Refresh it any time from the
Runs tab or with `gpu-mama logs <job-id> --kernel-log`.

### Notifications

When a run completes or fails, GPU Mama fires a best-effort desktop notification (Windows toast
via PowerShell/WinRT, macOS `osascript`, Linux `notify-send`) plus a terminal bell. Disable with
`notify: false` in settings, the Settings toggle, or `GPU_MAMA_NOTIFY=0`.

### Watching in the background

GPU Mama tracks running jobs whenever the TUI, web GUI or `fetch`/`watch` runs. For an unattended
machine:

```bash
# every 15 minutes via cron - exits immediately when there is nothing to check
*/15 * * * * cd /path/to/project && gpu-mama watch --once --quiet >> .gpu-mama/watch.log 2>&1
```

```powershell
# Windows Task Scheduler (every 15 minutes)
schtasks /Create /TN "GPU Mama watch" /SC MINUTE /MO 15 /TR "gpu-mama watch --once --quiet"
```

`gpu-mama watch` without `--once` polls every `--interval` seconds (default 20) until no active
runs remain, printing status transitions; add `--forever` to keep running, `--timeout SECONDS` to cap
it. Jobs interrupted while the app was closed are recovered and resumed on the next run.

### GitHub push (optional)

Add a repo (`owner/repo` or URL) and optionally a personal access token in onboarding/Settings. On
each run with *Push to GitHub* enabled, GPU Mama stages just the shipped file, commits it and
pushes it before launching on Kaggle. The token is used only in the push URL - never stored in
`.git/config`, never printed (logs are scrubbed), and `GPU_MAMA_GITHUB_BASE` can point pushes at a
local/test remote (`file://...`). Internal folders (`.gpu-mama/`, outputs, `dataset-metadata.json`)
are kept out of git via `.git/info/exclude`.

## Configuration

| Where | What |
| --- | --- |
| `~/.kaggle/kaggle.json` | Kaggle `username` + `key` (standard Kaggle CLI location, `chmod 600`). `KAGGLE_USERNAME`/`KAGGLE_KEY` env vars take precedence if both set. |
| `~/.gpu-mama/config.json` | Workspace, outputs subfolder, GitHub repo/branch/token, default accelerator, internet/private/GitHub toggles, `notify`, `install_requirements`, `setup_complete`. |
| `<workspace>/.gpu-mama/jobs.json` | Run history, logs, kernel versions, output paths. |
| `<workspace>/.gpu-mama/kernels/` | Staged kernel folders (metadata + copy of the code) at push time. |

Environment overrides (handy for tests and CI):

| Variable | Effect |
| --- | --- |
| `GPU_MAMA_HOME` | Directory for `config.json` instead of `~/.gpu-mama`. |
| `GPU_MAMA_KAGGLE_JSON` | Alternative path to `kaggle.json`. |
| `GPU_MAMA_KAGGLE_EXE` | Path to the `kaggle` executable to use. |
| `GPU_MAMA_GITHUB_BASE` | Base URL for GitHub remotes (default `https://github.com`). |
| `GPU_MAMA_NOTIFY` | `0`/`false`/`off` disables desktop notifications + bell. |
| `GPU_MAMA_POLL_INTERVAL` | Seconds between background polls (default 20). |
| `GPU_MAMA_DATASET_WAIT` / `GPU_MAMA_DATASET_POLL` | Max wait (default 240s) and poll interval (default 5s) for dataset readiness. |

## Troubleshooting

- **"Kaggle CLI was not found"** - it is a dependency of GPU Mama; reinstall with
  `python -m pip install -U kaggle` and reopen the terminal.
- **"Kaggle rejected that username/API key"** - create a fresh token at
  [kaggle.com/settings](https://www.kaggle.com/settings) -> API -> Create New Token.
- **Title/slug validation errors** - handled automatically for runs (short titles get " run").
  For `datasets.upload`, slugs shorter than 6 characters get `-data`, titles shorter than 6 get
  ` dataset`; override via `--dataset-id owner/slug --title "..."`.
- **Kernel fails importing a package** - keep Internet on and list the package in
  `requirements.txt` next to your file (or in the workspace root).
- **No output files** - some failed runs produce none; read `kernel.log` in the version folder, the
  Runs tab's Kaggle execution log, or the Kaggle page. Use *Re-fetch outputs* after fixing access.
- **Textual/TUI rendering** - use a modern truecolor terminal. On very narrow terminals the
  onboarding art stacks above the form.
- **Tiny fonts / "?" characters in old Windows consoles** - Windows Terminal is recommended over
  legacy `cmd.exe`; the TUI uses Unicode half-blocks and emoji.

## For maintainers: building and publishing to PyPI

The version is read from `src/gpu_mama/__init__.py` (`__version__`).

```bash
python -m pip install -U build twine pytest
python -m pytest                      # offline test suite (fake kaggle CLI + headless TUI)
python tests/smoke_test.py            # end-to-end smoke test through the zipapp
python -m build                       # creates dist/gpu_mama-<version>.tar.gz and .whl
python -m twine check dist/*          # validates README rendering + metadata
python -m pip install --force-reinstall dist/gpu_mama-<version>-py3-none-any.whl
gpu-mama --version && gpu-mama about && gpu-mama op --list
```

### Automatic release pipeline (`.github/workflows/publish.yml`)

Pushing to `main` with a **new** version in `src/gpu_mama/__init__.py` is all you need to do:

1. `version` job reads `__version__` and asks PyPI whether that version already exists. If it does
   (or the push didn't bump the version), every other job is skipped.
2. `test` runs pytest + the smoke test on Python 3.9, 3.12 and 3.13.
3. `build` creates the sdist + wheel and runs `twine check`.
4. `publish-pypi` uploads to PyPI using the repository secret `PYPI_API_TOKEN` (Settings →
   Secrets and variables → Actions → **Secrets**). If the secret is absent it falls back to
   PyPI [Trusted Publishing](https://docs.pypi.org/trusted-publishers/) (OIDC, environment `pypi`).
5. `installer-windows` and `installer-macos` run `build_exe.py` to produce the `.exe` installer and
   `.dmg`.
6. `release` creates the GitHub Release `v<version>` (auto-generated notes) and attaches both
   installers as release assets.

So a release is just:

```bash
# bump __version__ in src/gpu_mama/__init__.py, then:
git commit -am "Release v1.1.0" && git push origin main
```

To publish by hand instead: `python -m twine upload dist/*` (username `__token__`, password
`pypi-...`). Note: the first ever upload of a new PyPI project needs an **account-scoped** token —
project-scoped tokens can only be created after the project exists.

Optional single-file zipapp (no install needed; run with any Python 3.9+): `python build_zipapp.py`
creates `release/gpu-mama.pyz` + `release/GpuMama.cmd`. It is kept outside `dist/` so the PyPI
artifacts there stay clean, and it is not called `build.py` because that would shadow the installed
`build` package for `python -m build`.

Standalone installers: `python build_exe.py` builds a one-dir PyInstaller bundle in
`build/pyinstaller/` and packages it into `release/GPU-Mama-Setup-<version>.exe` (Windows, via NSIS)
or `release/GPU-Mama-<version>.dmg` (macOS, via `hdiutil`). The PyInstaller build uses its own
work/dist paths so it never touches `dist/` (the PyPI artifacts).

## Project layout

```text
gpu-mama/
  pyproject.toml            hatchling build, metadata, console scripts
  src/gpu_mama/
    cli.py                  argparse CLI: tui, push, fetch, watch, status, logs, op, kaggle, about...
    config.py               ~/.gpu-mama/config.json + kaggle.json helpers
    kaggle_cli.py           official Kaggle CLI wrapper, parsers, credential validation
    pipeline.py             ShipManager: package, upload data, launch, poll, fetch outputs
    ops.py                  Kaggle Toolbox catalog (42 ops) + execute_op + upload_dataset
    notify.py               desktop notifications + terminal bell
    profile.py              author bio embedded from https://aitanzil.me
    workspace.py            workspace file scanning shared by GUI/TUI
    git_ops.py              optional GitHub commit + push (token safe)
    gui.py / web.py         optional local web UI (127.0.0.1)
    tui/
      app.py                Textual app: MainScreen (Ship/Runs/Toolbox/About/Guide)
      onboarding.py         guided first-run wizard with pixel-art animation
      dialogs.py            Settings + Confirm modals
      pixel.py              5x7 pixel font banner, animated rocket scene
      app.tcss              theme
  tests/                    pytest suite + smoke_test.py (fake kaggle CLI, no network)
  examples/                 sample script, notebook, requirements.txt
  _entry.py                 frozen entry point for PyInstaller
  build_exe.py              builds Windows installer (.exe) / macOS DMG (.dmg)
  gpu-mama.spec             PyInstaller one-dir spec (Windows .exe / macOS .app)
  installer.nsi             NSIS installer script (shortcuts, uninstaller, per-user)
  assets/gpu-mama.ico       app icon (Windows installer + exe)
  build_zipapp.py           zipapp builder (outputs release/gpu-mama.pyz)
  GpuMama.cmd            Windows launcher for the zipapp
  .github/workflows/        publish.yml (PyPI) + installers.yml (release .exe/.dmg)
  CHANGELOG.md, LICENSE, README.md
```

Tests never contact Kaggle or GitHub: they point `GPU_MAMA_KAGGLE_EXE` at a fake CLI, push git to
a local bare repository via `GPU_MAMA_GITHUB_BASE=file://...`, disable notifications and run the
TUI headlessly with `App.run_test()`.

## About the author

**Ashraful Islam Tanzil** - CS engineer (AI & Data Science) building AI/ML pipelines and full-stack
software. He explores machine learning problems, runs model experiments on Kaggle, and ships tools
people actually use - `green-peft`, `tanzil`, and now **gpu-mama**.

- Website / CV: [aitanzil.me](https://aitanzil.me)
- GitHub: [github.com/ai-tanzil811](https://github.com/ai-tanzil811)
- Kaggle: [kaggle.com/ashrafulislamtanzil](https://www.kaggle.com/ashrafulislamtanzil)
- LinkedIn: [linkedin.com/in/ai-tanzil](https://www.linkedin.com/in/ai-tanzil/)
- Email: [ahmedtanzil174@gmail.com](mailto:ahmedtanzil174@gmail.com)

*"Measure before optimizing. State limitations clearly. Ship the useful artifact."*

Run `gpu-mama about` (or open the **About** tab) to see more.

## License

[MIT](LICENSE) (c) 2026 Ashraful Islam Tanzil
