"""Workspace scanning helpers shared by the web GUI and the TUI."""
import os
import time
from pathlib import Path

from . import config

SKIP_DIRS = {
    ".git", ".ipynb_checkpoints", ".gpu-mama", ".kaggle-automation", "node_modules",
    ".venv", "venv", "env", "__pycache__", ".mypy_cache", ".pytest_cache", ".idea",
    ".vscode", ".tox", ".ruff_cache", ".next", "dist", "build", "site-packages",
    ".hg", ".svn", ".DS_Store",
}


def list_workspace_files(workspace, max_files=800):
    """Return {'workspace', 'outputs_root', 'files': [...]} for .ipynb / .py files in the workspace."""
    cfg = config.load_config()
    ws = Path(workspace or cfg.get("workspace") or os.getcwd()).expanduser().resolve()
    if not ws.is_dir():
        raise ValueError("Workspace folder not found: %s" % ws)
    outputs_root = config.resolve_outputs_root(ws, cfg.get("outputs_subdir") or ".kaggle-outputs")
    files = []
    for root, dirs, names in os.walk(ws):
        root_path = Path(root)
        kept = []
        for d in dirs:
            if d in SKIP_DIRS or d.startswith("."):
                continue
            try:
                if (root_path / d).resolve() == outputs_root:
                    continue
            except Exception:
                pass
            kept.append(d)
        dirs[:] = kept
        for name in names:
            low = name.lower()
            if name.startswith(".") or not (low.endswith(".ipynb") or low.endswith(".py")):
                continue
            p = root_path / name
            try:
                st = p.stat()
            except OSError:
                continue
            rel = p.relative_to(ws).as_posix()
            parent = rel.rsplit("/", 1)[0] if "/" in rel else ""
            files.append({
                "path": rel,
                "name": name,
                "dir": parent,
                "ext": ".ipynb" if low.endswith(".ipynb") else ".py",
                "size": st.st_size,
                "mtime": st.st_mtime,
                "mtime_text": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime)),
            })
            if len(files) >= max_files:
                break
        if len(files) >= max_files:
            break
    files.sort(key=lambda f: f["mtime"], reverse=True)
    return {"workspace": str(ws), "outputs_root": str(outputs_root), "files": files}
