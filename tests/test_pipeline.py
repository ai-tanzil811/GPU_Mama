"""Tests for the pipeline: requirements.txt, versioned outputs, kernel logs, data upload,
--no-run, watch, notifications and the related CLI flags."""
import base64
import json
import time
from pathlib import Path

import pytest

from gpu_mama import cli, config, kaggle_cli, notify, ops, pipeline
from gpu_mama.pipeline import PipelineError

REQ_TEXT = "numpy==1.26.0\npandas>=2\n"


# --------------------------------------------------------------------------- unit helpers
def test_parse_kernel_version():
    assert kaggle_cli.parse_kernel_version(
        "Kernel version 7 successfully pushed. Please check progress at https://www.kaggle.com/code/a/b") == 7
    assert kaggle_cli.parse_kernel_version("kernel version 12 saved") == 12
    assert kaggle_cli.parse_kernel_version("nothing here") == 0
    assert kaggle_cli.parse_kernel_version("") == 0
    assert kaggle_cli.parse_kernel_version(None) == 0


def test_as_list_and_req_mode_helpers():
    assert pipeline._as_list(None) == []
    assert pipeline._as_list("a/b, c/d\n\ne/f") == ["a/b", "c/d", "e/f"]
    assert pipeline._as_list(["x, y", " z "]) == ["x", "y", "z"]
    assert pipeline._req_mode(None) == "auto"
    assert pipeline._req_mode("") == "auto"
    assert pipeline._req_mode(True) == "on"
    assert pipeline._req_mode(False) == "off"
    assert pipeline._req_mode("requirements") == "off"
    assert pipeline._req_mode("auto") == "auto"
    assert pipeline._req_mode("maybe") == "off"


def test_requirements_snippet_embeds_requirements():
    snippet = "\n".join(pipeline.requirements_snippet(REQ_TEXT))
    encoded = base64.b64encode(REQ_TEXT.encode("utf-8")).decode("ascii")
    assert encoded in snippet
    assert "pip" in snippet and "/kaggle/working/requirements.txt" in snippet
    # the embedded base64 really round-trips
    for line in snippet.splitlines():
        if "_ks_b64.b64decode('" in line:
            b64 = line.split("b64decode('", 1)[1].split("'", 1)[0]
            assert base64.b64decode(b64).decode("utf-8") == REQ_TEXT
            break
    else:  # pragma: no cover
        raise AssertionError("no embedded requirements in snippet")


def test_inject_requirements_script_leaves_original_untouched(tmp_path):
    src = tmp_path / "train.py"
    original = "print('hello')\n"
    src.write_text(original, encoding="utf-8")

    injected = pipeline.inject_requirements(src, ".py", REQ_TEXT)
    assert injected.startswith("# gpu-mama: install requirements.txt")
    assert injected.rstrip().endswith("print('hello')")
    assert base64.b64encode(REQ_TEXT.encode("utf-8")).decode("ascii") in injected
    # original file on disk is untouched
    assert src.read_text(encoding="utf-8") == original


def test_inject_requirements_notebook_prepends_install_cell(tmp_path):
    nb = {
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": ["# My notebook\n"]},
            {"cell_type": "code", "execution_count": 1, "metadata": {}, "outputs": [], "source": ["print(1)"]},
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    src = tmp_path / "nb.ipynb"
    original = json.dumps(nb, indent=3)
    src.write_text(original, encoding="utf-8")

    injected = pipeline.inject_requirements(src, ".ipynb", REQ_TEXT)
    parsed = json.loads(injected)
    assert len(parsed["cells"]) == 3
    first = parsed["cells"][0]
    assert first["cell_type"] == "code"
    assert first["metadata"] == {"gpu_mama": "requirements"}
    assert first["outputs"] == [] and first["execution_count"] is None
    cell_text = "".join(first["source"])
    assert base64.b64encode(REQ_TEXT.encode("utf-8")).decode("ascii") in cell_text
    assert "pip" in cell_text
    assert all(line.endswith("\n") for line in first["source"])
    # original notebook cells are preserved after the injected cell
    assert parsed["cells"][1:] == nb["cells"]
    # original file on disk is untouched
    assert src.read_text(encoding="utf-8") == original

    # a file that is not a valid notebook fails cleanly
    bad = tmp_path / "bad.ipynb"
    bad.write_text("not json", encoding="utf-8")
    with pytest.raises(ValueError):
        pipeline.inject_requirements(bad, ".ipynb", REQ_TEXT)


def test_find_requirements_prefers_file_folder_then_workspace_root(tmp_path):
    ws = tmp_path / "ws"
    (ws / "sub").mkdir(parents=True)
    source = ws / "sub" / "train.py"
    source.write_text("print(1)\n", encoding="utf-8")

    assert pipeline.find_requirements(source, ws) is None

    (ws / "requirements.txt").write_text("root-pkg\n", encoding="utf-8")
    found = pipeline.find_requirements(source, ws)
    assert found is not None and found.read_text(encoding="utf-8") == "root-pkg\n"

    (ws / "sub" / "requirements.txt").write_text("sub-pkg\n", encoding="utf-8")
    found = pipeline.find_requirements(source, ws)
    assert found is not None and found.read_text(encoding="utf-8") == "sub-pkg\n"


# --------------------------------------------------------------------------- pipeline E2E
def _run(env, file_rel="train.py", **options):
    mgr = pipeline.get_manager(env.ws, start_poller=False)
    opts = {"push_github": False}
    opts.update(options)
    job = mgr.submit(file_rel, opts)
    final = mgr.wait_for_job(job["id"], timeout=30, interval=0.05)
    assert final is not None, job
    return mgr, final


def test_pipeline_auto_injects_requirements_and_saves_versioned_outputs(configured_env):
    configured_env.write("train.py", "print('hello from train')\n")
    configured_env.write("requirements.txt", REQ_TEXT)
    mgr, final = _run(configured_env)

    assert final["status"] == "complete", final.get("error")
    assert final["kernel_slug"] == "testuser/train"
    assert final["kernel_version"] == 1
    assert final["remote_status"] == "complete"

    out_root = configured_env.ws.resolve() / ".kaggle-outputs" / "train"
    assert Path(final["output_dir"]) == out_root / "v1"
    assert Path(final["latest_dir"]) == out_root / "latest"
    v1 = out_root / "v1"
    latest = out_root / "latest"
    for folder in (v1, latest):
        assert (folder / "model.png").exists()
        assert (folder / "output.txt").read_text(encoding="utf-8").strip() == "version 1"
        assert (folder / "run-summary.txt").exists()
        assert (folder / "kernel.log").exists()
    assert "fake kaggle execution log" in (v1 / "kernel.log").read_text(encoding="utf-8")
    assert (v1 / "kernel.log").read_text(encoding="utf-8") == (latest / "kernel.log").read_text(encoding="utf-8")

    summary = (v1 / "run-summary.txt").read_text(encoding="utf-8")
    assert "Kernel:   testuser/train" in summary
    assert "Version:  1" in summary
    assert "Status:   COMPLETE" in summary
    assert "train.py" in summary
    assert "model.png" in summary and "output.txt" in summary
    assert "Installed requirements from: %s" % Path(final["requirements_file"]) in summary
    assert final["requirements_file"] == str(configured_env.ws.resolve() / "requirements.txt")
    assert set(final["files"]) >= {"model.png", "output.txt", "kernel.log", "run-summary.txt"}

    # job stores the Kaggle execution log for the Runs tab / `logs --kernel-log`
    assert "fake kaggle execution log" in final["kaggle_log"]

    # the uploaded copy got the install header, the original file did not
    pushes = configured_env.pushes()
    assert len(pushes) == 1
    uploaded_code = pushes[0]["code"]
    assert uploaded_code.startswith("# gpu-mama: install requirements.txt")
    assert "print('hello from train')" in uploaded_code
    assert base64.b64encode(REQ_TEXT.encode("utf-8")).decode("ascii") in uploaded_code
    assert (configured_env.ws / "train.py").read_text(encoding="utf-8") == "print('hello from train')\n"

    meta = pushes[0]["meta"]
    assert meta["id"] == "testuser/train"
    assert meta["code_file"] == "train.py"
    assert meta["kernel_type"] == "script" and meta["language"] == "python"
    assert meta["enable_gpu"] is True and meta["enable_tpu"] is False
    assert meta["enable_internet"] is True and meta["is_private"] is True
    assert meta["dataset_sources"] == [] and meta["model_sources"] == []
    assert "model_sources" in meta and "kernel_sources" in meta and "competition_sources" in meta

    # pipeline log mentions requirements + launch
    log_text = "\n".join(final["log"])
    assert "Will install requirements from" in log_text
    assert "Launched on Kaggle (version 1)" in log_text
    assert "Outputs saved (3 files)" in log_text


def test_pipeline_internet_off_skips_requirements(configured_env):
    configured_env.write("offline.py", "print('no net needed')\n")
    configured_env.write("requirements.txt", REQ_TEXT)
    _, final = _run(configured_env, "offline.py", internet=False)

    assert final["status"] == "complete", final.get("error")
    assert final["requirements_file"] == ""
    code = configured_env.pushes()[0]["code"]
    assert code == "print('no net needed')\n"
    assert "gpu-mama" not in code and base64.b64encode(REQ_TEXT.encode("utf-8")).decode("ascii") not in code
    meta = configured_env.pushes()[0]["meta"]
    assert meta["enable_internet"] is False
    log_text = "\n".join(final["log"])
    assert "internet is OFF - skipping pip install" in log_text
    summary = (Path(final["output_dir"]) / "run-summary.txt").read_text(encoding="utf-8")
    assert "Installed requirements" not in summary


def test_pipeline_install_requirements_off_and_on_without_file(configured_env):
    # explicit on with no requirements.txt next to the file or in the workspace root
    configured_env.write("solo/train.py", "print('solo')\n")
    _, final2 = _run(configured_env, "solo/train.py", install_requirements="on")
    assert final2["status"] == "complete", final2.get("error")
    assert final2["requirements_file"] == ""
    assert configured_env.pushes()[0]["code"] == "print('solo')\n"
    assert "no requirements.txt was found" in "\n".join(final2["log"])

    # explicit off (boolean False -> "off") never injects even though requirements.txt exists
    configured_env.write("plain.py", "print('plain')\n")
    configured_env.write("requirements.txt", REQ_TEXT)
    _, final = _run(configured_env, "plain.py", install_requirements=False)
    assert final["status"] == "complete", final.get("error")
    assert final["requirements_file"] == ""
    assert configured_env.pushes()[1]["code"] == "print('plain')\n"


def test_pipeline_uses_requirements_next_to_file(configured_env):
    configured_env.write("sub/train.py", "print('sub')\n")
    configured_env.write("sub/requirements.txt", "scikit-learn\n")
    configured_env.write("requirements.txt", "wrong-root-package\n")
    _, final = _run(configured_env, "sub/train.py")

    assert final["status"] == "complete", final.get("error")
    assert final["requirements_file"] == str(configured_env.ws.resolve() / "sub" / "requirements.txt")
    code = configured_env.pushes()[0]["code"]
    assert base64.b64encode(b"scikit-learn\n").decode("ascii") in code
    assert base64.b64encode(b"wrong-root-package\n").decode("ascii") not in code


def test_pipeline_second_run_gets_next_version_and_latest_mirrors_it(configured_env):
    configured_env.write("train.py", "print('v')\n")
    _, first = _run(configured_env)
    _, second = _run(configured_env)

    assert first["status"] == "complete" and second["status"] == "complete"
    assert first["kernel_version"] == 1 and second["kernel_version"] == 2
    assert first["kernel_slug"] == second["kernel_slug"] == "testuser/train"

    root = configured_env.ws.resolve() / ".kaggle-outputs" / "train"
    assert Path(first["output_dir"]) == root / "v1"
    assert Path(second["output_dir"]) == root / "v2"
    assert Path(second["latest_dir"]) == root / "latest"
    assert (root / "v1" / "output.txt").read_text(encoding="utf-8").strip() == "version 1"
    assert (root / "v2" / "output.txt").read_text(encoding="utf-8").strip() == "version 2"
    assert (root / "latest" / "output.txt").read_text(encoding="utf-8").strip() == "version 2"
    assert "Version:  2" in (root / "v2" / "run-summary.txt").read_text(encoding="utf-8")
    assert "Version:  1" in (root / "v1" / "run-summary.txt").read_text(encoding="utf-8")
    assert len(configured_env.pushes()) == 2


def test_pipeline_falls_back_to_previous_version_plus_one(configured_env, monkeypatch):
    """If Kaggle changes its push wording and no version can be parsed, use max(previous)+1."""
    configured_env.write("fallback.py", "print('x')\n")
    mgr = pipeline.get_manager(configured_env.ws, start_poller=False)
    # simulate an existing earlier version 4 for this kernel
    mgr.jobs.append({"id": "old-job", "file": "fallback.py", "kernel_slug": "testuser/fallback", "kernel_version": 4})
    real_parse = kaggle_cli.parse_kernel_version
    monkeypatch.setattr(kaggle_cli, "parse_kernel_version", lambda out: 0 if "successfully pushed" in str(out) else real_parse(out))
    job = mgr.submit("fallback.py", {"push_github": False})
    final = mgr.wait_for_job(job["id"], timeout=30, interval=0.05)
    assert final["status"] == "complete", final.get("error")
    assert final["kernel_version"] == 5
    assert Path(final["output_dir"]).name == "v5"


def test_pipeline_no_run_saves_version_without_outputs(configured_env):
    configured_env.write("train.py", "print('saved only')\n")
    mgr, final = _run(configured_env, no_run=True)

    assert final["status"] == "complete", final.get("error")
    assert final["remote_status"] == "saved"
    assert final["kernel_version"] == 1
    assert final["kernel_slug"] == "testuser/train"
    assert final["output_dir"] == "" and final["latest_dir"] == ""
    assert "--no-run" in configured_env.pushes()[0]["args"]
    assert "Saved kernel version 1 on Kaggle without running (--no-run)." in "\n".join(final["log"])
    assert not (configured_env.ws / ".kaggle-outputs" / "train").exists()
    # no status polling happened for a saved kernel
    assert not any(c[:2] == ["kernels", "status"] for c in configured_env.calls())

    with pytest.raises(PipelineError) as info:
        mgr.refetch(final["id"])
    assert "no outputs to fetch" in str(info.value)

    # the execution log can still be requested explicitly
    refreshed = mgr.refresh_kernel_log(final["id"])
    assert "fake kaggle execution log" in refreshed["kaggle_log"]


def test_refresh_kernel_log_errors(configured_env):
    mgr = pipeline.get_manager(configured_env.ws, start_poller=False)
    with pytest.raises(PipelineError):
        mgr.refresh_kernel_log("no-such-job")
    mgr.jobs.append({"id": "never-launched", "file": "a.py", "status": "error", "kernel_slug": "", "log": []})
    with pytest.raises(PipelineError) as info:
        mgr.refresh_kernel_log("never-launched")
    assert "never launched" in str(info.value)


def test_pipeline_local_dataset_auto_upload_and_attach(configured_env):
    configured_env.write("data/train/x.csv", "x,y\n1,2\n")
    configured_env.write("data/train/y.csv", "z\n")
    configured_env.write("train.py", "print('use the data')\n")

    _, final = _run(configured_env, local_datasets=["data/train"])
    assert final["status"] == "complete", final.get("error")
    assert final["uploaded_datasets"] == ["testuser/train-data"]
    assert "testuser/train-data" in configured_env.datasets()
    # metadata staged for the upload is gone again
    assert not (configured_env.ws / "data" / "train" / "dataset-metadata.json").exists()

    meta = configured_env.pushes()[0]["meta"]
    assert meta["dataset_sources"] == ["testuser/train-data"]
    log_text = "\n".join(final["log"])
    assert "Uploading local data folder 'data/train'" in log_text
    assert "[data] Dataset is ready: testuser/train-data" in log_text
    assert "Attached datasets: testuser/train-data" in log_text
    summary = (Path(final["output_dir"]) / "run-summary.txt").read_text(encoding="utf-8")
    assert "Uploaded datasets: testuser/train-data" in summary


def test_pipeline_local_dataset_failure_aborts_run(configured_env):
    configured_env.write("data/train/x.csv", "x\n")
    configured_env.write("train.py", "print('x')\n")
    configured_env.fail_dataset_upload(True)

    _, final = _run(configured_env, local_datasets=["data/train"])
    assert final["status"] == "error"
    assert "Uploading local data folder 'data/train' failed" in final["error"]
    assert configured_env.pushes() == []
    assert not (configured_env.ws / "data" / "train" / "dataset-metadata.json").exists()


def test_pipeline_metadata_model_sources_tpu_timeout_and_slug(configured_env):
    configured_env.write("train.py", "print('tpu')\n")
    _, final = _run(
        configured_env,
        accelerator="tpu",
        internet=False,
        private=False,
        title="My Custom Run",
        slug="custom-kernel",
        datasets="owner/d1, owner/d2",
        competitions=["titanic"],
        kernel_sources=["owner/src-kernel"],
        model_sources=["owner/model/pt/1"],
        machine_shape="TpuV5E8",
        timeout_seconds=3600,
    )
    assert final["status"] == "complete", final.get("error")
    push = configured_env.pushes()[0]
    meta = push["meta"]
    assert meta["id"] == "testuser/custom-kernel"
    assert meta["title"] == "My Custom Run"
    assert meta["enable_tpu"] is True and meta["enable_gpu"] is False
    assert meta["enable_internet"] is False and meta["is_private"] is False
    assert meta["machine_shape"] == "TpuV5E8"
    assert meta["dataset_sources"] == ["owner/d1", "owner/d2"]
    assert meta["competition_sources"] == ["titanic"]
    assert meta["kernel_sources"] == ["owner/src-kernel"]
    assert meta["model_sources"] == ["owner/model/pt/1"]
    assert push["args"][push["args"].index("--timeout") + 1] == "3600"
    assert "--no-run" not in push["args"]
    assert Path(final["output_dir"]).name == "v1"
    assert final["url"] == "https://www.kaggle.com/code/testuser/custom-kernel"


def test_pipeline_default_title_for_short_file_name(configured_env):
    configured_env.write("a.py", "print('a')\n")
    _, final = _run(configured_env, "a.py")
    assert final["status"] == "complete", final.get("error")
    meta = configured_env.pushes()[0]["meta"]
    assert meta["title"] == "a run"
    assert meta["id"] == "testuser/a-run"


def test_pipeline_validation_errors(configured_env):
    configured_env.write("notes.txt", "not code")
    mgr = pipeline.get_manager(configured_env.ws, start_poller=False)
    with pytest.raises(PipelineError):
        mgr.submit("notes.txt", {})
    with pytest.raises(PipelineError):
        mgr.submit("missing.py", {})
    with pytest.raises(PipelineError):
        mgr.submit("", {})
    with pytest.raises(PipelineError):
        mgr.submit("../outside.py", {})
    with pytest.raises(PipelineError):
        mgr.submit("notes.txt", {"accelerator": "quantum"})


def test_pipeline_completion_notifies_when_enabled(configured_env, monkeypatch):
    configured_env.write("train.py", "print('ding')\n")
    configured_env.setup(notify=True)
    monkeypatch.delenv("GPU_MAMA_NOTIFY", raising=False)
    calls = []
    monkeypatch.setattr(pipeline.notify, "notify", lambda title, message, sound=True: calls.append((title, message)) or True)

    _, final = _run(configured_env)
    assert final["status"] == "complete", final.get("error")
    titles = [t for t, _ in calls]
    assert "GPU Mama: run complete" in titles, calls
    msg = [m for t, m in calls if t == "GPU Mama: run complete"][0]
    assert "train.py" in msg and "output" in msg


def test_pipeline_failure_notifies_when_enabled(configured_env, monkeypatch):
    configured_env.write("train.py", "print('boom')\n")
    configured_env.setup(notify=True)
    monkeypatch.delenv("GPU_MAMA_NOTIFY", raising=False)
    calls = []
    monkeypatch.setattr(pipeline.notify, "notify", lambda title, message, sound=True: calls.append((title, message)) or True)

    _, final = _run(configured_env, local_datasets=["data/missing"])
    assert final["status"] == "error"
    assert any(t == "GPU Mama: run failed" for t, _ in calls), calls


def test_notify_enabled_respects_env_and_config(configured_env, monkeypatch):
    assert notify.enabled() is False  # conftest sets GPU_MAMA_NOTIFY=0
    monkeypatch.delenv("GPU_MAMA_NOTIFY", raising=False)
    assert notify.enabled() is True  # default config notify=True
    configured_env.setup(notify=False)
    assert notify.enabled() is False
    configured_env.setup(notify=True)
    monkeypatch.setenv("GPU_MAMA_NOTIFY", "off")
    assert notify.enabled() is False
    monkeypatch.setenv("GPU_MAMA_NOTIFY", "1")
    assert notify.enabled() is True


# --------------------------------------------------------------------------- CLI flags
def test_cli_push_no_requirements_then_requirements_wait_json(capsys, configured_env):
    original = "print('cli run')\n"
    configured_env.write("train.py", original)
    configured_env.write("requirements.txt", REQ_TEXT)

    rc = cli.main(["push", "train.py", "--workspace", str(configured_env.ws), "--no-github",
                   "--no-requirements", "--wait", "--json"])
    assert rc == 0
    first = json.loads(capsys.readouterr().out)
    assert first["status"] == "complete", first
    assert first["requirements_file"] == ""
    assert first["kernel_version"] == 1
    assert configured_env.pushes()[0]["code"] == original
    assert Path(first["output_dir"]).name == "v1"

    rc = cli.main(["push", "train.py", "--workspace", str(configured_env.ws), "--no-github",
                   "--requirements", "--wait", "--json"])
    assert rc == 0
    second = json.loads(capsys.readouterr().out)
    assert second["status"] == "complete", second
    assert second["requirements_file"].endswith("requirements.txt")
    assert second["kernel_version"] == 2
    assert configured_env.pushes()[1]["code"].startswith("# gpu-mama: install requirements.txt")
    assert Path(second["output_dir"]).name == "v2"
    assert Path(second["latest_dir"]).exists()

    # status / logs / fetch / watch are wired to the same store
    rc = cli.main(["status", "--workspace", str(configured_env.ws)])
    assert rc == 0
    status_out = capsys.readouterr().out
    assert second["id"] in status_out and "v2" in status_out and "testuser/train" in status_out

    rc = cli.main(["logs", second["id"], "--workspace", str(configured_env.ws), "--kernel-log", "--cached", "--json"])
    assert rc == 0
    logged = json.loads(capsys.readouterr().out)
    assert "fake kaggle execution log" in logged["kaggle_log"]

    rc = cli.main(["logs", second["id"], "--workspace", str(configured_env.ws)])
    assert rc == 0
    assert "Outputs saved" in capsys.readouterr().out

    rc = cli.main(["fetch", "--workspace", str(configured_env.ws)])
    assert rc == 0
    assert "complete" in capsys.readouterr().out

    rc = cli.main(["watch", "--workspace", str(configured_env.ws), "--once", "--quiet"])
    assert rc == 0


def test_cli_push_no_run_and_local_data(capsys, configured_env):
    configured_env.write("train.py", "print('saved')\n")
    configured_env.write("data/train/x.csv", "x\n")

    rc = cli.main(["push", "train.py", "--workspace", str(configured_env.ws), "--no-github",
                   "--no-run", "--local-data", "data/train", "--json"])
    assert rc == 0
    queued = json.loads(capsys.readouterr().out)
    assert queued["status"] == "queued"
    assert queued["options"]["no_run"] is True
    assert queued["options"]["local_datasets"] == ["data/train"]

    # wait for the background thread through the normal poller helper
    mgr = pipeline.get_manager(configured_env.ws, start_poller=False)
    final = mgr.wait_for_job(queued["id"], timeout=30, interval=0.05)
    assert final["status"] == "complete", final.get("error")
    assert final["remote_status"] == "saved"
    assert final["uploaded_datasets"] == ["testuser/train-data"]
    push = configured_env.pushes()[0]
    assert "--no-run" in push["args"]
    assert push["meta"]["dataset_sources"] == ["testuser/train-data"]
    assert final["output_dir"] == ""


def test_cli_logs_refresh_kernel_log_contacts_kaggle(capsys, configured_env):
    configured_env.write("train.py", "print('logs')\n")
    mgr, final = _run(configured_env)
    # wipe the cached log, then ask the CLI to refresh it from Kaggle
    mgr._set(final["id"], kaggle_log="")
    configured_env.state.joinpath("calls.jsonl").write_text("", encoding="utf-8")
    rc = cli.main(["logs", final["id"], "--workspace", str(configured_env.ws), "--kernel-log"])
    assert rc == 0
    assert "fake kaggle execution log" in capsys.readouterr().out
    assert ["kernels", "logs", "testuser/train"] in configured_env.calls()
    assert "fake kaggle execution log" in mgr.get_job(final["id"])["kaggle_log"]
