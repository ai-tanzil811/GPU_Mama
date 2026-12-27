"""End-to-end smoke test for GPU Mama using a fake `kaggle` CLI (no network / no real Kaggle runs).

Run: python tests/smoke_test.py
"""
import base64
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

SAMPLE_NOTEBOOK = {
    "cells": [
        {"cell_type": "code", "execution_count": 1, "metadata": {}, "outputs": [], "source": ["print('hello from gpu mama')"]}
    ],
    "metadata": {},
    "nbformat": 4,
    "nbformat_minor": 5,
}

FAKE_KAGGLE_CMD = """@echo off
setlocal
"{python}" "{script}" %*
exit /b %errorlevel%
"""

FAKE_KAGGLE_SH = """#!/bin/sh
exec "{python}" "{script}" "$@"
"""

FAKE_KAGGLE_PY = r"""
import json, os, sys, pathlib

state_dir = pathlib.Path(os.environ["KS_TEST_STATE"])
state_dir.mkdir(parents=True, exist_ok=True)
args = sys.argv[1:]
if args[:2] == ["kernels", "push"]:
    folder = pathlib.Path(args[args.index("-p") + 1])
    meta = json.loads((folder / "kernel-metadata.json").read_text(encoding="utf-8"))
    assert meta["code_file"] and (folder / meta["code_file"]).exists(), "code file missing"
    (state_dir / "pushed.json").write_text(json.dumps(meta), encoding="utf-8")
    (state_dir / "polls.txt").write_text("0", encoding="utf-8")
    kid = meta["id"]
    print("Kernel version 1 successfully pushed.  Please check progress at https://www.kaggle.com/code/" + kid)
    sys.exit(0)
if args[:2] == ["kernels", "status"]:
    kid = args[2]
    n = int((state_dir / "polls.txt").read_text(encoding="utf-8") or "0") + 1
    (state_dir / "polls.txt").write_text(str(n), encoding="utf-8")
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
    (out / "model.png").write_bytes(b"\x89PNG fake")
    (out / "run.log").write_text("accuracy=0.99\n", encoding="utf-8")
    print("Downloaded 2 files.")
    sys.exit(0)
if args[:1] == ["--version"]:
    print("Kaggle CLI fake 1.0")
    sys.exit(0)
print("unsupported args: %r" % (args,), file=sys.stderr)
sys.exit(2)
"""


def main():
    tmp = Path(tempfile.mkdtemp(prefix="gpumama-test-"))
    try:
        home = tmp / "home"
        ws = tmp / "ws"
        fake_dir = tmp / "fakebin"
        state_dir = tmp / "state"
        ws.mkdir(parents=True)
        fake_dir.mkdir(parents=True)
        (ws / "demo.ipynb").write_text(json.dumps(SAMPLE_NOTEBOOK), encoding="utf-8")
        (ws / "sub").mkdir()
        (ws / "sub" / "script.py").write_text("print('hi')\n", encoding="utf-8")
        fake_script = fake_dir / "fake_kaggle.py"
        fake_script.write_text(FAKE_KAGGLE_PY, encoding="utf-8")
        if os.name == "nt":
            fake_exe = fake_dir / "kaggle.cmd"
            fake_exe.write_text(FAKE_KAGGLE_CMD.format(python=sys.executable, script=fake_script), encoding="utf-8")
        else:
            fake_exe = fake_dir / "kaggle"
            fake_exe.write_text(FAKE_KAGGLE_SH.format(python=sys.executable, script=fake_script), encoding="utf-8")
            fake_exe.chmod(fake_exe.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

        env = os.environ.copy()
        env["GPU_MAMA_HOME"] = str(home)
        env["GPU_MAMA_KAGGLE_EXE"] = str(fake_exe)
        env["GPU_MAMA_KAGGLE_JSON"] = str(home / "kaggle.json")
        env["GPU_MAMA_POLL_INTERVAL"] = "0.4"
        env["KAGGLE_USERNAME"] = "testuser"
        env["KAGGLE_KEY"] = "testkey"
        env["KS_TEST_STATE"] = str(state_dir)
        env["GPU_MAMA_NOTIFY"] = "0"
        os.environ.update({k: env[k] for k in ("GPU_MAMA_HOME", "GPU_MAMA_KAGGLE_EXE", "GPU_MAMA_POLL_INTERVAL", "KAGGLE_USERNAME", "KAGGLE_KEY", "KS_TEST_STATE", "GPU_MAMA_NOTIFY")})

        from gpu_mama import config, git_ops, pipeline

        # --- config + normalization checks
        cfg = config.load_config()
        cfg.update({"setup_complete": True, "kaggle_username": "testuser", "workspace": str(ws), "default_accelerator": "gpu", "github_repo": ""})
        config.save_config(cfg)
        assert git_ops.normalize_repo("owner/repo")[1] == "https://github.com/owner/repo.git"
        assert git_ops.normalize_repo("https://github.com/owner/repo.git")[0] == "owner/repo"
        assert "***" in git_ops.sanitize("https://x-access-token:SECRET@github.com/o/r.git", "SECRET")
        assert git_ops.sanitize("token SECRET here", "SECRET") == "token *** here"
        print("[ok] config + git helpers")

        # --- git push to a local bare repo (file:// base, no network)
        git_base = tmp / "gitbase"
        bare = git_base / "owner" / "repo.git"
        bare.parent.mkdir(parents=True)
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        os.environ["GPU_MAMA_GITHUB_BASE"] = git_base.as_uri()
        git_logs = []
        res = git_ops.push_to_github(ws, "owner/repo", "main", "supersecret-token", "gpu-mama: test",
                                     ["demo.ipynb"], excludes=[".kaggle-outputs/"], log=git_logs.append)
        assert res["committed"] is True and res["branch"] == "main", res
        assert all("supersecret-token" not in line for line in git_logs), git_logs
        assert "supersecret-token" not in (ws / ".git" / "config").read_text(encoding="utf-8")
        ls = subprocess.run(["git", "ls-remote", str(bare), "refs/heads/main"], capture_output=True, text=True, check=True)
        assert "refs/heads/main" in ls.stdout
        res2 = git_ops.push_to_github(ws, "owner/repo", "main", "", "gpu-mama: test",
                                      ["demo.ipynb"], log=lambda m: None)
        assert res2["committed"] is False, res2
        del os.environ["GPU_MAMA_GITHUB_BASE"]
        print("[ok] git push (commit + push + unchanged + token never stored/logged)")

        # --- CLI end-to-end through the built zipapp
        pyz = ROOT / "release" / "gpu-mama.pyz"
        if not pyz.exists() or os.environ.get("GPU_MAMA_REBUILD_PYZ") == "1":
            subprocess.run([sys.executable, str(ROOT / "build_zipapp.py")], check=True, cwd=str(ROOT))
        proc = subprocess.run(
            [sys.executable, str(pyz), "push", "demo.ipynb", "--workspace", str(ws),
             "--accelerator", "gpu", "--no-github", "--wait", "--json"],
            capture_output=True, text=True, env=env, timeout=120,
        )
        if proc.returncode != 0:
            print("STDOUT:", proc.stdout)
            print("STDERR:", proc.stderr)
            raise AssertionError("CLI push --wait failed")
        final = json.loads(proc.stdout)
        assert final["status"] == "complete", final
        assert final["kernel_slug"] == "testuser/demo-run", final["kernel_slug"]
        out_dir = Path(final["output_dir"])
        assert final["kernel_version"] == 1, final.get("kernel_version")
        assert out_dir == ws / ".kaggle-outputs" / "demo-run" / "v1", out_dir
        assert (out_dir / "model.png").exists() and (out_dir / "run-summary.txt").exists()
        assert (out_dir / "kernel.log").exists() and "fake kaggle execution log" in (out_dir / "kernel.log").read_text(encoding="utf-8")
        latest = ws / ".kaggle-outputs" / "demo-run" / "latest"
        assert Path(final["latest_dir"]) == latest
        assert (latest / "model.png").exists() and (latest / "run-summary.txt").exists()
        summary = (out_dir / "run-summary.txt").read_text(encoding="utf-8")
        assert "demo.ipynb" in summary and "model.png" in summary and "Version:  1" in summary
        meta = json.loads((state_dir / "pushed.json").read_text(encoding="utf-8"))
        assert meta["enable_gpu"] is True and meta["enable_internet"] is True
        print("[ok] CLI push --wait + fake kaggle push/status/output")

        # --- TPU + no-internet metadata via second job (no wait), through GUI API
        from gpu_mama import gui

        httpd, _ = gui.create_server(workspace=str(ws), port=0)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % port

        def req(path, data=None):
            url = base + path
            if data is None:
                with urllib.request.urlopen(url, timeout=20) as r:
                    return r.status, r.read()
            body = json.dumps(data).encode("utf-8")
            rq = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(rq, timeout=30) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, e.read()

        code, body = req("/")
        assert code == 200 and b"GPU Mama" in body
        code, body = req("/api/files?workspace=" + urllib.parse.quote(str(ws)))
        files = json.loads(body)["files"]
        paths = sorted(f["path"] for f in files)
        assert paths == ["demo.ipynb", "sub/script.py"], paths
        code, body = req("/api/jobs", {"workspace": str(ws), "file": "sub/script.py", "accelerator": "tpu",
                                       "internet": False, "private": False, "push_github": False,
                                       "datasets": "owner/data1, owner/data2", "slug": "my-tpu-script"})
        assert code == 200, body
        job = json.loads(body)["job"]
        # wait for completion by polling API (server poller runs every 0.4s)
        deadline = time.time() + 30
        final2 = None
        while time.time() < deadline:
            code, body = req("/api/jobs?workspace=" + urllib.parse.quote(str(ws)))
            jobs = json.loads(body)["jobs"]
            final2 = next(j for j in jobs if j["id"] == job["id"])
            if final2["status"] in ("complete", "error", "cancel"):
                break
            time.sleep(0.3)
        assert final2 and final2["status"] == "complete", final2
        meta2 = json.loads((state_dir / "pushed.json").read_text(encoding="utf-8"))
        assert meta2["id"] == "testuser/my-tpu-script", meta2
        assert meta2["enable_tpu"] is True and meta2["enable_gpu"] is False, meta2
        assert meta2["enable_internet"] is False and meta2["is_private"] is False, meta2
        assert meta2["dataset_sources"] == ["owner/data1", "owner/data2"], meta2
        assert (ws / ".kaggle-outputs" / "my-tpu-script" / "v1" / "model.png").exists()
        assert (ws / ".kaggle-outputs" / "my-tpu-script" / "latest" / "model.png").exists()
        print("[ok] GUI API: files, submit TPU job, poller resumes, outputs downloaded")

        # --- error path: unsupported extension rejected
        code, body = req("/api/jobs", {"workspace": str(ws), "file": "nope.txt"})
        assert code == 400, (code, body)
        # --- jobs persisted on disk
        store = json.loads((ws / ".gpu-mama" / "jobs.json").read_text(encoding="utf-8"))
        assert len(store["jobs"]) == 2
        print("[ok] validation + persistence")
        httpd.shutdown()
        pipeline.stop_all_pollers()
        print("ALL SMOKE TESTS PASSED")
    finally:
        def _handle_remove_readonly(func, path, exc):
            try:
                os.chmod(path, stat.S_IWRITE)
                func(path)
            except Exception:
                pass

        if sys.version_info >= (3, 12):
            shutil.rmtree(tmp, onexc=_handle_remove_readonly)
        else:
            shutil.rmtree(tmp, onerror=_handle_remove_readonly)


if __name__ == "__main__":
    main()
