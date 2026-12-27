"""Shared pytest fixtures: isolated home/workspace + a fake `kaggle` CLI (no network).

Every test gets its own temporary HOME (``GPU_MAMA_HOME``), workspace folder, credentials file
and fake Kaggle executable, so the real ``~/.kaggle`` / ``~/.gpu-mama`` files and any real
workspace are never touched.
"""
import json
import os
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

FAKE_KAGGLE_PY = r'''
import json, os, sys, pathlib

state_dir = pathlib.Path(os.environ["KS_TEST_STATE"])
state_dir.mkdir(parents=True, exist_ok=True)
args = [str(a) for a in sys.argv[1:]]

with open(state_dir / "calls.jsonl", "a", encoding="utf-8") as fh:
    fh.write(json.dumps(args) + "\n")


def load(name, default):
    p = state_dir / name
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def save(name, data):
    (state_dir / name).write_text(json.dumps(data, indent=2), encoding="utf-8")


if args[:1] == ["--version"]:
    print("Kaggle CLI fake 1.0")
    sys.exit(0)

# ------------------------------------------------------------------ kernels
if args[:2] == ["kernels", "push"]:
    folder = pathlib.Path(args[args.index("-p") + 1])
    meta = json.loads((folder / "kernel-metadata.json").read_text(encoding="utf-8"))
    assert meta["code_file"] and (folder / meta["code_file"]).exists(), "code file missing"
    pushes = load("pushes.json", [])
    version = len(pushes) + 1
    code_name = meta["code_file"]
    pushes.append({
        "version": version,
        "meta": meta,
        "args": args,
        "code": (folder / code_name).read_text(encoding="utf-8"),
        "files": sorted(p.name for p in folder.iterdir()),
    })
    save("pushes.json", pushes)
    (state_dir / "pushed.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (state_dir / "version.txt").write_text(str(version), encoding="utf-8")
    kid = meta["id"]
    if "--no-run" in args:
        print("Kernel version %d successfully saved. https://www.kaggle.com/code/%s" % (version, kid))
    else:
        print("Kernel version %d successfully pushed. Please check progress at https://www.kaggle.com/code/%s" % (version, kid))
    sys.exit(0)

if args[:2] == ["kernels", "status"]:
    kid = args[2]
    polls = load("polls.json", {})
    n = int(polls.get(kid, 0)) + 1
    polls[kid] = n
    save("polls.json", polls)
    if n < 2:
        print('%s has status "KernelWorkerStatus.RUNNING"' % kid)
    else:
        print('%s has status "KernelWorkerStatus.COMPLETE"' % kid)
    sys.exit(0)

if args[:2] == ["kernels", "logs"]:
    print("fake kaggle execution log: epoch 1/1 - loss 0.01 - accuracy 0.99")
    sys.exit(0)

if args[:2] == ["kernels", "output"]:
    kid = args[2]
    out = pathlib.Path(args[args.index("-p") + 1])
    out.mkdir(parents=True, exist_ok=True)
    version = (state_dir / "version.txt").read_text(encoding="utf-8").strip() if (state_dir / "version.txt").exists() else "?"
    (out / "model.png").write_bytes(b"\x89PNG fake")
    (out / "output.txt").write_text("version %s\n" % version, encoding="utf-8")
    print("Downloaded 2 files.")
    sys.exit(0)

# ------------------------------------------------------------------ datasets
def _datasets():
    return load("datasets.json", {})


if args[:2] == ["datasets", "status"]:
    did = args[2]
    dbs = _datasets()
    if did not in dbs:
        print("Dataset not found: %s" % did)
        sys.exit(1)
    dbs[did]["checks"] = int(dbs[did].get("checks", 0)) + 1
    save("datasets.json", dbs)
    if dbs[did]["checks"] < 2:
        print("processing")
    else:
        print("ready")
    sys.exit(0)

if args[:2] == ["datasets", "create"]:
    if (state_dir / "fail_dataset_create").exists():
        print("Upload error: simulated failure")
        sys.exit(1)
    folder = pathlib.Path(args[args.index("-p") + 1])
    meta = json.loads((folder / "dataset-metadata.json").read_text(encoding="utf-8"))
    did = meta["id"]
    dbs = _datasets()
    if did in dbs:
        print("Creation error: dataset already exists: %s" % did)
        sys.exit(1)
    dbs[did] = {
        "checks": 0,
        "public": "--public" in args,
        "versions": [{"meta": meta, "args": args, "notes": ""}],
    }
    save("datasets.json", dbs)
    print("Dataset creation started: https://www.kaggle.com/datasets/%s" % did)
    sys.exit(0)

if args[:2] == ["datasets", "version"]:
    if (state_dir / "fail_dataset_create").exists():
        print("Upload error: simulated failure")
        sys.exit(1)
    folder = pathlib.Path(args[args.index("-p") + 1])
    meta = json.loads((folder / "dataset-metadata.json").read_text(encoding="utf-8"))
    did = meta["id"]
    dbs = _datasets()
    entry = dbs.setdefault(did, {"checks": 0, "public": False, "versions": []})
    entry["checks"] = 0
    notes = args[args.index("-m") + 1] if "-m" in args else ""
    entry["versions"].append({"meta": meta, "args": args, "notes": notes})
    save("datasets.json", dbs)
    print("Dataset version creation started: https://www.kaggle.com/datasets/%s" % did)
    sys.exit(0)

# ------------------------------------------------------------------ everything else
print("fake kaggle ok: " + " ".join(args))
sys.exit(0)
'''

FAKE_KAGGLE_CMD = """@echo off
setlocal
"{python}" "{script}" %*
exit /b %errorlevel%
"""

FAKE_KAGGLE_SH = """#!/bin/sh
exec "{python}" "{script}" "$@"
"""


class FakeEnv:
    """Helper object exposed by the ``fake_env`` fixture."""

    def __init__(self, tmp_path, home, ws, state, exe):
        self.tmp_path = Path(tmp_path)
        self.home = Path(home)
        self.ws = Path(ws)
        self.state = Path(state)
        self.exe = Path(exe)

    # ---- workspace helpers
    def write(self, rel, content):
        path = self.ws / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(content, str):
            content = json.dumps(content)
        path.write_text(content, encoding="utf-8")
        return path

    # ---- fake CLI introspection
    def calls(self):
        path = self.state / "calls.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def clear_calls(self):
        for name in ("calls.jsonl", "polls.json", "pushed.json"):
            p = self.state / name
            if p.exists():
                p.unlink()

    def pushes(self):
        path = self.state / "pushes.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    def datasets(self):
        path = self.state / "datasets.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def fail_dataset_upload(self, flag=True):
        marker = self.state / "fail_dataset_create"
        if flag:
            marker.write_text("1", encoding="utf-8")
        elif marker.exists():
            marker.unlink()

    # ---- configuration helpers
    def save_creds(self, username="testuser", key="testkey"):
        from gpu_mama import config

        return config.save_kaggle_creds(username, key)

    def setup(self, workspace=None, creds=True, **overrides):
        """Save credentials + a complete config pointing at this test's workspace."""
        from gpu_mama import config

        if creds:
            self.save_creds()
        cfg = config.load_config()
        cfg.update({
            "setup_complete": True,
            "kaggle_username": "testuser",
            "workspace": str(Path(workspace or self.ws).resolve()),
        })
        cfg.update(overrides)
        config.save_config(cfg)
        return cfg


@pytest.fixture
def fake_env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    ws = tmp_path / "ws"
    fake_dir = tmp_path / "fakebin"
    state = tmp_path / "state"
    for d in (home, ws, fake_dir, state):
        d.mkdir(parents=True, exist_ok=True)

    script = fake_dir / "fake_kaggle.py"
    script.write_text(FAKE_KAGGLE_PY, encoding="utf-8")
    if os.name == "nt":
        exe = fake_dir / "kaggle.cmd"
        exe.write_text(FAKE_KAGGLE_CMD.format(python=sys.executable, script=script), encoding="utf-8")
    else:
        exe = fake_dir / "kaggle"
        exe.write_text(FAKE_KAGGLE_SH.format(python=sys.executable, script=script), encoding="utf-8")
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

    # Isolated environment: never read or write the real ~/.kaggle or ~/.gpu-mama.
    for key in (
        "KAGGLE_USERNAME", "KAGGLE_KEY", "GPU_MAMA_GITHUB_BASE",
        "GPU_MAMA_DATASET_WAIT", "GPU_MAMA_DATASET_POLL", "GPU_MAMA_WAIT_INTERVAL",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GPU_MAMA_HOME", str(home))
    monkeypatch.setenv("GPU_MAMA_KAGGLE_JSON", str(home / "kaggle.json"))
    monkeypatch.setenv("GPU_MAMA_KAGGLE_EXE", str(exe))
    monkeypatch.setenv("GPU_MAMA_NOTIFY", "0")
    monkeypatch.setenv("GPU_MAMA_POLL_INTERVAL", "0.05")
    monkeypatch.setenv("GPU_MAMA_WAIT_INTERVAL", "0.05")
    monkeypatch.setenv("GPU_MAMA_DATASET_WAIT", "5")
    monkeypatch.setenv("GPU_MAMA_DATASET_POLL", "0.01")
    monkeypatch.setenv("KS_TEST_STATE", str(state))

    env = FakeEnv(tmp_path=tmp_path, home=home, ws=ws, state=state, exe=exe)
    yield env

    try:
        from gpu_mama import pipeline

        pipeline.stop_all_pollers()
        with pipeline._registry_lock:
            pipeline._managers.clear()
    except Exception:
        pass


@pytest.fixture
def configured_env(fake_env):
    """fake_env with saved credentials + completed setup pointing at the temp workspace."""
    fake_env.setup()
    return fake_env
