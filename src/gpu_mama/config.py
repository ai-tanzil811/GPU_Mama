"""Global + per-workspace configuration for GPU Mama.

Global config:   ~/.gpu-mama/config.json        (override with GPU_MAMA_HOME)
Kaggle creds:    ~/.kaggle/kaggle.json             (standard Kaggle CLI location)
Per-workspace:   <workspace>/.gpu-mama/jobs.json
"""
import json
import os
from pathlib import Path

from . import APP_NAME

DEFAULTS = {
    "setup_complete": False,
    "kaggle_username": "",
    "github_repo": "",
    "github_branch": "main",
    "github_token": "",
    "workspace": "",
    "outputs_subdir": ".kaggle-outputs",
    "default_accelerator": "gpu",
    "default_internet": True,
    "default_private": True,
    "push_github": True,
    "notify": True,
    "install_requirements": True,
}

ACCELERATORS = ("gpu", "tpu", "none")


def home_dir():
    override = os.environ.get("GPU_MAMA_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".gpu-mama"


def config_path():
    return home_dir() / "config.json"


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(config_path(), "r", encoding="utf-8") as fh:
            saved = json.load(fh)
        if isinstance(saved, dict):
            cfg.update(saved)
    except Exception:
        pass
    if cfg.get("default_accelerator") not in ACCELERATORS:
        cfg["default_accelerator"] = "gpu"
    return cfg


def save_config(cfg):
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2)
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def kaggle_json_path():
    override = os.environ.get("GPU_MAMA_KAGGLE_JSON")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".kaggle" / "kaggle.json"


def get_kaggle_creds():
    """Return {'username', 'key', 'source'} or None."""
    env_u = os.environ.get("KAGGLE_USERNAME")
    env_k = os.environ.get("KAGGLE_KEY")
    if env_u and env_k:
        return {"username": env_u.strip(), "key": env_k.strip(), "source": "environment"}
    path = kaggle_json_path()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        username = str(data.get("username") or "").strip()
        key = str(data.get("key") or "").strip()
        if username and key:
            return {"username": username, "key": key, "source": str(path)}
    except Exception:
        pass
    return None


def save_kaggle_creds(username, key):
    path = kaggle_json_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"username": username.strip(), "key": key.strip()}, fh, indent=2)
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass
    return path


def resolve_workspace(value):
    return Path(value).expanduser().resolve()


def resolve_outputs_root(workspace, outputs_subdir):
    ws = Path(workspace).expanduser().resolve()
    out = Path(outputs_subdir or ".kaggle-outputs").expanduser()
    if not out.is_absolute():
        out = ws / out
    return out.resolve()


def mask_secret(value):
    value = str(value or "")
    if not value:
        return ""
    if len(value) <= 4:
        return "*" * len(value)
    return "*" * (len(value) - 4) + value[-4:]


def app_title():
    return APP_NAME
