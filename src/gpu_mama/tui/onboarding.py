"""Guided first-run onboarding wizard with animated pixel art."""
from pathlib import Path

from textual import work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Markdown, Static, Switch

from .. import config, git_ops, kaggle_cli, profile
from .pixel import PixelBanner, RocketScene

STEP_NAMES = ["Welcome", "Kaggle", "Workspace", "GitHub", "Defaults"]
NEXT_LABELS = ["Get started →", "Verify & continue →", "Continue →", "Continue →", "🚀 Launch GPU Mama"]


def welcome_markdown():
    p = profile.PROFILE
    ethos = "  ·  ".join(p["ethos"])
    return (
        "# Welcome aboard, builder!\n\n"
        "**GPU Mama** turns your terminal into a launch pad for Kaggle: code in **any IDE**, then press one button "
        "here and your notebook or script runs on Kaggle's **GPU / TPU / CPU** servers. Close your laptop, even switch "
        "off your PC - the run keeps going on Kaggle, and the outputs come home next time you open GPU Mama.\n\n"
        "### How it works\n"
        "1. **Pick a file** - any `.ipynb` or `.py` in your workspace.\n"
        "2. **Choose your ride** - GPU, TPU or CPU only; internet on/off; private/public; optional GitHub push.\n"
        "3. **Push & Run** - GPU Mama packages it, launches it on Kaggle and brings outputs back to "
        "`.kaggle-outputs/<kernel>/v<N>/` (with a `latest/` copy).\n\n"
        "### A little about the maker\n"
        "**%s** - *%s*  \n"
        "%s\n\n"
        "%s  \n"
        "[aitanzil.me](%s) · [GitHub](%s) · [Kaggle](%s)\n\n"
        "Setup takes about 2 minutes - everything can be changed later in **Settings** (`Ctrl+S`)."
    ) % (
        p["name"], p["headline"], p["summary"], ethos, p["website"],
        p["links"]["GitHub"], p["links"]["Kaggle"],
    )


STEP_MARKDOWN = [
    welcome_markdown(),
    (
        "## 1 · Connect Kaggle\n\n"
        "GPU Mama uses Kaggle's official API. You need a **username** and an **API key**:\n\n"
        "1. Open [kaggle.com/settings](https://www.kaggle.com/settings) → **API** → **Create New Token**.\n"
        "2. A `kaggle.json` file downloads - open it; it contains `\"username\"` and `\"key\"`.\n"
        "3. Paste them below. They are verified live with Kaggle and saved to `~/.kaggle/kaggle.json`.\n\n"
        "*Your key never leaves your machine except as the standard Kaggle API login.*"
    ),
    (
        "## 2 · Workspace & outputs\n\n"
        "Point GPU Mama at the folder where you write code - **any project, any IDE**. It lists every `.ipynb` "
        "and `.py` inside it and keeps run history in `<workspace>/.gpu-mama/`.\n\n"
        "Outputs land in the **outputs folder**:\n"
        "- `<outputs>/<kernel>/v<version>/` - this run's files + `kernel.log` + `run-summary.txt`\n"
        "- `<outputs>/<kernel>/latest/` - always a copy of the newest version\n\n"
        "The outputs folder can be relative to the workspace or an absolute path."
    ),
    (
        "## 3 · GitHub (optional)\n\n"
        "Want every shipped file committed and pushed before it launches on Kaggle? Connect a repository here.\n\n"
        "- Repo format: `owner/repo` or a full GitHub URL.\n"
        "- Token: a **fine-grained or classic PAT with repo write access**. Leave it blank to let Git Credential Manager handle auth, or leave the repo empty to skip GitHub entirely.\n"
        "- The token is only used in the push URL - it is never written to `.git/config` or logs.\n\n"
        "No GitHub yet? Press **Skip GitHub** below."
    ),
    (
        "## 4 · Defaults & launch\n\n"
        "Pick what each new run starts with - you can still flip any of these on the **Push & Run** screen. "
        "You can change everything later in Settings (`Ctrl+S`)."
    ),
]


class OnboardingScreen(Screen):
    """Five-step first-run wizard: welcome -> Kaggle -> workspace -> GitHub -> defaults."""

    BINDINGS = [
        Binding("ctrl+q", "quit_app", "Quit"),
        Binding("escape", "noop", " ", show=False),
    ]

    def __init__(self, first_run=True):
        super().__init__()
        self.first_run = bool(first_run)
        self.cfg = config.load_config()
        self.existing_creds = config.get_kaggle_creds() or {}
        self.step = 0
        self.accel = self.cfg.get("default_accelerator") or "gpu"
        self._working = False
        self._verified_key = ""

    # ------------------------------------------------------------------ layout
    def compose(self) -> ComposeResult:
        c = self.cfg
        creds = self.existing_creds
        username = c.get("kaggle_username") or creds.get("username", "")
        has_key = bool(creds.get("key"))
        default_ws = str(Path(c.get("workspace") or Path.cwd()).expanduser())

        with Vertical(id="ob-root"):
            yield PixelBanner("GPU MAMA", id="ob-banner")
            yield Static("", id="ob-steps", classes="steps")

            with Horizontal(id="ob-mid"):
                with Vertical(id="ob-art"):
                    yield RocketScene()
                    yield Static("run on Kaggle · close your laptop · outputs come home", classes="hint center")

                with Vertical(id="ob-right"):
                    with VerticalScroll(id="ob-content"):

                        # ---- step 0: welcome
                        with Vertical(classes="ob-step", id="step-0"):
                            yield Markdown(STEP_MARKDOWN[0], classes="ob-md")

                        # ---- step 1: Kaggle credentials
                        with Vertical(classes="ob-step", id="step-1"):
                            yield Markdown(STEP_MARKDOWN[1], classes="ob-md")
                            with Horizontal(classes="form-row"):
                                with Vertical(classes="form-field"):
                                    yield Label("Kaggle username")
                                    yield Input(value=username, placeholder="your-kaggle-username", id="ob-username")
                                with Vertical(classes="form-field"):
                                    yield Label("API key")
                                    yield Input(
                                        value="",
                                        password=True,
                                        placeholder="(saved - leave blank to keep)" if has_key else "paste the key from kaggle.json",
                                        id="ob-key",
                                    )
                            if has_key:
                                yield Static("A saved Kaggle key was found - leave the key blank to keep it.", classes="hint")

                        # ---- step 2: workspace + outputs
                        with Vertical(classes="ob-step", id="step-2"):
                            yield Markdown(STEP_MARKDOWN[2], classes="ob-md")
                            with Vertical(classes="form-field"):
                                yield Label("Workspace folder (where your code lives)")
                                yield Input(value=default_ws, placeholder="C:\\path\\to\\your\\project", id="ob-workspace")
                            with Vertical(classes="form-field"):
                                yield Label("Outputs folder (relative to workspace or absolute)")
                                yield Input(value=c.get("outputs_subdir") or ".kaggle-outputs", placeholder=".kaggle-outputs", id="ob-outputs")

                        # ---- step 3: GitHub
                        with Vertical(classes="ob-step", id="step-3"):
                            yield Markdown(STEP_MARKDOWN[3], classes="ob-md")
                            with Horizontal(classes="form-row"):
                                with Vertical(classes="form-field"):
                                    yield Label("Repository (owner/repo or URL)")
                                    yield Input(value=c.get("github_repo") or "", placeholder="owner/repo", id="ob-repo")
                                with Vertical(classes="form-field"):
                                    yield Label("Branch")
                                    yield Input(value=c.get("github_branch") or "main", placeholder="main", id="ob-branch")
                            with Vertical(classes="form-field"):
                                yield Label("Personal access token (optional)")
                                yield Input(
                                    value="",
                                    password=True,
                                    placeholder="(saved - leave blank to keep)" if c.get("github_token") else "github_pat_... (optional)",
                                    id="ob-token",
                                )

                        # ---- step 4: defaults + finish
                        with Vertical(classes="ob-step", id="step-4"):
                            yield Markdown(STEP_MARKDOWN[4], classes="ob-md")
                            yield Label("Default accelerator for new runs", classes="field-label")
                            with Horizontal(id="ob-accel-row"):
                                yield Button("⚡ GPU", id="ob-acc-gpu", classes="accel")
                                yield Button("🧠 TPU", id="ob-acc-tpu", classes="accel")
                                yield Button("🖥 CPU only", id="ob-acc-none", classes="accel")
                            yield Static("", id="ob-accel-hint", classes="hint")
                            with Horizontal(classes="switch-grid"):
                                with Horizontal(classes="switch-row"):
                                    yield Switch(value=bool(c.get("default_internet", True)), id="ob-internet")
                                    yield Label("Internet")
                                with Horizontal(classes="switch-row"):
                                    yield Switch(value=bool(c.get("default_private", True)), id="ob-private")
                                    yield Label("Private")
                                with Horizontal(classes="switch-row"):
                                    yield Switch(value=bool(c.get("push_github", True)), id="ob-github")
                                    yield Label("Push to GitHub")
                                with Horizontal(classes="switch-row"):
                                    yield Switch(value=bool(c.get("notify", True)), id="ob-notify")
                                    yield Label("Notify when done")
                                with Horizontal(classes="switch-row"):
                                    yield Switch(value=bool(c.get("install_requirements", True)), id="ob-req")
                                    yield Label("Install requirements.txt")
                            yield Static("", id="ob-summary", classes="summary-box")

                    yield Static("", id="ob-status", classes="status-line")
                    with Horizontal(id="ob-nav"):
                        yield Button("← Back", id="ob-back")
                        yield Button("Quit", id="ob-quit", classes="ghost")
                        yield Button("Skip GitHub", id="ob-skip")
                        yield Button("Get started →", id="ob-next", variant="primary")

    # ------------------------------------------------------------------ lifecycle
    def on_mount(self) -> None:
        self._update_art()
        self._go(0)
        self.set_interval(0.6, self._check_width)

    def _check_width(self) -> None:
        try:
            narrow = self.app.size.width < 112
            self.set_class(narrow, "narrow")
        except Exception:
            pass

    def _update_art(self) -> None:
        self._check_width()

    def on_resize(self, event) -> None:
        self._check_width()

    # ------------------------------------------------------------------ navigation
    def _go(self, step: int) -> None:
        self.step = max(0, min(len(STEP_NAMES) - 1, step))
        for i in range(len(STEP_NAMES)):
            self.query_one("#step-%d" % i).display = (i == self.step)
        bits = []
        for i, name in enumerate(STEP_NAMES):
            if i < self.step:
                bits.append("[bold #34d399]✔ %s[/]" % name)
            elif i == self.step:
                bits.append("[bold #a5b4fc]● %s[/]" % name)
            else:
                bits.append("[#4b587a]○ %s[/]" % name)
        self.query_one("#ob-steps", Static).update("  ━  ".join(bits))
        self.query_one("#ob-back", Button).display = self.step > 0
        self.query_one("#ob-skip", Button).display = self.step == 3
        self.query_one("#ob-next", Button).label = NEXT_LABELS[self.step]
        self._set_status("")
        self._check_width()
        if self.step == 4:
            self._refresh_summary()
            self._paint_accel()
        # focus the first input of the step (nice for keyboard users)
        focus_ids = {1: "#ob-username", 2: "#ob-workspace", 3: "#ob-repo"}
        if self.step in focus_ids:
            try:
                target = self.query_one(focus_ids[self.step], Input)
                if not (self.step == 1 and target.value):
                    target.focus()
            except Exception:
                pass
        try:
            self.query_one("#ob-content").scroll_home(animate=False)
        except Exception:
            pass

    def _set_status(self, msg, kind="error") -> None:
        el = self.query_one("#ob-status", Static)
        if not msg:
            el.update("")
            return
        color = {"error": "#f87171", "warn": "#fbbf24", "ok": "#34d399", "info": "#93c5fd"}.get(kind, "#e8eeff")
        markup = "bold %s" % color
        escaped = str(msg).replace("[", "\\[")
        el.update("[%s]%s[/]" % (markup, escaped))

    def _set_busy(self, busy: bool) -> None:
        self._working = busy
        for bid in ("#ob-next", "#ob-back", "#ob-skip", "#ob-quit"):
            try:
                self.query_one(bid, Button).disabled = busy
            except Exception:
                pass

    # ------------------------------------------------------------------ events
    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        if not self._working:
            self._handle_next()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        event.stop()
        if self._working:
            return
        if bid == "ob-quit":
            self.app.exit()
        elif bid == "ob-back":
            self._go(self.step - 1)
        elif bid == "ob-skip":
            self.query_one("#ob-repo", Input).value = ""
            self.query_one("#ob-token", Input).value = ""
            self._go(4)
        elif bid == "ob-next":
            self._handle_next()
        elif bid.startswith("ob-acc-"):
            self.accel = bid.rsplit("-", 1)[1]
            self._paint_accel()

    def _paint_accel(self) -> None:
        for acc in config.ACCELERATORS:
            try:
                btn = self.query_one("#ob-acc-%s" % acc, Button)
                btn.set_class(acc == self.accel, "active")
            except Exception:
                pass
        hints = {
            "gpu": "GPU (Nvidia T4 / P100 class) - the usual choice for deep learning training.",
            "tpu": "TPU - Kaggle's TPU accelerators; add a machine shape in Advanced if you need one.",
            "none": "CPU only - fastest to start, fine for lightweight notebooks and scripts.",
        }
        try:
            self.query_one("#ob-accel-hint", Static).update(hints.get(self.accel, ""))
        except Exception:
            pass

    def _handle_next(self) -> None:
        try:
            if self.step == 0:
                self._go(1)
            elif self.step == 1:
                self._start_verify()
            elif self.step == 2:
                self._validate_workspace()
            elif self.step == 3:
                self._validate_github()
            elif self.step == 4:
                self._finish()
        except Exception as exc:  # noqa: BLE001
            self._set_status(str(exc), "error")

    # ------------------------------------------------------------------ step 1: verify
    def _start_verify(self) -> None:
        username = self.query_one("#ob-username", Input).value.strip()
        key = self.query_one("#ob-key", Input).value.strip() or self.existing_creds.get("key", "")
        if not username:
            self._set_status("Kaggle username is required.", "error")
            return
        if not key:
            self._set_status("Kaggle API key is required. Create a token at kaggle.com/settings -> API.", "error")
            return
        self._verified_key = key
        self._set_busy(True)
        self._set_status("Checking your Kaggle credentials with kaggle.com ...", "info")
        self._verify_worker(username, key)

    @work(thread=True, exclusive=True, group="ob-verify")
    def _verify_worker(self, username: str, key: str) -> None:
        status, msg = kaggle_cli.validate_credentials(username, key)
        self.app.call_from_thread(self._verify_done, status, msg)

    def _verify_done(self, status: str, msg: str) -> None:
        self._set_busy(False)
        if status == "invalid":
            self._set_status(msg, "error")
            return
        if status == "network":
            self._set_status("Verified offline (could not reach Kaggle) - your key will be saved and used for runs.", "warn")
            self._go(2)
            return
        self._set_status("✓ " + msg, "ok")
        self._go(2)

    # ------------------------------------------------------------------ step 2: workspace
    def _validate_workspace(self) -> None:
        raw = self.query_one("#ob-workspace", Input).value.strip()
        if not raw:
            raise ValueError("Workspace folder is required.")
        ws = Path(raw).expanduser()
        if not ws.is_dir():
            raise ValueError("Workspace folder does not exist: %s" % ws)
        self.query_one("#ob-workspace", Input).value = str(ws.resolve())
        self._go(3)

    # ------------------------------------------------------------------ step 3: GitHub
    def _validate_github(self) -> None:
        repo = self.query_one("#ob-repo", Input).value.strip()
        if repo:
            try:
                git_ops.normalize_repo(repo)
            except Exception as exc:
                raise ValueError(str(exc))
            if not self.query_one("#ob-branch", Input).value.strip():
                self.query_one("#ob-branch", Input).value = "main"
        self._go(4)

    # ------------------------------------------------------------------ step 4: finish
    def _refresh_summary(self) -> None:
        ws = self.query_one("#ob-workspace", Input).value.strip()
        outputs = self.query_one("#ob-outputs", Input).value.strip() or ".kaggle-outputs"
        try:
            out_root = config.resolve_outputs_root(ws, outputs)
        except Exception:
            out_root = outputs
        repo = self.query_one("#ob-repo", Input).value.strip() or "(skipped - no GitHub push)"
        n_files = ""
        try:
            from ..workspace import list_workspace_files
            data = list_workspace_files(ws)
            n_files = "  ·  %d notebook/script file%s found" % (len(data["files"]), "" if len(data["files"]) == 1 else "s")
        except Exception:
            pass
        user = self.query_one("#ob-username", Input).value.strip() or "?"
        cli = "found" if kaggle_cli.find_kaggle() else "NOT installed yet - run: python -m pip install kaggle"
        text = (
            "Ready for launch\n"
            "  Kaggle user : %s\n"
            "  Workspace   : %s%s\n"
            "  Outputs     : %s\n"
            "  Accelerator : %s (default)\n"
            "  GitHub      : %s\n"
            "  Kaggle CLI  : %s\n\n"
            "After launch: pick a file, choose GPU / TPU / CPU, press [🚀 Push & Run on Kaggle]."
        ) % (user, ws, n_files, out_root, self.accel.upper(), repo, cli)
        self.query_one("#ob-summary", Static).update(text)

    def _collect(self) -> dict:
        cfg = self.cfg
        key = self.query_one("#ob-key", Input).value.strip() or self._verified_key or self.existing_creds.get("key", "")
        token = self.query_one("#ob-token", Input).value.strip() or cfg.get("github_token", "")
        return {
            "kaggle_username": self.query_one("#ob-username", Input).value.strip(),
            "kaggle_key": key,
            "workspace": self.query_one("#ob-workspace", Input).value.strip(),
            "outputs_subdir": self.query_one("#ob-outputs", Input).value.strip() or ".kaggle-outputs",
            "github_repo": self.query_one("#ob-repo", Input).value.strip(),
            "github_branch": self.query_one("#ob-branch", Input).value.strip() or "main",
            "github_token": token,
            "default_accelerator": self.accel,
            "default_internet": bool(self.query_one("#ob-internet", Switch).value),
            "default_private": bool(self.query_one("#ob-private", Switch).value),
            "push_github": bool(self.query_one("#ob-github", Switch).value),
            "notify": bool(self.query_one("#ob-notify", Switch).value),
            "install_requirements": bool(self.query_one("#ob-req", Switch).value),
        }

    def _finish(self) -> None:
        data = self._collect()
        if not data["kaggle_username"]:
            self._set_status("Kaggle username is required.", "error")
            self._go(1)
            return
        if not data["kaggle_key"]:
            self._set_status("Kaggle API key is required.", "error")
            self._go(1)
            return
        ws = Path(data["workspace"]).expanduser()
        if not ws.is_dir():
            self._set_status("Workspace folder does not exist: %s" % ws, "error")
            self._go(2)
            return
        self.app.complete_onboarding(data)

    # ------------------------------------------------------------------ bindings
    def action_noop(self) -> None:
        pass

    def action_quit_app(self) -> None:
        self.app.exit()
