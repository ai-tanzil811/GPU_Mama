"""Modal dialogs for the GPU Mama TUI: confirmations and settings."""
from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static, Switch

from .. import config, git_ops, kaggle_cli


class ConfirmScreen(ModalScreen[bool]):
    """Yes / No confirmation modal. Dismisses with True or False."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, message, title="Are you sure?", confirm_label="Confirm", danger=False):
        super().__init__()
        self.message = str(message)
        self.title_text = str(title)
        self.confirm_label = str(confirm_label)
        self.danger = bool(danger)

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog dialog-small"):
            yield Static(self.title_text, classes="dialog-title")
            yield Static(self.message, classes="dialog-msg", markup=False)
            with Horizontal(classes="dialog-buttons"):
                yield Button("Cancel", id="confirm-cancel")
                yield Button(self.confirm_label, id="confirm-ok", variant="error" if self.danger else "primary")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "confirm-ok":
            self.dismiss(True)
        else:
            self.dismiss(False)

    def action_cancel(self) -> None:
        self.dismiss(False)


class SettingsScreen(ModalScreen):
    """Edit accounts, workspace, GitHub and defaults. Dismisses with a dict of values or None."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, cfg=None, creds=None, first_run=False):
        super().__init__()
        self.cfg = dict(cfg or config.load_config())
        self.creds = dict(creds or config.get_kaggle_creds() or {})
        self.first_run = bool(first_run)
        self._accel = self.cfg.get("default_accelerator") or "gpu"

    # ------------------------------------------------------------------ layout
    def compose(self) -> ComposeResult:
        c = self.cfg
        with VerticalScroll(classes="dialog dialog-settings"):
            yield Static("Settings" if not self.first_run else "Connect your accounts", classes="dialog-title")
            yield Static(
                "Update credentials, workspace, GitHub push and run defaults. Everything is stored locally.",
                classes="dialog-msg",
            )
            yield Static("", id="set-error", classes="form-error hidden")

            yield Static("Kaggle", classes="section-title")
            with Horizontal(classes="form-row"):
                with Vertical(classes="form-field"):
                    yield Label("Kaggle username")
                    yield Input(value=c.get("kaggle_username") or self.creds.get("username", ""), placeholder="your-kaggle-username", id="set-username")
                with Vertical(classes="form-field"):
                    yield Label("API key")
                    yield Input(
                        value="",
                        password=True,
                        placeholder="(saved - leave blank to keep)" if self.creds.get("key") else "paste from kaggle.json",
                        id="set-key",
                    )
            yield Static(
                "Get a token at kaggle.com/settings -> API -> Create New Token. It downloads kaggle.json with your username and key. "
                "Saved to ~/.kaggle/kaggle.json, never uploaded anywhere else.",
                classes="hint",
            )

            yield Static("Workspace & outputs", classes="section-title")
            with Horizontal(classes="form-row"):
                with Vertical(classes="form-field"):
                    yield Label("Workspace folder (where your code lives)")
                    yield Input(value=c.get("workspace") or "", placeholder="C:\\path\\to\\project", id="set-workspace")
                with Vertical(classes="form-field"):
                    yield Label("Outputs folder (relative to workspace or absolute)")
                    yield Input(value=c.get("outputs_subdir") or ".kaggle-outputs", placeholder=".kaggle-outputs", id="set-outputs")

            yield Static("GitHub (optional)", classes="section-title")
            with Horizontal(classes="form-row"):
                with Vertical(classes="form-field"):
                    yield Label("Repository")
                    yield Input(value=c.get("github_repo") or "", placeholder="owner/repo or https://github.com/owner/repo", id="set-repo")
                with Vertical(classes="form-field"):
                    yield Label("Branch")
                    yield Input(value=c.get("github_branch") or "main", placeholder="main", id="set-branch")
            with Vertical(classes="form-field"):
                yield Label("Personal access token (optional, repo scope)")
                yield Input(
                    value="",
                    password=True,
                    placeholder="(saved - leave blank to keep)" if c.get("github_token") else "github_pat_... (blank = use Git Credential Manager)",
                    id="set-token",
                )
            yield Static(
                "If the repo is empty, GitHub push is skipped. The token is only used in the git push URL and is never written to .git/config or logs.",
                classes="hint",
            )

            yield Static("Defaults", classes="section-title")
            with Horizontal(classes="form-row"):
                with Vertical(classes="form-field"):
                    yield Label("Default accelerator")
                    yield Select(
                        [("GPU - fast deep learning (T4 / P100 class)", "gpu"), ("TPU - Kaggle TPU", "tpu"), ("CPU only", "none")],
                        value=self._accel,
                        allow_blank=False,
                        id="set-accel",
                    )
                with Vertical(classes="form-field"):
                    yield Label("Per-run defaults")
                    with Horizontal(classes="switch-grid"):
                        with Horizontal(classes="switch-row"):
                            yield Switch(value=bool(c.get("default_internet", True)), id="set-internet")
                            yield Label("Internet")
                        with Horizontal(classes="switch-row"):
                            yield Switch(value=bool(c.get("default_private", True)), id="set-private")
                            yield Label("Private")
                        with Horizontal(classes="switch-row"):
                            yield Switch(value=bool(c.get("push_github", True)), id="set-push-github")
                            yield Label("GitHub push")
                        with Horizontal(classes="switch-row"):
                            yield Switch(value=bool(c.get("notify", True)), id="set-notify")
                            yield Label("Notifications")
                        with Horizontal(classes="switch-row"):
                            yield Switch(value=bool(c.get("install_requirements", True)), id="set-req")
                            yield Label("Install requirements.txt")

            yield Static("", id="set-cli-status", classes="hint")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Cancel", id="set-cancel")
                yield Button("Save settings", id="set-save", variant="primary")

    def on_mount(self) -> None:
        exe = kaggle_cli.find_kaggle()
        cli = self.query_one("#set-cli-status", Static)
        if exe:
            cli.update("Kaggle CLI: %s (%s)" % (kaggle_cli.cli_version() or "installed", exe))
        else:
            cli.update("Kaggle CLI not found. Install it with: python -m pip install kaggle")

    # ------------------------------------------------------------------ actions
    def action_cancel(self) -> None:
        self.dismiss(None)

    def _error(self, msg):
        el = self.query_one("#set-error", Static)
        el.update(str(msg))
        el.remove_class("hidden")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "set-cancel":
            self.dismiss(None)
            return
        if event.button.id != "set-save":
            return
        try:
            self.dismiss(self._collect())
        except ValueError as exc:
            self._error(exc)

    def _collect(self):
        username = self.query_one("#set-username", Input).value.strip()
        key = self.query_one("#set-key", Input).value.strip()
        if not username:
            raise ValueError("Kaggle username is required.")
        if not key and not self.creds.get("key"):
            raise ValueError("Kaggle API key is required.")
        ws_raw = self.query_one("#set-workspace", Input).value.strip()
        if not ws_raw:
            raise ValueError("Workspace folder is required.")
        ws = Path(ws_raw).expanduser()
        if not ws.is_dir():
            raise ValueError("Workspace folder does not exist: %s" % ws)
        repo = self.query_one("#set-repo", Input).value.strip()
        if repo:
            try:
                git_ops.normalize_repo(repo)
            except Exception as exc:
                raise ValueError(str(exc))
        accel = self.query_one("#set-accel", Select).value
        if accel is Select.BLANK or accel not in config.ACCELERATORS:
            accel = "gpu"
        return {
            "kaggle_username": username,
            "kaggle_key": key,  # blank keeps the existing key
            "workspace": str(ws.resolve()),
            "outputs_subdir": self.query_one("#set-outputs", Input).value.strip() or ".kaggle-outputs",
            "github_repo": repo,
            "github_branch": self.query_one("#set-branch", Input).value.strip() or "main",
            "github_token": self.query_one("#set-token", Input).value.strip(),  # blank keeps existing
            "default_accelerator": accel,
            "default_internet": bool(self.query_one("#set-internet", Switch).value),
            "default_private": bool(self.query_one("#set-private", Switch).value),
            "push_github": bool(self.query_one("#set-push-github", Switch).value),
            "notify": bool(self.query_one("#set-notify", Switch).value),
            "install_requirements": bool(self.query_one("#set-req", Switch).value),
        }
