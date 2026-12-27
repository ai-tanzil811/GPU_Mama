"""Kaggle Toolbox: declarative catalog of Kaggle CLI operations for the TUI & CLI.

Every entry in ``OPS`` describes one action (fields + how to build the `kaggle ...` argv).
The TUI renders a form from the fields; the CLI runs them with ``gpu-mama op <id>``.
Anything not covered here can be run verbatim with the ``raw`` op / ``gpu-mama kaggle``.
"""
import json
import os
import re
import shlex
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from . import config, kaggle_cli
from .kaggle_cli import GpuMamaError, slugify_title


class OpError(GpuMamaError):
    pass


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    kind: str = "text"  # text | password | switch | select
    required: bool = False
    placeholder: str = ""
    default: Any = ""
    choices: tuple = ()
    help: str = ""


@dataclass(frozen=True)
class Op:
    id: str
    category: str
    title: str
    description: str
    fields: tuple = ()
    build: Optional[Callable[[dict, dict], list]] = None
    handler: str = ""
    confirm: bool = False
    danger: bool = False
    timeout: int = 300
    extra_args: bool = True


@dataclass
class OpResult:
    rc: int
    output: str
    meta: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- helpers
def _v(values, name):
    val = values.get(name, "")
    if isinstance(val, bool):
        return val
    return str(val if val is not None else "").strip()


def _on(values, name):
    val = values.get(name, False)
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "yes", "on")
    return bool(val)


def _add(args, flag, value):
    if value != "":
        args += [flag, value]


def _ctx(workspace=None, outputs_root=None):
    ws = Path(workspace or config.load_config().get("workspace") or os.getcwd()).expanduser().resolve()
    out = Path(outputs_root) if outputs_root else config.resolve_outputs_root(ws, config.load_config().get("outputs_subdir") or ".kaggle-outputs")
    return {"workspace": ws, "outputs_root": Path(out), "username": ""}


def _slug_of(identifier):
    ident = str(identifier or "").strip().strip("/")
    parts = [p for p in ident.split("/") if p]
    return parts[-1] if parts else "output"


def _default_path(ctx, base, identifier):
    return str(Path(ctx["workspace"]) / "downloads" / base / _slug_of(identifier))


# --------------------------------------------------------------------------- builders
def _b_list(base):
    def build(values, ctx):
        args = list(base)
        if _on(values, "mine"):
            args.append("--mine")
        _add(args, "--search", _v(values, "search"))
        _add(args, "--user", _v(values, "user"))
        _add(args, "--sort-by", _v(values, "sort_by"))
        _add(args, "--file-type", _v(values, "file_type"))
        _add(args, "--owner", _v(values, "owner"))
        _add(args, "--page-size", _v(values, "page_size"))
        return args
    return build


def _b_simple(base, mapping):
    """mapping: list of (field, flag, kind) where kind is 'value' or 'switch'."""
    def build(values, ctx):
        args = list(base)
        for name, flag, kind in mapping:
            if kind == "switch":
                if _on(values, name):
                    args.append(flag)
            else:
                _add(args, flag, _v(values, name))
        return args
    return build


def _b_positional(base, fields_map, tail_map=()):
    """Positional args first (fields_map: field -> required), then flags (tail_map)."""
    def build(values, ctx):
        args = list(base)
        for name, required in fields_map:
            val = _v(values, name)
            if not val and required:
                raise OpError("Missing required value: %s" % name)
            if val:
                args.append(val)
        for name, flag, kind in tail_map:
            if kind == "switch":
                if _on(values, name):
                    args.append(flag)
            else:
                _add(args, flag, _v(values, name))
        return args
    return build


def _req(values, name, label=None):
    val = _v(values, name)
    if not val:
        raise OpError("%s is required." % (label or name))
    return val


def _b_kernels_output(values, ctx):
    kernel = _req(values, "kernel", "Kernel (owner/name)")
    args = ["kernels", "output", kernel]
    path = _v(values, "path") or str(Path(ctx["outputs_root"]) / _slug_of(kernel) / "manual")
    args += ["-p", path]
    _add(args, "--file-pattern", _v(values, "file_pattern"))
    if _on(values, "force"):
        args.append("-o")
    return args


def _b_kernels_pull(values, ctx):
    kernel = _req(values, "kernel", "Kernel (owner/name)")
    args = ["kernels", "pull", kernel, "-p", _v(values, "path") or _default_path(ctx, "kernels", kernel)]
    if _on(values, "metadata"):
        args.append("-m")
    return args


def _b_kernels_init(values, ctx):
    path = _v(values, "path") or str(ctx["workspace"])
    return ["kernels", "init", "-p", path]


def _b_kernels_push(values, ctx):
    path = _v(values, "path")
    if not path:
        raise OpError("Folder containing kernel-metadata.json is required.")
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = Path(ctx["workspace"]) / p
    args = ["kernels", "push", "-p", str(p.resolve())]
    _add(args, "--accelerator", _v(values, "accelerator"))
    _add(args, "--timeout", _v(values, "timeout"))
    if _on(values, "no_run"):
        args.append("--no-run")
    return args


def _b_download(base, field_name="target"):
    def build(values, ctx):
        target = _req(values, field_name, "Dataset / competition")
        args = list(base) + [target]
        _add(args, "-p", _v(values, "path") or _default_path(ctx, base[0], target))
        _add(args, "-f", _v(values, "file_name"))
        if _on(values, "unzip"):
            args.append("--unzip")
        if _on(values, "force"):
            args.append("-o")
        return args
    return build


def _b_datasets_metadata(values, ctx):
    ds = _req(values, "dataset", "Dataset (owner/name)")
    args = ["datasets", "metadata", ds]
    _add(args, "-p", _v(values, "path") or str(ctx["workspace"]))
    if _on(values, "update"):
        args.append("--update")
    return args


def _b_competitions_leaderboard(values, ctx):
    comp = _req(values, "competition", "Competition slug")
    args = ["competitions", "leaderboard", comp]
    if _on(values, "show"):
        args.append("-s")
    if _on(values, "download"):
        args.append("-d")
    if _on(values, "public"):
        args.append("--public")
    _add(args, "-p", _v(values, "path") or _default_path(ctx, "competitions", comp))
    return args


def _b_competitions_submit(values, ctx):
    comp = _req(values, "competition", "Competition slug")
    message = _req(values, "message", "Submission message")
    args = ["competitions", "submit", comp, "-m", message]
    _add(args, "-f", _v(values, "file_name"))
    _add(args, "-k", _v(values, "kernel"))
    _add(args, "-v", _v(values, "version"))
    wait = _v(values, "wait")
    if wait != "":
        args += ["--wait", wait]
    _add(args, "--poll-interval", _v(values, "poll_interval"))
    if _on(values, "sandbox"):
        args.append("--sandbox")
    return args


def _b_search(values, ctx):
    query = _req(values, "query", "Search query")
    args = ["search", query]
    _add(args, "-t", _v(values, "type"))
    _add(args, "--sort-by", _v(values, "sort_by"))
    if _on(values, "mine"):
        args.append("--mine")
    _add(args, "--page-size", _v(values, "page_size"))
    return args


def _b_config_set(values, ctx):
    args = ["config", "set", "-n", _req(values, "name", "Config name"), "-v", _req(values, "value", "Config value")]
    return args


def _b_config_unset(values, ctx):
    return ["config", "unset", "-n", _req(values, "name", "Config name")]


# --------------------------------------------------------------------------- fields
COMMON_EXTRA = Field("extra", "Extra raw arguments", placeholder="advanced: e.g. --page-size 50", help="Appended verbatim to the kaggle command (use quotes for values with spaces).")

def _list_fields(*extra):
    return (
        Field("mine", "Only my items", kind="switch"),
        Field("search", "Search terms", placeholder="e.g. llm agents"),
        Field("user", "Created by user (kernels)", placeholder="optional username"),
        *extra,
        Field("sort_by", "Sort by", kind="select", choices=("", "hotness", "dateRun", "dateCreated", "scoreDescending", "voteCount", "viewCount", "votes", "updated", "active")),
        Field("page_size", "Results per page", placeholder="20 (max 200)"),
    )


# --------------------------------------------------------------------------- catalog
OPS = [
    # ---------------------------------------------------------------- Kernels
    Op("kernels.list", "Kernels", "List / search kernels",
       "Browse public kernels or list only yours. Useful for finding a kernel to pull or attach as a kernel source.",
       _list_fields(), _b_list(["kernels", "list"])),
    Op("kernels.status", "Kernels", "Check run status",
       "Show the status of the latest run of a kernel (queued, running, complete, error, cancel).",
       (Field("kernel", "Kernel (owner/name)", required=True, placeholder="ashrafulislamtanzil/my-kernel"),),
       _b_positional(["kernels", "status"], [("kernel", True)])),
    Op("kernels.files", "Kernels", "List output files",
       "List the files produced by the latest run of a kernel.",
       (Field("kernel", "Kernel (owner/name)", required=True, placeholder="owner/kernel-name"),),
       _b_positional(["kernels", "files"], [("kernel", True)])),
    Op("kernels.logs", "Kernels", "Show execution log",
       "Print the notebook/script execution log from the latest run. With --follow it streams live until the run ends.",
       (Field("kernel", "Kernel (owner/name)", required=True, placeholder="owner/kernel-name"),
        Field("follow", "Follow live (-f)", kind="switch", help="Like tail -f; stops when the run finishes.")),
       _b_positional(["kernels", "logs"], [("kernel", True)], [("follow", "-f", "switch")]),
       timeout=3600),
    Op("kernels.output", "Kernels", "Download outputs",
       "Download the output files of the latest run (or a specific version owner/name/N).",
       (Field("kernel", "Kernel (owner/name[/version])", required=True, placeholder="owner/kernel-name"),
        Field("path", "Save to folder", placeholder="default: <outputs>/<kernel>/manual"),
        Field("file_pattern", "File pattern (regex)", placeholder="e.g. \\.csv$ (optional)"),
        Field("force", "Force re-download", kind="switch")),
       _b_kernels_output, timeout=1800),
    Op("kernels.pull", "Kernels", "Pull kernel source",
       "Download a kernel's notebook/script (and optionally its metadata) into your workspace.",
       (Field("kernel", "Kernel (owner/name[/version])", required=True, placeholder="owner/kernel-name"),
        Field("path", "Save to folder", placeholder="default: <workspace>/downloads/kernels/<name>"),
        Field("metadata", "Also write kernel-metadata.json (-m)", kind="switch")),
       _b_kernels_pull, timeout=600),
    Op("kernels.init", "Kernels", "Create kernel-metadata.json",
       "Write a kernel-metadata.json template into a folder so you can `kaggle kernels push` it yourself.",
       (Field("path", "Folder", placeholder="default: workspace root"),),
       _b_kernels_init),
    Op("kernels.push", "Kernels", "Push a kernel folder",
       "Push a folder that contains kernel-metadata.json + code (creates a new version and runs it).",
       (Field("path", "Folder with kernel-metadata.json", required=True, placeholder="path relative to workspace"),
        Field("accelerator", "Accelerator override", placeholder="e.g. NvidiaTeslaT4 or TpuV5E8 (optional)"),
        Field("timeout", "Session timeout (seconds)", placeholder="optional"),
        Field("no_run", "Save without running (--no-run)", kind="switch")),
       _b_kernels_push, timeout=600),
    Op("kernels.topics", "Kernels", "Kernel discussion topics",
       "List discussion topics attached to a kernel.",
       (Field("kernel", "Kernel (owner/name)", required=True),),
       _b_positional(["kernels", "topics"], [("kernel", True)])),
    Op("kernels.delete", "Kernels", "Delete a kernel",
       "Permanently delete one of your kernels. This cannot be undone.",
       (Field("kernel", "Kernel (owner/name)", required=True),),
       lambda values, ctx: ["kernels", "delete", _req(values, "kernel", "Kernel"), "-y"],
       confirm=True, danger=True, extra_args=False),

    # ---------------------------------------------------------------- Datasets
    Op("datasets.list", "Datasets", "List / search datasets",
       "Browse datasets on Kaggle, or list only the ones you own.",
       (Field("mine", "Only my datasets", kind="switch"),
        Field("search", "Search terms", placeholder="e.g. medical imaging"),
        Field("user", "Owned by user", placeholder="optional username"),
        Field("file_type", "File type", kind="select", choices=("", "all", "csv", "sqlite", "json", "bigQuery")),
        Field("sort_by", "Sort by", kind="select", choices=("", "hottest", "votes", "updated", "active")),
        Field("page_size", "Results per page", placeholder="20 (max 200)")),
       _b_list(["datasets", "list"])),
    Op("datasets.files", "Datasets", "List dataset files",
       "List the files inside a dataset (owner/dataset-name[/version]).",
       (Field("dataset", "Dataset (owner/name)", required=True, placeholder="owner/dataset-name"),),
       _b_positional(["datasets", "files"], [("dataset", True)])),
    Op("datasets.download", "Datasets", "Download a dataset",
       "Download a dataset (or one file from it) and optionally unzip it.",
       (Field("dataset", "Dataset (owner/name[/version])", required=True, placeholder="owner/dataset-name"),
        Field("path", "Save to folder", placeholder="default: <workspace>/downloads/datasets/<name>"),
        Field("file_name", "Single file name (optional)"),
        Field("unzip", "Unzip after download", kind="switch"),
        Field("force", "Force re-download", kind="switch")),
       _b_download(["datasets", "download"], "dataset"), timeout=3600),
    Op("datasets.upload", "Datasets", "Upload / update a local folder",
       "Upload a local folder as a Kaggle dataset, or create a new version if it already exists. "
       "Use the resulting owner/slug as a dataset source in a run.",
       (Field("folder", "Local folder", required=True, placeholder="path relative to workspace, e.g. data/train"),
        Field("dataset_id", "Dataset id (owner/slug)", placeholder="optional - default: your-username/<folder-name>"),
        Field("title", "Dataset title", placeholder="optional - default: folder name (6-50 chars)"),
        Field("public", "Make public", kind="switch", help="Private by default; only affects new datasets."),
        Field("version_notes", "Version notes (when updating)", placeholder="what changed?"),
        Field("dir_mode", "Sub-folder handling", kind="select", choices=("", "skip", "zip", "tar")),
        Field("ignore_patterns", "Ignore patterns", placeholder="e.g. *.tmp,__pycache__")),
       None, handler="dataset_upload", timeout=7200, extra_args=False),
    Op("datasets.version", "Datasets", "Push a dataset folder as a new version",
       "For folders that already contain dataset-metadata.json: upload a new version.",
       (Field("path", "Folder with dataset-metadata.json", required=True),
        Field("message", "Version notes", required=True, placeholder="what changed?"),
        Field("dir_mode", "Sub-folder handling", kind="select", choices=("", "skip", "zip", "tar"))),
       _b_positional(["datasets", "version"], [], [("path", "-p", "value"), ("message", "-m", "value"), ("dir_mode", "-r", "value")]),
       timeout=7200),
    Op("datasets.create", "Datasets", "Create dataset from a Kaggle-style folder",
       "For folders that already contain dataset-metadata.json: create a brand-new dataset.",
       (Field("path", "Folder with dataset-metadata.json", required=True),
        Field("public", "Make public (--public)", kind="switch")),
       _b_positional(["datasets", "create"], [], [("path", "-p", "value"), ("public", "--public", "switch")]),
       timeout=7200),
    Op("datasets.metadata", "Datasets", "Download dataset metadata",
       "Save a dataset's metadata JSON locally (optionally updating an existing dataset-metadata.json).",
       (Field("dataset", "Dataset (owner/name)", required=True),
        Field("path", "Save to folder", placeholder="default: workspace root"),
        Field("update", "Update existing metadata (--update)", kind="switch")),
       _b_datasets_metadata),
    Op("datasets.status", "Datasets", "Dataset processing status",
       "Show whether a dataset is ready (useful right after uploading).",
       (Field("dataset", "Dataset (owner/name)", required=True),),
       _b_positional(["datasets", "status"], [("dataset", True)])),
    Op("datasets.topics", "Datasets", "Dataset discussion topics",
       "List discussion topics attached to a dataset.",
       (Field("dataset", "Dataset (owner/name)", required=True),),
       _b_positional(["datasets", "topics"], [("dataset", True)])),
    Op("datasets.delete", "Datasets", "Delete a dataset",
       "Permanently delete one of your datasets. This cannot be undone.",
       (Field("dataset", "Dataset (owner/name)", required=True),),
       lambda values, ctx: ["datasets", "delete", _req(values, "dataset", "Dataset"), "-y"],
       confirm=True, danger=True, extra_args=False),

    # ---------------------------------------------------------------- Competitions
    Op("competitions.list", "Competitions", "List / search competitions",
       "Browse Kaggle competitions by group, category and deadline.",
       (Field("group", "Group", kind="select", choices=("", "general", "entered", "inClass")),
        Field("category", "Category", kind="select", choices=("", "all", "featured", "research", "recruitment", "gettingStarted", "masters", "playground")),
        Field("sort_by", "Sort by", kind="select", choices=("", "grouped", "prize", "earliestDeadline", "latestDeadline", "numberOfTeams", "recentlyCreated")),
        Field("search", "Search terms", placeholder="e.g. tabular"),
        Field("page_size", "Results per page", placeholder="20 (max 200)")),
       _b_simple(["competitions", "list"], [
           ("group", "--group", "value"), ("category", "--category", "value"), ("sort_by", "--sort-by", "value"),
           ("search", "-s", "value"), ("page_size", "--page-size", "value")])),
    Op("competitions.files", "Competitions", "List competition files",
       "List the data files available for a competition.",
       (Field("competition", "Competition slug", required=True, placeholder="e.g. titanic"),),
       _b_positional(["competitions", "files"], [("competition", False)])),
    Op("competitions.download", "Competitions", "Download competition data",
       "Download all files or one file of a competition; optionally accept rules and unzip.",
       (Field("competition", "Competition slug", required=True, placeholder="e.g. titanic"),
        Field("path", "Save to folder", placeholder="default: <workspace>/downloads/competitions/<slug>"),
        Field("file_name", "Single file name (optional)"),
        Field("unzip", "Unzip after download", kind="switch"),
        Field("force", "Force re-download", kind="switch")),
       _b_download(["competitions", "download"], "competition"), timeout=7200),
    Op("competitions.submit", "Competitions", "Submit a prediction or notebook",
       "Submit a CSV file, or a kernel (code competition). Add a wait time to block until scoring finishes.",
       (Field("competition", "Competition slug", required=True, placeholder="e.g. titanic"),
        Field("file_name", "Submission file (full path or output file name)", placeholder="submission.csv"),
        Field("kernel", "Kernel (code competitions)", placeholder="owner/kernel-slug"),
        Field("version", "Kernel version", placeholder="optional, e.g. 3"),
        Field("message", "Submission message", required=True, placeholder="describe this submission"),
        Field("wait", "Wait for score (seconds, optional)", placeholder="e.g. 600; blank = don't wait"),
        Field("poll_interval", "Poll interval (seconds)", placeholder="default 60"),
        Field("sandbox", "Sandbox submission (hosts only)", kind="switch")),
       _b_competitions_submit, timeout=24 * 3600),
    Op("competitions.submissions", "Competitions", "My submissions",
       "List your team's submissions and scores for a competition.",
       (Field("competition", "Competition slug", required=True, placeholder="e.g. titanic"),),
       _b_positional(["competitions", "submissions"], [("competition", False)])),
    Op("competitions.submission", "Competitions", "One submission's status",
       "Show status and score for a single submission reference.",
       (Field("submission_ref", "Submission ref", required=True, placeholder="numeric ref from submit/submissions"),),
       _b_positional(["competitions", "submission"], [("submission_ref", True)])),
    Op("competitions.leaderboard", "Competitions", "Leaderboard",
       "Show the top of the leaderboard, or download the full public leaderboard CSV.",
       (Field("competition", "Competition slug", required=True, placeholder="e.g. titanic"),
        Field("show", "Show top entries (-s)", kind="switch"),
        Field("download", "Download full leaderboard (-d)", kind="switch"),
        Field("public", "Public leaderboard (--public)", kind="switch"),
        Field("path", "Download folder", placeholder="default: <workspace>/downloads/competitions/<slug>")),
       _b_competitions_leaderboard),
    Op("competitions.submission-download", "Competitions", "Download a submitted file",
       "Download the file you submitted for a single submission id.",
       (Field("submission_id", "Submission id", required=True),
        Field("path", "Save to folder", placeholder="default: <workspace>/downloads/competitions"),
        Field("force", "Force re-download", kind="switch")),
       _b_positional(["competitions", "submission-download"], [("submission_id", True)],
                     [("path", "-p", "value"), ("force", "-o", "switch")])),
    Op("competitions.submission-limits", "Competitions", "Remaining submissions",
       "Show your team's submission counts and remaining daily allowance.",
       (Field("competition", "Competition slug", required=True, placeholder="e.g. titanic"),),
       _b_positional(["competitions", "submission-limits"], [("competition", False)])),
    Op("competitions.team-submissions", "Competitions", "Team submissions",
       "List a team's public submissions (find team ids with the leaderboard op).",
       (Field("team_id", "Team id", required=True),),
       _b_positional(["competitions", "team-submissions"], [("team_id", True)])),

    # ---------------------------------------------------------------- Models
    Op("models.list", "Models", "List / search models",
       "Browse Kaggle Models by search term or owner.",
       (Field("search", "Search terms", placeholder="e.g. llama"),
        Field("owner", "Owner", placeholder="optional user/org"),
        Field("sort_by", "Sort by", kind="select", choices=("", "hotness", "downloadCount", "voteCount", "notebookCount", "createTime")),
        Field("page_size", "Results per page", placeholder="20 (max 200)")),
       _b_list(["models", "list"])),
    Op("models.get", "Models", "Get model metadata",
       "Download a model's metadata file (and optionally into a folder).",
       (Field("model", "Model (owner/name)", required=True, placeholder="owner/model-name"),
        Field("path", "Folder", placeholder="optional")),
       _b_positional(["models", "get"], [("model", True)], [("path", "-p", "value")])),
    Op("models.variations.list", "Models", "List model variations",
       "List the variations (frameworks/instances) of a model.",
       (Field("model_instance", "Model (owner/name)", required=True, placeholder="owner/model-name"),
        Field("page_size", "Results per page", placeholder="20 (max 200)")),
       _b_positional(["models", "variations", "list"], [("model_instance", True)], [("page_size", "--page-size", "value")])),
    Op("models.variations.files", "Models", "List variation files",
       "List files of a model variation (owner/model/framework/variation).",
       (Field("model_instance", "Variation (owner/model/framework/variation)", required=True),),
       _b_positional(["models", "variations", "files"], [("model_instance", True)])),
    Op("models.variations.versions.list", "Models", "List variation versions",
       "List the versions of a model variation.",
       (Field("model_instance", "Variation (owner/model/framework/variation)", required=True),
        Field("page_size", "Results per page", placeholder="20 (max 200)")),
       _b_positional(["models", "variations", "versions", "list"], [("model_instance", True)], [("page_size", "--page-size", "value")])),
    Op("models.variations.versions.download", "Models", "Download a model version",
       "Download the files of a model variation version (owner/model/framework/variation/version).",
       (Field("model_version", "Version (owner/model/framework/variation/version)", required=True),
        Field("path", "Save to folder", placeholder="default: <workspace>/downloads/models/<name>"),
        Field("untar", "Untar after download (--untar)", kind="switch"),
        Field("force", "Force re-download (-f)", kind="switch")),
       lambda values, ctx: ["models", "variations", "versions", "download", _req(values, "model_version", "Model version")]
       + ["-p", _v(values, "path") or _default_path(ctx, "models", _v(values, "model_version"))]
       + (["--untar"] if _on(values, "untar") else []) + (["-f"] if _on(values, "force") else []),
       timeout=7200),

    # ---------------------------------------------------------------- Account & search
    Op("search", "Account & search", "Search all of Kaggle",
       "Search across competitions, datasets, notebooks, models, users, discussions and benchmarks.",
       (Field("query", "Query", required=True, placeholder="e.g. time series forecasting"),
        Field("type", "Types", placeholder="comma separated: dataset,notebook,competition,model,user"),
        Field("sort_by", "Sort by", kind="select", choices=("", "relevance", "hotness", "votes", "dateCreated", "dateUpdated", "totalComments", "lastViewed")),
        Field("mine", "Only my content", kind="switch"),
        Field("page_size", "Results per page", placeholder="20 (max 200)")),
       _b_search),
    Op("quota", "Account & search", "GPU / TPU quota",
       "Show your remaining accelerator quota (GPU hours, TPU hours).",
       (), lambda values, ctx: ["quota"]),
    Op("config.view", "Account & search", "View Kaggle CLI config",
       "Show the official Kaggle CLI's local configuration (default competition, download path, proxy).",
       (), lambda values, ctx: ["config", "view"]),
    Op("config.set", "Account & search", "Set Kaggle CLI config",
       "Set a Kaggle CLI config value: competition, path or proxy.",
       (Field("name", "Name", required=True, placeholder="competition | path | proxy"),
        Field("value", "Value", required=True, placeholder="e.g. titanic")),
       _b_config_set),
    Op("config.unset", "Account & search", "Unset Kaggle CLI config",
       "Clear a Kaggle CLI config value: competition, path or proxy.",
       (Field("name", "Name", required=True, placeholder="competition | path | proxy"),),
       _b_config_unset),
    Op("raw", "Account & search", "Raw kaggle command",
       "Run any other `kaggle ...` command verbatim, e.g. `models variations init -p ./my-model` or `auth login`.",
       (Field("args", "Arguments after `kaggle`", required=True, placeholder="e.g. kernels list --mine --page-size 5"),),
       lambda values, ctx: shlex.split(_req(values, "args", "Arguments")),
       extra_args=False, timeout=3600),
]

OPS_BY_ID = {op.id: op for op in OPS}
CATEGORIES = []
for _op in OPS:
    if _op.category not in CATEGORIES:
        CATEGORIES.append(_op.category)


def ops_in(category):
    return [op for op in OPS if op.category == category]


def op_by_id(op_id):
    op = OPS_BY_ID.get(str(op_id or "").strip())
    if not op:
        raise OpError("Unknown operation '%s'. Run `gpu-mama op --list` to see all ids." % op_id)
    return op


def validate_required(op, values):
    missing = [f.label or f.name for f in op.fields if f.required and not _on(values, f.name) and _v(values, f.name) == ""]
    if missing:
        raise OpError("Missing required field%s: %s" % ("" if len(missing) == 1 else "s", ", ".join(missing)))


# --------------------------------------------------------------------------- dataset upload
def _norm_slug(text, prefix=""):
    slug = slugify_title(text)
    slug = re.sub(r"[^a-z0-9\-]", "-", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    if len(slug) < 6:
        slug = (slug + "-data").strip("-")
    while len(slug) < 6:
        slug += "x"
    if len(slug) > 50:
        slug = slug[:50].rstrip("-")
    return slug


def _norm_title(text):
    title = " ".join(str(text or "").replace("_", " ").replace("-", " ").split()).strip() or "GPU Mama Dataset"
    if len(title) < 6:
        title = (title + " dataset").strip()
    return title[:50].rstrip()


def _dataset_status(cli_out):
    text = str(cli_out or "").strip().lower()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            text = str(data.get("status", "")).lower()
    except Exception:
        pass
    return text


def upload_dataset(folder, dataset_id="", title="", public=False, version_notes="", dir_mode="", ignore_patterns="",
                   workspace=None, log=None, wait=True):
    """Upload (create or version) a local folder as a Kaggle Dataset. Returns 'owner/slug'.

    Stages a dataset-metadata.json inside the folder for the duration of the upload and restores it afterwards.
    """
    ws = Path(workspace or config.load_config().get("workspace") or os.getcwd()).expanduser().resolve()
    folder_path = Path(str(folder)).expanduser()
    if not folder_path.is_absolute():
        folder_path = ws / folder_path
    folder_path = folder_path.resolve()
    if not folder_path.is_dir():
        raise OpError("Local data folder not found: %s" % folder_path)

    logs = []

    def emit(msg):
        msg = str(msg).rstrip()
        if not msg:
            return
        logs.append(msg)
        if log:
            try:
                log(msg)
            except Exception:
                pass

    files = []
    for root, dirs, names in os.walk(folder_path):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__") and not d.startswith(".")]
        for n in names:
            if n == "dataset-metadata.json" or n.startswith("."):
                continue
            files.append(n)
    if not files:
        raise OpError("The folder has no files to upload: %s" % folder_path)

    creds = config.get_kaggle_creds()
    if not creds:
        raise OpError("Kaggle credentials are missing. Run onboarding or add them in Settings.")
    username = creds["username"]

    meta_path = folder_path / "dataset-metadata.json"
    original_meta = None
    had_meta = meta_path.exists()
    if had_meta:
        try:
            original_meta = meta_path.read_text(encoding="utf-8")
        except Exception:
            original_meta = None
    try:
        existing_meta = json.loads(original_meta) if original_meta else {}
        if not isinstance(existing_meta, dict):
            existing_meta = {}
    except Exception:
        existing_meta = {}

    did = dataset_id.strip().strip("/") or str(existing_meta.get("id") or "").strip()
    if not did or "INSERT_SLUG_HERE" in did:
        did = "%s/%s" % (username, _norm_slug(folder_path.name))
    if "/" not in did:
        did = "%s/%s" % (username, _norm_slug(did))
    owner, slug = did.split("/", 1)
    slug = _norm_slug(slug)
    did = "%s/%s" % (owner, slug)

    title_clean = title.strip() or str(existing_meta.get("title") or "").strip()
    if not title_clean or title_clean == "INSERT_TITLE_HERE":
        title_clean = _norm_title(folder_path.name)
    else:
        title_clean = _norm_title(title_clean)

    meta = {}
    if isinstance(existing_meta, dict):
        meta.update(existing_meta)
    meta["id"] = did
    meta["title"] = title_clean
    if not meta.get("licenses"):
        meta["licenses"] = [{"name": "CC0-1.0"}]

    emit("Preparing dataset %s from %s (%d file%s)" % (did, folder_path, len(files), "" if len(files) == 1 else "s"))
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    try:
        rc, out = kaggle_cli.run_kaggle(["datasets", "status", did], timeout=60)
        exists = rc == 0 and not re.search(r"not\s*found|error|no such", out or "", re.I)
        extra = []
        if dir_mode:
            extra += ["-r", dir_mode]
        if ignore_patterns:
            extra += ["--ignore-patterns", ignore_patterns]
        if exists:
            emit("Dataset exists - uploading a new version...")
            args = ["datasets", "version", "-p", str(folder_path), "-m", version_notes.strip() or "gpu-mama update"] + extra
        else:
            emit("Dataset is new - creating it%s..." % (" (public)" if public else " (private)"))
            args = ["datasets", "create", "-p", str(folder_path)] + (["--public"] if public else []) + extra
        rc, out = kaggle_cli.run_kaggle(args, timeout=7200)
        if out:
            emit(out)
        low = (out or "").lower()
        failed = rc != 0 or "creation error" in low or "traceback (most recent call last)" in low or "upload error" in low
        if failed:
            raise OpError("Kaggle dataset upload failed%s. See the output above." % (" (exit code %s)" % rc if rc else ""))
        emit("Uploaded: https://www.kaggle.com/datasets/%s" % did)
    finally:
        try:
            if had_meta and original_meta is not None:
                meta_path.write_text(original_meta, encoding="utf-8")
            elif meta_path.exists():
                meta_path.unlink()
        except Exception:
            pass

    if wait:
        wait_s = float(os.environ.get("GPU_MAMA_DATASET_WAIT", "240"))
        interval = float(os.environ.get("GPU_MAMA_DATASET_POLL", "5"))
        deadline = time.time() + wait_s
        ready = False
        while True:
            rc, out = kaggle_cli.run_kaggle(["datasets", "status", did], timeout=60)
            st = _dataset_status(out) if rc == 0 else ""
            if any(w in st for w in ("error", "fail")):
                raise OpError("Kaggle could not process dataset %s: %s" % (did, (out or "").strip()[:300]))
            if rc == 0 and any(w in st for w in ("ready", "ok", "complete", "success")):
                emit("Dataset is ready: %s" % did)
                ready = True
                break
            if time.time() >= deadline or wait_s <= 0:
                break
            time.sleep(interval)
        if not ready:
            emit("Warning: dataset %s is still processing on Kaggle. Wait a moment before running a kernel that mounts it." % did)
    return did


def _handle_dataset_upload(op, values, ctx, log):
    logs = []

    def emit(msg):
        msg = str(msg).rstrip()
        if msg:
            logs.append(msg)
            if log:
                try:
                    log(msg)
                except Exception:
                    pass

    did = upload_dataset(
        folder=_req(values, "folder", "Local folder"),
        dataset_id=_v(values, "dataset_id"),
        title=_v(values, "title"),
        public=_on(values, "public"),
        version_notes=_v(values, "version_notes"),
        dir_mode=_v(values, "dir_mode"),
        ignore_patterns=_v(values, "ignore_patterns"),
        workspace=ctx.get("workspace"),
        log=emit,
    )
    return OpResult(0, "\n".join(logs), meta={"dataset_id": did})


_HANDLERS = {"dataset_upload": _handle_dataset_upload}


# --------------------------------------------------------------------------- execution
def execute_op(op, values, ctx=None, log=None, timeout=None):
    """Run an Op. Never raises for Kaggle/CLI errors - returns OpResult(rc, output)."""
    values = dict(values or {})
    if isinstance(op, str):
        op = op_by_id(op)
    ctx = dict(ctx) if ctx else _ctx()
    try:
        validate_required(op, values)
        if op.handler:
            return _HANDLERS[op.handler](op, values, ctx, log)
        if not op.build:
            raise OpError("Operation %s has no builder." % op.id)
        argv = [str(a) for a in op.build(values, ctx)]
        if op.extra_args:
            extra_raw = _v(values, "extra")
            if extra_raw:
                argv += shlex.split(extra_raw)
        creds = config.get_kaggle_creds()
        if not creds:
            raise OpError("Kaggle credentials are missing. Run onboarding or add them in Settings.")
        rc, out = kaggle_cli.run_kaggle(argv, creds=creds, timeout=timeout or op.timeout)
        return OpResult(rc, out)
    except (OpError, GpuMamaError) as exc:
        return OpResult(1, "ERROR: %s" % exc)
    except ValueError as exc:
        return OpResult(1, "ERROR: %s" % exc)
    except Exception as exc:  # noqa: BLE001
        return OpResult(1, "ERROR: unexpected failure: %s" % exc)
