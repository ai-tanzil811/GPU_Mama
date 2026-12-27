"""The GPU Mama Textual app: onboarding + dashboard (Ship / Runs / Toolbox / About / Guide)."""
import os
import webbrowser
from pathlib import Path

from rich.markup import escape as esc
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import (
    Button,
    Collapsible,
    Footer,
    Input,
    Label,
    ListItem,
    ListView,
    Markdown,
    RichLog,
    Select,
    Static,
    Switch,
    TabbedContent,
    TabPane,
)

from .. import APP_NAME, __version__, config, notify, ops, pipeline, profile, workspace as ws_util
from ..kaggle_cli import GpuMamaError
from .dialogs import ConfirmScreen, SettingsScreen
from .onboarding import OnboardingScreen
from .pixel import PixelBanner

STATUS_ICON = {
    "queued": "○", "packaging": "📦", "pushing_github": "⬆", "launching": "🚀",
    "running": "●", "fetching": "⬇", "complete": "✔", "error": "✖", "cancel": "■",
}
STATUS_COLOR = {
    "queued": "#94a3b8", "packaging": "#22d3ee", "pushing_github": "#22d3ee",
    "launching": "#22d3ee", "running": "#fbbf24", "fetching": "#22d3ee",
    "complete": "#34d399", "error": "#f87171", "cancel": "#94a3b8",
}
STATUS_LABEL = {
    "queued": "QUEUED", "packaging": "PACKAGING", "pushing_github": "GITHUB",
    "launching": "LAUNCHING", "running": "RUNNING", "fetching": "FETCHING",
    "complete": "COMPLETE", "error": "FAILED", "cancel": "CANCELLED",
}
ACTIVE = ("queued", "packaging", "pushing_github", "launching", "running", "fetching")
TERMINAL = ("complete", "error", "cancel")

GUIDE_MD = """
# GPU Mama - quick guide

**Write code in any IDE -> press one button here -> it runs on Kaggle -> outputs come back automatically.**

## The 30-second workflow

1. Edit your `.ipynb` or `.py` in **VS Code, PyCharm, Jupyter, Cursor, Nano - anything** and save it.
2. Open the **Ship** tab, pick the file, choose **GPU / TPU / CPU only** and your toggles.
3. Press **Push & Run on Kaggle** (or `Ctrl+R` to refresh the file list first).
4. Switch off your laptop / PC if you like. The kernel keeps running on Kaggle.
5. Come back later: GPU Mama resumes tracking every pending run and downloads finished outputs to
   `.kaggle-outputs/<kernel>/v<version>/` (with a `latest/` copy).

## Tabs

- **Ship** - pick a file and configure the run:
  - **Accelerator**: GPU (Nvidia T4/P100 class), TPU, or CPU only.
  - **Internet**: needed for `pip install`, downloading data, calling APIs.
  - **Private**: only you can see the kernel on Kaggle.
  - **Push to GitHub**: commits just this file and pushes it before launching (needs a repo in Settings).
  - **Advanced**: title, kernel slug, local data folders (auto-uploaded as Kaggle datasets and attached),
    dataset / competition / kernel / model sources, machine shape (`NvidiaTeslaT4`, `TpuV5E8`, ...),
    session timeout, and "save without running" (`--no-run`).
- **Runs** - every run with live status, full pipeline log, Kaggle execution log, re-fetch, and open-outputs.
  Outputs are versioned: `v1`, `v2`, ... and mirrored to `latest/`.
- **Toolbox** - every other Kaggle CLI feature as a form: kernels (list/status/logs/output/pull/push/delete),
  datasets (list/files/download/upload/version/status/delete), competitions (list/files/download/submit/
  submissions/leaderboard/limits), models (list/get/variations/versions/download), search, quota, config,
  and raw `kaggle ...` commands.
- **About** - a little about the maker (from aitanzil.me).
- **Guide** - this page.

## Nice things to know

- **requirements.txt**: if one sits next to your notebook/script or in the workspace root, GPU Mama
  injects a tiny install cell/header into the *uploaded copy* (your original file is untouched). Turn it off
  with the "Install requirements.txt" switch or `--no-requirements`.
- **Local data**: list folders in *Advanced -> Local data folders*. Each is uploaded as a private Kaggle
  dataset (or a new version of it), attached to the kernel, and shown in the job log. Datasets must have a
  slug of 6-50 characters - short folder names get `-data` appended automatically.
- **GitHub token**: used only in the git push URL. It is never written to `.git/config` or logs.
- **Outputs**: Kaggle collects files written under `/kaggle/working` (or the working directory of a script).
  Save models/plots/CSVs there. Notebook cell outputs are stripped by Kaggle's push; save files instead.
- **Notifications**: a desktop notification + terminal bell fires when a run finishes (toggle in Settings).

## Terminal equivalents

Every TUI action is also a CLI command:

```text
gpu-mama                                   open this TUI
gpu-mama onboard                           terminal onboarding (scriptable)
gpu-mama push FILE --accelerator gpu --wait
gpu-mama push FILE --local-data data/train --no-requirements
gpu-mama fetch                             check pending runs + download outputs
gpu-mama watch                             keep checking in the background
gpu-mama status | logs <job-id> | about
gpu-mama op --list                         list toolbox operations
gpu-mama op kernels.logs --kernel owner/name
gpu-mama kaggle kernels list --mine        raw passthrough to the official CLI
gpu-mama gui                               optional local web UI instead of the TUI
```

## Troubleshooting

- **"Kaggle CLI was not found"** - run `python -m pip install kaggle` (it is a dependency of this package,
  so reinstall GPU Mama if needed) and reopen.
- **"Kaggle rejected that username/API key"** - create a fresh token at kaggle.com/settings -> API.
- **Title must be at least five characters** - handled automatically (short names get " run" appended).
- **Kernel fails while importing a package** - turn Internet on and add the package to requirements.txt.
- **Outputs missing** - some failed runs produce no files; check `kernel.log` in the version folder or the
  Kaggle page. Press "Re-fetch outputs" after fixing access.
- **"Dataset must be at least 6 characters"** - handled automatically; use Advanced -> dataset id if you
  want a specific owner/slug.

## Privacy

Everything except Kaggle/GitHub API calls happens locally. Credentials live in `~/.kaggle/kaggle.json`,
settings in `~/.gpu-mama/config.json`, and run history in `<workspace>/.gpu-mama/jobs.json`.
"""


def _split_list(text):
    return [p.strip() for p in str(text or "").replace(",", "\n").split("\n") if p.strip()]


def _sel_value(sel):
    val = sel.value
    if isinstance(val, str):
        return val
    return ""


class MainScreen(Screen):
    """Dashboard: Ship / Runs / Toolbox / About / Guide."""

    BINDINGS = [
        Binding("ctrl+r", "refresh", "Refresh"),
        Binding("ctrl+s", "settings", "Settings"),
        Binding("f1", "guide", "Guide"),
        Binding("ctrl+q", "quit_app", "Quit"),
    ]

    def __init__(self):
        super().__init__()
        self.files = []
        self._filtered_files = []
        self.selected_file = None
        self.jobs = []
        self.selected_job_id = None
        self.accel = "gpu"
        self._jobs_sig = None
        self._detail_sig = None
        self._file_sig = None
        self._seen_states = {}
        self._op_list = []
        self._current_op = None
        self._op_running = False
        self._runs_count = 0

    # ------------------------------------------------------------------ compose
    def compose(self) -> ComposeResult:
        with Horizontal(id="topbar"):
            yield Static("🚀 [bold #a5b4fc]GPU MAMA[/] [#4b587a]v%s[/]" % __version__, id="brand")
            yield Static("", id="top-status")
            yield Button("⚙ Settings", id="btn-settings", classes="small ghost")
            yield Button("↻ Refresh", id="btn-refresh", classes="small ghost")
            yield Button("Quit", id="btn-quit", classes="small ghost")

        with TabbedContent(id="tabs", initial="tab-ship"):
            # ---------------------------------------------------------- SHIP
            with TabPane("🚀 Ship", id="tab-ship"):
                with Horizontal(id="ship-split"):
                    with Vertical(id="file-pane", classes="pane"):
                        with Horizontal(classes="row"):
                            yield Input(placeholder="Search .ipynb / .py ...", id="file-search")
                            yield Button("↻", id="btn-files-refresh", classes="small")
                        yield Static("", id="file-meta", classes="muted small")
                        yield ListView(id="file-list")

                    with VerticalScroll(id="run-pane", classes="pane"):
                        yield Static("Select a notebook or script on the left.", id="selected-file", classes="selected-box")
                        yield Label("Accelerator for this run", classes="field-label")
                        with Horizontal(id="accel-row"):
                            yield Button("⚡ GPU", id="acc-gpu", classes="accel")
                            yield Button("🧠 TPU", id="acc-tpu", classes="accel")
                            yield Button("🖥 CPU only", id="acc-none", classes="accel")
                        yield Static("", id="accel-hint", classes="hint")
                        with Horizontal(classes="switch-grid"):
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="sw-internet")
                                yield Label("Internet")
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="sw-private")
                                yield Label("Private")
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="sw-github")
                                yield Label("Push to GitHub")
                        yield Static("", id="github-hint", classes="hint")

                        with Collapsible(title="Advanced - title, slug, local data, sources, machine shape", collapsed=True, id="adv"):
                            with Vertical(classes="form-field"):
                                yield Label("Run title (optional)")
                                yield Input(placeholder="defaults to the file name", id="in-title")
                            with Vertical(classes="form-field"):
                                yield Label("Kernel slug (optional)")
                                yield Input(placeholder="auto from title; set it to keep a separate Kaggle kernel", id="in-slug")
                            with Vertical(classes="form-field"):
                                yield Label("Local data folders to upload as Kaggle datasets (comma separated)")
                                yield Input(placeholder="e.g. data/train, data/val", id="in-local-data")
                            with Vertical(classes="form-field"):
                                yield Label("Dataset sources (owner/dataset, comma separated)")
                                yield Input(placeholder="owner/dataset-name", id="in-datasets")
                            with Vertical(classes="form-field"):
                                yield Label("Competition sources (slug, comma separated)")
                                yield Input(placeholder="titanic", id="in-competitions")
                            with Vertical(classes="form-field"):
                                yield Label("Kernel sources (owner/kernel, comma separated)")
                                yield Input(placeholder="owner/kernel-slug", id="in-kernel-sources")
                            with Vertical(classes="form-field"):
                                yield Label("Model sources (owner/model/variation, comma separated)")
                                yield Input(placeholder="owner/model-name/framework/variation", id="in-model-sources")
                            with Vertical(classes="form-field"):
                                yield Label("Machine shape (optional)")
                                yield Input(placeholder="e.g. NvidiaTeslaT4 or TpuV5E8", id="in-machine-shape")
                            with Vertical(classes="form-field"):
                                yield Label("Session timeout in seconds (optional)")
                                yield Input(placeholder="e.g. 3600", id="in-timeout")
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="sw-no-run")
                                yield Label("Save version without running (--no-run)")
                            with Horizontal(classes="switch-row"):
                                yield Switch(id="sw-req")
                                yield Label("Install requirements.txt if found")

                        yield Button("🚀 Push & Run on Kaggle", id="btn-push", variant="primary", classes="big-btn")
                        yield Static("", id="push-error", classes="form-error hidden")
                        yield Static(
                            "After launching you can close this app, your IDE and even your PC - the run keeps going on "
                            "Kaggle and outputs are fetched the next time GPU Mama opens.",
                            classes="hint",
                        )

            # ---------------------------------------------------------- RUNS
            with TabPane("📦 Runs", id="tab-runs"):
                with Horizontal(id="runs-split"):
                    with Vertical(id="runs-pane", classes="pane"):
                        yield Static("", id="runs-summary", classes="muted small")
                        yield ListView(id="runs-list")
                    with Vertical(id="run-detail", classes="pane"):
                        yield Static("No run selected.", id="job-title", classes="section-title")
                        yield Static("", id="job-meta", classes="hint")
                        with Horizontal(id="job-actions"):
                            yield Button("📜 Kernel log", id="btn-job-klog", classes="small")
                            yield Button("↻ Re-fetch outputs", id="btn-job-refetch", classes="small")
                            yield Button("📂 Open outputs", id="btn-job-open", classes="small")
                            yield Button("🌐 Kaggle page", id="btn-job-web", classes="small")
                        yield Static("Pipeline log", classes="field-label")
                        yield RichLog(id="job-log", max_lines=600, wrap=True, markup=False)
                        yield Static("Kaggle execution log (press 'Kernel log' to refresh)", classes="field-label")
                        yield RichLog(id="job-klog", max_lines=500, wrap=True, markup=False)

            # ---------------------------------------------------------- TOOLBOX
            with TabPane("🧰 Toolbox", id="tab-toolbox"):
                with Horizontal(id="tool-split"):
                    with Vertical(id="tool-left", classes="pane"):
                        yield Label("Category", classes="field-label")
                        yield Select([(c, c) for c in ops.CATEGORIES], value=ops.CATEGORIES[0], allow_blank=False, id="op-category")
                        yield Label("Operation", classes="field-label")
                        yield ListView(id="op-list")
                        yield Static("", id="op-desc", classes="hint")
                    with VerticalScroll(id="op-form-pane", classes="pane"):
                        yield Static("Pick an operation on the left.", id="op-title", classes="section-title")
                        yield Vertical(id="op-fields")
                        with Horizontal(id="op-actions"):
                            yield Button("▶ Run", id="btn-op-run", variant="primary", disabled=True)
                            yield Button("Clear output", id="btn-op-clear", classes="small ghost")
                            yield Static("", id="op-status", classes="muted")
                        yield RichLog(id="op-output", max_lines=1500, wrap=True, markup=False)

            # ---------------------------------------------------------- ABOUT
            with TabPane("👤 About", id="tab-about"):
                with VerticalScroll(id="about-pane", classes="pane"):
                    yield Markdown(profile.about_markdown(), id="about-md")
                    with Horizontal(id="about-actions"):
                        yield Button("🌐 Open aitanzil.me", id="btn-about-web", variant="primary")
                        yield Button("📄 Open CV", id="btn-about-cv", classes="small ghost")

            # ---------------------------------------------------------- GUIDE
            with TabPane("📖 Guide", id="tab-guide"):
                with VerticalScroll(id="guide-pane", classes="pane"):
                    yield Markdown(GUIDE_MD, id="guide-md")

        yield Footer()

    # ------------------------------------------------------------------ lifecycle
    def on_mount(self) -> None:
        self._apply_defaults()
        self._render_workspace_top()
        self.action_refresh_files()
        self._op_category = ops.CATEGORIES[0]
        self.run_worker(self._rebuild_op_list(self._op_category), exclusive=True, group="ops-ui")
        self.refresh_jobs(first=True)
        self.set_interval(2.0, self._tick_jobs)
        try:
            self.query_one("#file-search", Input).focus()
        except Exception:
            pass

    def _apply_defaults(self) -> None:
        cfg = self.app.cfg
        self.accel = cfg.get("default_accelerator") or "gpu"
        self.query_one("#sw-internet", Switch).value = bool(cfg.get("default_internet", True))
        self.query_one("#sw-private", Switch).value = bool(cfg.get("default_private", True))
        has_repo = bool(str(cfg.get("github_repo") or "").strip())
        gh_sw = self.query_one("#sw-github", Switch)
        gh_sw.value = bool(cfg.get("push_github", True)) and has_repo
        try:
            gh_sw.parent.display = has_repo
        except Exception:
            pass
        hint = self.query_one("#github-hint", Static)
        if has_repo:
            hint.update("GitHub: pushes the shipped file to [#a5b4fc]%s[/] (%s)." % (
                esc(str(cfg.get("github_repo"))), esc(str(cfg.get("github_branch") or "main"))))
        else:
            hint.update("No GitHub repo configured - add one in Settings (Ctrl+S) to commit & push before launching.")
        self.query_one("#sw-req", Switch).value = bool(cfg.get("install_requirements", True))
        self.query_one("#sw-no-run", Switch).value = False
        self._paint_accel()

    def _render_workspace_top(self) -> None:
        ws = Path(self.app.manager.workspace)
        top = self.query_one("#top-status", Static)
        top.update("workspace: [bold #c7d2fe]%s[/]" % esc(ws.name or str(ws)))

    def _tick_jobs(self) -> None:
        self.refresh_jobs()

    # ------------------------------------------------------------------ defaults / accel
    def _paint_accel(self) -> None:
        for acc in config.ACCELERATORS:
            try:
                self.query_one("#acc-%s" % acc, Button).set_class(acc == self.accel, "active")
            except Exception:
                pass
        hints = {
            "gpu": "GPU (Nvidia T4 / P100 class) - the usual pick for training deep learning models.",
            "tpu": "TPU - Kaggle's TPU accelerators. Add a machine shape in Advanced if you need a specific one.",
            "none": "CPU only - fastest to start; good for lightweight notebooks and scripts.",
        }
        self.query_one("#accel-hint", Static).update(hints.get(self.accel, ""))

    # ------------------------------------------------------------------ files
    def action_refresh_files(self) -> None:
        ws = self.app.manager.workspace
        try:
            data = ws_util.list_workspace_files(ws)
            self.files = data["files"]
            self._file_sig = None
            self.query_one("#file-meta", Static).update(
                "%d notebook%s/script%s in %s" % (
                    len(self.files), "" if len(self.files) == 1 else "s", "" if len(self.files) == 1 else "s", esc(str(ws)))
            )
            if self.selected_file not in [f["path"] for f in self.files]:
                self.selected_file = self.files[0]["path"] if self.files else None
            self.run_worker(self._rebuild_file_list(), exclusive=True, group="files-ui")
            self._render_selected_file()
        except Exception as exc:  # noqa: BLE001
            self.files = []
            self.query_one("#file-meta", Static).update("[#f87171]%s[/]" % esc(str(exc)))
            self.run_worker(self._rebuild_file_list(), exclusive=True, group="files-ui")

    def _filtered(self):
        q = (self.query_one("#file-search", Input).value or "").strip().lower()
        if not q:
            return list(self.files)
        return [f for f in self.files if q in f["path"].lower()]

    async def _rebuild_file_list(self) -> None:
        self._filtered_files = self._filtered()
        lv = self.query_one("#file-list", ListView)
        await lv.remove_children()
        items = []
        for f in self._filtered_files:
            icon = "📓" if f["ext"] == ".ipynb" else "🐍"
            name = esc(f["name"])
            parent = esc(f["dir"] or ".")
            text = "[bold #dbe4ff]%s %s[/]\n[#5b678a]%s · %s KB[/]" % (icon, name, parent, max(1, int(f.get("size", 0) // 1024) or 1))
            items.append(ListItem(Static(text, markup=True, classes="list-line")))
        if items:
            await lv.mount_all(items)
            idx = 0
            for i, f in enumerate(self._filtered_files):
                if f["path"] == self.selected_file:
                    idx = i
                    break
            lv.index = idx
        else:
            empty = ListItem(Static(
                "No .ipynb or .py files found.\nPut a notebook or script in the workspace folder and press ↻." if not self.files
                else "No files match your search.", markup=False, classes="list-line muted"))
            items.append(empty)
            await lv.mount_all(items)
        self._render_selected_file()

    def _render_selected_file(self) -> None:
        el = self.query_one("#selected-file", Static)
        if not self.selected_file:
            el.update("Select a notebook or script on the left.")
            el.remove_class("has")
            return
        ext = self.selected_file.lower().rsplit(".", 1)[-1]
        icon = "📓" if ext == "ipynb" else "🐍"
        kind = "notebook" if ext == "ipynb" else "Python script"
        el.update("%s  [bold]%s[/]  [#8b97b8](%s)[/]" % (icon, esc(self.selected_file), kind))
        el.add_class("has")

    def _show_push_error(self, msg: str) -> None:
        el = self.query_one("#push-error", Static)
        if not msg:
            el.add_class("hidden")
        else:
            el.update(esc(str(msg)))
            el.remove_class("hidden")

    @on(Input.Changed, "#file-search")
    def _on_file_search(self, event: Input.Changed) -> None:
        event.stop()
        self.run_worker(self._rebuild_file_list(), exclusive=True, group="files-ui")

    @on(ListView.Highlighted, "#file-list")
    def _on_file_highlight(self, event: ListView.Highlighted) -> None:
        idx = event.list_view.index
        if idx is not None and 0 <= idx < len(self._filtered_files):
            self.selected_file = self._filtered_files[idx]["path"]
            self._render_selected_file()

    # ------------------------------------------------------------------ tabs
    def _activate_tab(self, tab_id: str) -> None:
        """Switch the main TabbedContent and keep focus in the newly visible pane.

        Hidden panes keep Textual from restoring focus into them (which would re-activate the old tab).
        """
        tabs = self.query_one("#tabs", TabbedContent)
        try:
            self.app.set_focus(None)
        except Exception:
            pass
        tabs.active = tab_id
        if tab_id == "tab-runs":
            try:
                self.query_one("#runs-list", ListView).focus()
            except Exception:
                pass

    # ------------------------------------------------------------------ push
    def _collect_run_options(self) -> dict:
        timeout_raw = self.query_one("#in-timeout", Input).value.strip()
        opts = {
            "accelerator": self.accel,
            "internet": bool(self.query_one("#sw-internet", Switch).value),
            "private": bool(self.query_one("#sw-private", Switch).value),
            "push_github": bool(self.query_one("#sw-github", Switch).value),
            "title": self.query_one("#in-title", Input).value.strip(),
            "slug": self.query_one("#in-slug", Input).value.strip(),
            "local_datasets": _split_list(self.query_one("#in-local-data", Input).value),
            "datasets": _split_list(self.query_one("#in-datasets", Input).value),
            "competitions": _split_list(self.query_one("#in-competitions", Input).value),
            "kernel_sources": _split_list(self.query_one("#in-kernel-sources", Input).value),
            "model_sources": _split_list(self.query_one("#in-model-sources", Input).value),
            "machine_shape": self.query_one("#in-machine-shape", Input).value.strip(),
            "install_requirements": "auto" if self.query_one("#sw-req", Switch).value else "off",
            "no_run": bool(self.query_one("#sw-no-run", Switch).value),
        }
        if timeout_raw:
            if not timeout_raw.isdigit() or int(timeout_raw) <= 0:
                raise ValueError("Session timeout must be a positive number of seconds.")
            opts["timeout_seconds"] = int(timeout_raw)
        return opts

    def _push(self) -> None:
        self._show_push_error("")
        if not self.selected_file:
            self._show_push_error("Choose a notebook or script first.")
            return
        try:
            opts = self._collect_run_options()
            job = self.app.manager.submit(self.selected_file, opts)
        except Exception as exc:  # noqa: BLE001
            self._show_push_error(str(exc))
            return
        self._seen_states[job["id"]] = job["status"]
        self.selected_job_id = job["id"]
        self._jobs_sig = None
        self._detail_sig = None
        self.app.notify("Queued %s - watch it in the Runs tab." % job["file"], title="GPU Mama")
        try:
            self._activate_tab("tab-runs")
        except Exception:
            pass
        self.refresh_jobs()
        try:
            self.query_one("#in-title", Input).value = ""
            self.query_one("#in-slug", Input).value = ""
        except Exception:
            pass

    # ------------------------------------------------------------------ jobs
    def refresh_jobs(self, first: bool = False) -> None:
        mgr = self.app.manager
        if mgr is None:
            return
        jobs = mgr.list_jobs()
        self.jobs = jobs
        for j in jobs:
            jid, st = j["id"], j["status"]
            prev = self._seen_states.get(jid)
            if prev in ACTIVE and st in TERMINAL:
                ok = st == "complete"
                self.app.notify(
                    "%s finished%s" % (j.get("file", "Run"), " - outputs saved." if ok else " (%s)." % st),
                    title="GPU Mama", severity="information" if ok else "error",
                )
            self._seen_states[jid] = st
        active = sum(1 for j in jobs if j["status"] in ACTIVE)
        top = self.query_one("#top-status", Static)
        ws = Path(mgr.workspace)
        if active:
            top.update("workspace: [bold #c7d2fe]%s[/]  ·  [#fbbf24]● %d active run%s[/]" % (
                esc(ws.name or str(ws)), active, "" if active == 1 else "s"))
        else:
            top.update("workspace: [bold #c7d2fe]%s[/]  ·  [#6b7aa3]idle[/]" % esc(ws.name or str(ws)))
        if self.selected_job_id not in [j["id"] for j in jobs]:
            self.selected_job_id = jobs[0]["id"] if jobs else None
        sig = tuple((j["id"], j["status"], j.get("remote_status"), j.get("kernel_version"), bool(j.get("error"))) for j in jobs)
        if sig != self._jobs_sig:
            self._jobs_sig = sig
            self.run_worker(self._rebuild_runs_list(), exclusive=True, group="runs-ui")
        self._render_job_detail()

    async def _rebuild_runs_list(self) -> None:
        lv = self.query_one("#runs-list", ListView)
        await lv.remove_children()
        summary = self.query_one("#runs-summary", Static)
        if not self.jobs:
            summary.update("No runs yet.")
            await lv.mount_all([ListItem(Static("No runs yet.\nPick a file in the Ship tab and press Push & Run.", markup=False, classes="list-line muted"))])
            return
        active = sum(1 for j in self.jobs if j["status"] in ACTIVE)
        summary.update("%d run%s%s" % (len(self.jobs), "" if len(self.jobs) == 1 else "s",
                                       " · %d active" % active if active else ""))
        items = []
        for j in self.jobs:
            st = j["status"]
            icon = STATUS_ICON.get(st, "○")
            color = STATUS_COLOR.get(st, "#94a3b8")
            label = STATUS_LABEL.get(st, st.upper())
            o = j.get("options") or {}
            acc = str(o.get("accelerator") or "gpu").upper()
            ver = (" v%s" % j.get("kernel_version")) if j.get("kernel_version") else ""
            fname = esc(str(j.get("file", "")))
            when = ""
            try:
                import time as _t
                when = _t.strftime("%m-%d %H:%M", _t.localtime(j.get("created_at") or 0))
            except Exception:
                pass
            line1 = "[bold %s]%s %s[/]  [bold #dbe4ff]%s[/]" % (color, icon, label, fname)
            line2 = "[#6b7aa3]%s · %s%s · %s[/]" % (acc, esc(j.get("id", "")), ver, when)
            items.append(ListItem(Static(line1 + "\n" + line2, markup=True, classes="list-line")))
        await lv.mount_all(items)
        idx = 0
        for i, j in enumerate(self.jobs):
            if j["id"] == self.selected_job_id:
                idx = i
                break
        lv.index = idx

    def _selected_job(self):
        for j in self.jobs:
            if j["id"] == self.selected_job_id:
                return j
        return None

    def _render_job_detail(self, force: bool = False) -> None:
        job = self._selected_job()
        title = self.query_one("#job-title", Static)
        meta = self.query_one("#job-meta", Static)
        log_view = self.query_one("#job-log", RichLog)
        klog_view = self.query_one("#job-klog", RichLog)
        ids = ("btn-job-klog", "btn-job-refetch", "btn-job-open", "btn-job-web")
        if not job:
            if force or self._detail_sig != "none":
                self._detail_sig = "none"
                title.update("No run selected.")
                meta.update("")
                log_view.clear()
                klog_view.clear()
                for bid in ids:
                    self.query_one("#" + bid, Button).disabled = True
            return
        st = job["status"]
        sig = (job["id"], st, job.get("remote_status"), job.get("updated_at"), len(job.get("log") or []),
               len(job.get("kaggle_log") or ""), job.get("error"), job.get("output_dir"), job.get("github") is not None)
        if not force and sig == self._detail_sig:
            return
        self._detail_sig = sig
        o = job.get("options") or {}
        color = STATUS_COLOR.get(st, "#94a3b8")
        ver = (" v%s" % job.get("kernel_version")) if job.get("kernel_version") else ""
        title.update("[bold %s]%s %s[/]  [bold]%s[/] [#6b7aa3]%s[/]" % (
            color, STATUS_ICON.get(st, "○"), esc(STATUS_LABEL.get(st, st.upper())), esc(str(job.get("file", ""))), esc(str(job.get("id", "")))))
        lines = []
        lines.append("Accelerator: %s · internet %s · %s%s" % (
            str(o.get("accelerator", "gpu")).upper(), "on" if o.get("internet") else "off",
            "private" if o.get("private") else "public",
            (" · remote: " + str(job.get("remote_status"))) if job.get("remote_status") else ""))
        if job.get("kernel_slug"):
            lines.append("Kernel: %s%s" % (job["kernel_slug"], ver))
            if job.get("url"):
                lines.append("Page: %s" % job["url"])
        if job.get("github"):
            g = job["github"]
            lines.append("GitHub: %s@%s (%s)" % (g.get("repo"), g.get("branch"), "pushed" if g.get("committed") else "unchanged"))
        if job.get("requirements_file"):
            lines.append("Requirements: %s" % job["requirements_file"])
        if job.get("uploaded_datasets") or o.get("local_datasets"):
            lines.append("Uploaded datasets: %s" % ", ".join(job.get("uploaded_datasets") or o.get("local_datasets") or []))
        if job.get("output_dir"):
            lines.append("Outputs: %s" % job["output_dir"])
        if job.get("error"):
            lines.append("Error: %s" % job["error"])
        meta.update("\n".join(esc(x) for x in lines))

        log_view.clear()
        job_log = job.get("log") or []
        log_view.write("\n".join(job_log[-350:]) if job_log else "(no log yet)")
        klog_view.clear()
        klog = job.get("kaggle_log") or ""
        klog_view.write(klog if klog else "(no Kaggle execution log fetched yet - press 'Kernel log')")

        has_kernel = bool(job.get("kernel_slug"))
        is_active = st in ACTIVE
        self.query_one("#btn-job-klog", Button).disabled = not has_kernel
        self.query_one("#btn-job-refetch", Button).disabled = (not has_kernel) or is_active or job.get("remote_status") == "saved"
        self.query_one("#btn-job-open", Button).disabled = not bool(job.get("output_dir") or job.get("latest_dir"))
        self.query_one("#btn-job-web", Button).disabled = not bool(job.get("url"))

    @on(ListView.Highlighted, "#runs-list")
    def _on_run_highlight(self, event: ListView.Highlighted) -> None:
        idx = event.list_view.index
        if idx is not None and 0 <= idx < len(self.jobs):
            jid = self.jobs[idx]["id"]
            if jid != self.selected_job_id:
                self.selected_job_id = jid
                self._render_job_detail(force=True)

    def _job_klog(self) -> None:
        job = self._selected_job()
        if not job or not job.get("kernel_slug"):
            self.app.notify("No launched kernel for this run yet.", title="GPU Mama", severity="warning")
            return
        self.query_one("#btn-job-klog", Button).disabled = True
        self._klog_worker(job["id"])

    @work(thread=True, exclusive=True, group="klog")
    def _klog_worker(self, job_id: str) -> None:
        ok, msg = True, ""
        try:
            self.app.manager.refresh_kernel_log(job_id)
        except Exception as exc:  # noqa: BLE001
            ok, msg = False, str(exc)
        self.app.call_from_thread(self._klog_done, job_id, ok, msg)

    def _klog_done(self, job_id: str, ok: bool, msg: str) -> None:
        if ok:
            self.app.notify("Kaggle execution log refreshed.", title="GPU Mama")
        else:
            self.app.notify("Could not fetch the Kaggle log: %s" % msg, title="GPU Mama", severity="error")
        if job_id == self.selected_job_id:
            self._detail_sig = None
            self.refresh_jobs()

    def _job_refetch(self) -> None:
        job = self._selected_job()
        if not job:
            return
        try:
            self.app.manager.refetch(job["id"])
        except Exception as exc:  # noqa: BLE001
            self.app.notify(str(exc), title="GPU Mama", severity="error")
            return
        self._detail_sig = None
        self.app.notify("Re-checking Kaggle and downloading outputs…", title="GPU Mama")
        self.refresh_jobs()

    # ------------------------------------------------------------------ toolbox
    @on(Select.Changed, "#op-category")
    def _on_op_category(self, event: Select.Changed) -> None:
        event.stop()
        self._op_category = _sel_value(event.select) or ops.CATEGORIES[0]
        self.run_worker(self._rebuild_op_list(self._op_category), exclusive=True, group="ops-ui")

    async def _rebuild_op_list(self, category: str) -> None:
        self._op_list = ops.ops_in(category)
        lv = self.query_one("#op-list", ListView)
        await lv.remove_children()
        items = []
        for op in self._op_list:
            danger = " [bold #f87171]![/]" if op.danger else ""
            title = "[bold #dbe4ff]%s[/]%s\n[#5b678a]%s[/]" % (esc(op.title), danger, esc(op.id))
            items.append(ListItem(Static(title, markup=True, classes="list-line")))
        if items:
            await lv.mount_all(items)
            lv.index = 0
            await self._build_op_form(self._op_list[0])
        else:
            self._current_op = None

    @on(ListView.Highlighted, "#op-list")
    def _on_op_highlight(self, event: ListView.Highlighted) -> None:
        idx = event.list_view.index
        if idx is not None and 0 <= idx < len(self._op_list):
            op = self._op_list[idx]
            if self._current_op is None or op.id != self._current_op.id:
                self.run_worker(self._build_op_form(op), exclusive=True, group="op-form")

    async def _build_op_form(self, op) -> None:
        self._current_op = op
        self.query_one("#op-title", Static).update(
            "%s  [#4b587a]%s[/]" % (esc(op.title), esc(op.id)))
        self.query_one("#op-desc", Static).update(op.description)
        container = self.query_one("#op-fields", Vertical)
        await container.remove_children()
        widgets = []
        first_input = None
        for f in op.fields:
            wid = "opf-" + f.name
            if f.kind == "switch":
                sw = Switch(value=bool(f.default), id=wid)
                row = Horizontal(sw, Label(f.label or f.name), classes="switch-row")
                widgets.append(row)
                if f.help:
                    widgets.append(Static(esc(f.help), classes="hint"))
            elif f.kind == "select":
                choices = [c for c in f.choices if c != ""]
                allow_blank = "" in f.choices
                options = [((c or "(any)"), c) for c in choices]
                default = str(f.default or "")
                kw = {"allow_blank": True, "prompt": "(any)"} if allow_blank else {"allow_blank": False}
                if default and default in choices:
                    kw["value"] = default
                sel = Select(options, id=wid, **kw)
                children = [Label(f.label or f.name), sel]
                if f.help:
                    children.append(Static(esc(f.help), classes="hint"))
                widgets.append(Vertical(*children, classes="form-field"))
            else:
                inp = Input(
                    value=str(f.default or ""),
                    placeholder=f.placeholder or "",
                    password=(f.kind == "password"),
                    id=wid,
                )
                children = [Label((f.label or f.name) + (" *" if f.required else "")), inp]
                if f.help:
                    children.append(Static(esc(f.help), classes="hint"))
                widgets.append(Vertical(*children, classes="form-field"))
                if first_input is None and f.required:
                    first_input = inp
        if widgets:
            await container.mount_all(widgets)
        self.query_one("#btn-op-run", Button).disabled = False
        try:
            self.query_one("#op-form-pane").scroll_home(animate=False)
        except Exception:
            pass
        if first_input is not None:
            try:
                first_input.focus()
            except Exception:
                pass

    def _collect_op_values(self, op) -> dict:
        values = {}
        for f in op.fields:
            w = self.query_one("#opf-" + f.name)
            if isinstance(w, Switch):
                values[f.name] = bool(w.value)
            elif isinstance(w, Select):
                values[f.name] = _sel_value(w)
            elif isinstance(w, Input):
                values[f.name] = w.value.strip()
            else:
                values[f.name] = ""
        return values

    def _op_ctx(self) -> dict:
        cfg = self.app.cfg
        ws = self.app.manager.workspace
        creds = config.get_kaggle_creds() or {}
        return {
            "workspace": ws,
            "outputs_root": config.resolve_outputs_root(ws, cfg.get("outputs_subdir") or ".kaggle-outputs"),
            "username": creds.get("username", ""),
        }

    def _run_op(self) -> None:
        op = self._current_op
        if op is None or self._op_running:
            return
        values = self._collect_op_values(op)
        try:
            ops.validate_required(op, values)
        except Exception as exc:  # noqa: BLE001
            self.query_one("#op-status", Static).update("[#f87171]%s[/]" % esc(str(exc)))
            return
        if op.confirm:
            msg = "Run this operation?\n\n%s (%s)\n\n%s" % (
                op.title, op.id, ", ".join("%s=%s" % (k, v) for k, v in values.items() if v not in ("", False)))
            self.app.push_screen(
                ConfirmScreen(msg, title="Confirm: " + op.title,
                              confirm_label=("Delete" if op.danger else "Run"), danger=op.danger),
                lambda ok: self._op_confirmed(op.id, values) if ok else None,
            )
            return
        self._op_confirmed(op.id, values)

    def _op_confirmed(self, op_id: str, values: dict) -> None:
        if self._op_running:
            return
        self._op_running = True
        self.query_one("#btn-op-run", Button).disabled = True
        self.query_one("#op-status", Static).update("[#93c5fd]Running…[/]")
        self._op_output_line("$ kaggle ... (%s)" % op_id)
        self._op_worker(op_id, values, self._op_ctx())

    def _op_output_line(self, line: str) -> None:
        try:
            self.query_one("#op-output", RichLog).write(str(line))
        except Exception:
            pass

    @work(thread=True, exclusive=True, group="op-run")
    def _op_worker(self, op_id: str, values: dict, ctx: dict) -> None:
        try:
            op = ops.op_by_id(op_id)
            res = ops.execute_op(op, values, ctx=ctx, log=lambda msg: self.app.call_from_thread(self._op_output_line, str(msg)))
            self.app.call_from_thread(self._op_done, op_id, bool(op.handler), res.rc, res.output)
        except Exception as exc:  # noqa: BLE001
            self.app.call_from_thread(self._op_done, op_id, False, 1, "ERROR: %s" % exc)

    def _op_done(self, op_id: str, is_handler: bool, rc: int, output: str) -> None:
        self._op_running = False
        try:
            self.query_one("#btn-op-run", Button).disabled = False
        except Exception:
            pass
        out = str(output or "")
        if out and (not is_handler or rc != 0):
            self._op_output_line(out)
        status = self.query_one("#op-status", Static)
        if rc == 0:
            status.update("[bold #34d399]✔ Done[/] [#6b7aa3](%s)[/]" % esc(op_id))
            self.app.notify("%s finished." % op_id, title="GPU Mama")
        else:
            status.update("[bold #f87171]✖ Failed[/] [#6b7aa3](exit %s)[/]" % esc(str(rc)))

    def _op_clear(self) -> None:
        self.query_one("#op-output", RichLog).clear()
        self.query_one("#op-status", Static).update("")

    # ------------------------------------------------------------------ actions
    def action_refresh(self) -> None:
        self.action_refresh_files()
        self._jobs_sig = None
        self._detail_sig = None
        self.refresh_jobs()
        self.app.notify("Refreshed files and runs.", title="GPU Mama")

    def action_guide(self) -> None:
        self._activate_tab("tab-guide")

    def action_settings(self) -> None:
        self.app.push_screen(SettingsScreen(self.app.cfg, config.get_kaggle_creds()), self._settings_saved)

    def _settings_saved(self, result) -> None:
        if not result:
            return
        try:
            self.app.apply_settings(result)
        except Exception as exc:  # noqa: BLE001
            self.app.notify(str(exc), title="Settings", severity="error")
            return
        self._apply_defaults()
        self.selected_file = None
        self.action_refresh_files()
        self._jobs_sig = None
        self._detail_sig = None
        self.refresh_jobs()
        self.app.notify("Settings saved.", title="GPU Mama")

    def action_quit_app(self) -> None:
        self.app.exit()

    # ------------------------------------------------------------------ buttons
    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        event.stop()
        if bid == "btn-settings":
            self.action_settings()
        elif bid == "btn-refresh":
            self.action_refresh()
        elif bid == "btn-quit":
            self.app.exit()
        elif bid == "btn-files-refresh":
            self.action_refresh_files()
        elif bid.startswith("acc-"):
            self.accel = bid.split("-", 1)[1]
            self._paint_accel()
        elif bid == "btn-push":
            self._push()
        elif bid == "btn-job-klog":
            self._job_klog()
        elif bid == "btn-job-refetch":
            self._job_refetch()
        elif bid == "btn-job-open":
            job = self._selected_job()
            if job:
                target = job.get("output_dir") or job.get("latest_dir")
                if target and Path(target).exists():
                    try:
                        webbrowser.open(Path(target).resolve().as_uri())
                    except Exception as exc:  # noqa: BLE001
                        self.app.notify("Could not open folder: %s" % exc, title="GPU Mama", severity="error")
                else:
                    self.app.notify("No output folder yet - it appears once outputs are downloaded.", title="GPU Mama", severity="warning")
        elif bid == "btn-job-web":
            job = self._selected_job()
            if job and job.get("url"):
                webbrowser.open(job["url"])
        elif bid == "btn-op-run":
            self._run_op()
        elif bid == "btn-op-clear":
            self._op_clear()
        elif bid == "btn-about-web":
            webbrowser.open(profile.WEBSITE)
        elif bid == "btn-about-cv":
            webbrowser.open(profile.PROFILE["cv"])

    def on_key(self, event) -> None:
        # Enter inside the toolbox form runs the selected operation
        if event.key == "ctrl+enter":
            try:
                tabs = self.query_one("#tabs", TabbedContent)
            except Exception:
                return
            if tabs.active == "tab-toolbox":
                event.stop()
                self._run_op()


def _load_stylesheet() -> str:
    """Load app.tcss from the package (works from wheels, editable installs and zipapps)."""
    try:
        from importlib.resources import files as _files

        return _files("gpu_mama.tui").joinpath("app.tcss").read_text(encoding="utf-8")
    except Exception:
        try:
            return (Path(__file__).parent / "app.tcss").read_text(encoding="utf-8")
        except Exception:
            return ""


class GpuMamaApp(App):
    """GPU Mama TUI."""

    CSS = _load_stylesheet()
    TITLE = APP_NAME
    SUB_TITLE = "your terminal launch pad for Kaggle"

    def __init__(self, workspace=None, force_onboarding=False, **kwargs):
        super().__init__(**kwargs)
        self.initial_workspace = workspace
        self.force_onboarding = bool(force_onboarding)
        self.cfg = {}
        self.workspace = ""
        self.manager = None
        self.refresh_config()

    def refresh_config(self) -> None:
        self.cfg = config.load_config()
        base = self.initial_workspace or self.cfg.get("workspace") or os.getcwd()
        ws = Path(base).expanduser()
        if not ws.is_dir():
            ws = Path(os.getcwd())
        self.workspace = str(ws.resolve())

    def needs_onboarding(self) -> bool:
        if self.force_onboarding:
            return True
        if not self.cfg.get("setup_complete"):
            return True
        return config.get_kaggle_creds() is None

    # ------------------------------------------------------------------ lifecycle
    def on_mount(self) -> None:
        if self.needs_onboarding():
            self.push_screen(OnboardingScreen(first_run=not self.cfg.get("setup_complete")))
        else:
            self._enter_main()

    def _enter_main(self) -> None:
        ws = self.cfg.get("workspace") or self.workspace
        ws_path = Path(ws).expanduser()
        if not ws_path.is_dir():
            ws_path = Path(os.getcwd())
        self.workspace = str(ws_path.resolve())
        self.manager = pipeline.get_manager(self.workspace, start_poller=True)
        try:
            top = self.screen
        except Exception:
            top = None
        if isinstance(top, (MainScreen, OnboardingScreen)):
            self.switch_screen(MainScreen())
        else:
            # first mount: sit on top of Textual's default screen (switch_screen is not valid yet)
            self.push_screen(MainScreen())

    # ------------------------------------------------------------------ settings / onboarding
    def _persist(self, data: dict) -> None:
        cfg = config.load_config()
        username = str(data.get("kaggle_username") or "").strip()
        existing = config.get_kaggle_creds() or {}
        key = str(data.get("kaggle_key") or "").strip() or existing.get("key", "")
        if not username:
            raise ValueError("Kaggle username is required.")
        if not key:
            raise ValueError("Kaggle API key is required. Create a token at https://www.kaggle.com/settings -> API.")
        ws = Path(str(data.get("workspace") or "")).expanduser()
        if not ws.is_dir():
            raise ValueError("Workspace folder does not exist: %s" % ws)
        ws = ws.resolve()
        repo = str(data.get("github_repo") or "").strip()
        if repo:
            from .. import git_ops
            git_ops.normalize_repo(repo)
        token = str(data.get("github_token") or "").strip() or cfg.get("github_token") or ""
        config.save_kaggle_creds(username, key)
        cfg.update({
            "setup_complete": True,
            "kaggle_username": username,
            "workspace": str(ws),
            "outputs_subdir": str(data.get("outputs_subdir") or ".kaggle-outputs").strip() or ".kaggle-outputs",
            "github_repo": repo,
            "github_branch": str(data.get("github_branch") or "main").strip() or "main",
            "github_token": token,
            "default_accelerator": data.get("default_accelerator") if data.get("default_accelerator") in config.ACCELERATORS else "gpu",
            "default_internet": bool(data.get("default_internet", True)),
            "default_private": bool(data.get("default_private", True)),
            "push_github": bool(data.get("push_github", True)),
            "notify": bool(data.get("notify", True)),
            "install_requirements": bool(data.get("install_requirements", True)),
        })
        config.save_config(cfg)
        self.refresh_config()

    def complete_onboarding(self, data: dict) -> None:
        try:
            self._persist(data)
        except Exception as exc:  # noqa: BLE001
            self.notify(str(exc), title="Setup", severity="error")
            return
        self.initial_workspace = None
        self.refresh_config()
        self._enter_main()

    def apply_settings(self, data: dict) -> None:
        self._persist(data)
        self.initial_workspace = None
        self.refresh_config()
        ws = Path(self.cfg["workspace"]).expanduser().resolve()
        self.workspace = str(ws)
        self.manager = pipeline.get_manager(ws, start_poller=True)

    def on_unmount(self) -> None:
        try:
            pipeline.stop_all_pollers()
        except Exception:
            pass


def run_tui(workspace=None, onboard=False):
    """Launch the Textual TUI (blocking)."""
    app = GpuMamaApp(workspace=workspace, force_onboarding=onboard)
    app.run()
    return 0
