"""Headless Textual TUI tests: onboarding wizard, dashboard push flow, toolbox forms, settings.

These run the real app with `App.run_test()` against the fake Kaggle CLI from conftest.py, so no
network is touched and no real Kaggle run is started.
"""
import asyncio
import json
import time

from textual.widgets import ListView, Markdown, RichLog, Select, Static, Switch, TabbedContent, TabPane

from gpu_mama import config, kaggle_cli, ops, pipeline, profile
from gpu_mama.tui.app import GUIDE_MD, GpuMamaApp, MainScreen
from gpu_mama.tui.dialogs import ConfirmScreen, SettingsScreen
from gpu_mama.tui.onboarding import OnboardingScreen

NOTEBOOK = {
    "cells": [
        {"cell_type": "code", "execution_count": 1, "metadata": {}, "outputs": [], "source": ["print('hello')"]}
    ],
    "metadata": {},
    "nbformat": 4,
    "nbformat_minor": 5,
}


async def _wait_for(pilot, predicate, timeout=10.0, label="condition"):
    deadline = time.time() + timeout
    while True:
        # always let the UI process pending messages before evaluating
        await pilot.pause()
        await asyncio.sleep(0.02)
        if predicate():
            return
        if time.time() >= deadline:
            raise AssertionError("Timed out waiting for %s" % label)


def _text(widget):
    return str(widget.render())


def _log_text(rich_log):
    """Plain text of a RichLog: its lines are Strips (lists of Rich segments)."""
    lines = []
    for line in rich_log.lines:
        if hasattr(line, "text"):
            lines.append(str(line.text))
        else:
            lines.append("".join(getattr(seg, "text", str(seg)) for seg in line))
    return "\n".join(lines)


# --------------------------------------------------------------------------- onboarding wizard
def test_onboarding_wizard_creates_config_and_enters_main(fake_env, monkeypatch):
    fake_env.write("demo.py", "print('hi')\n")
    fake_env.write("nb.ipynb", NOTEBOOK)
    calls = []

    def fake_validate(username, key, timeout=20):
        calls.append((username, key))
        return "ok", "Kaggle credentials verified for %s." % username

    monkeypatch.setattr(kaggle_cli, "validate_credentials", fake_validate)

    async def scenario():
        app = GpuMamaApp(workspace=str(fake_env.ws))
        async with app.run_test(size=(150, 48)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen, OnboardingScreen), type(app.screen)
            ob = app.screen
            assert ob.step == 0
            # the welcome step shows the pixel-art banner / rocket and the maker's bio
            assert "Ashraful Islam Tanzil" in ob.query_one("#step-0").query_one(Markdown).source

            # 0 -> 1
            ob.query_one("#ob-next").press()
            await pilot.pause()
            assert ob.step == 1

            # missing username -> friendly error, stays on step 1, no network call
            ob.query_one("#ob-username").value = ""
            ob.query_one("#ob-key").value = ""
            ob.query_one("#ob-next").press()
            await pilot.pause()
            assert ob.step == 1
            assert "Kaggle username is required" in _text(ob.query_one("#ob-status"))
            assert calls == []

            # username but empty key -> friendly error
            ob.query_one("#ob-username").value = "testuser"
            ob.query_one("#ob-next").press()
            await pilot.pause()
            assert ob.step == 1
            assert "API key is required" in _text(ob.query_one("#ob-status"))
            assert calls == []

            # fill credentials: verify worker runs in a thread and advances to step 2
            ob.query_one("#ob-key").value = "testkey"
            ob.query_one("#ob-next").press()
            await _wait_for(pilot, lambda: ob.step == 2, label="credential verification")
            assert calls == [("testuser", "testkey")]
            assert ob.query_one("#ob-next").disabled is False

            # invalid workspace -> error, then valid workspace -> step 3
            bad_ws = str(fake_env.tmp_path / "does-not-exist")
            ob.query_one("#ob-workspace").value = bad_ws
            ob.query_one("#ob-next").press()
            await pilot.pause()
            assert ob.step == 2
            assert "does not exist" in _text(ob.query_one("#ob-status"))

            ob.query_one("#ob-workspace").value = str(fake_env.ws)
            ob.query_one("#ob-outputs").value = ".kaggle-outputs"
            ob.query_one("#ob-next").press()
            await pilot.pause()
            assert ob.step == 3

            # skip GitHub
            ob.query_one("#ob-skip").press()
            await pilot.pause()
            assert ob.step == 4
            summary = _text(ob.query_one("#ob-summary"))
            assert "Ready for launch" in summary and "testuser" in summary
            assert str(fake_env.ws.resolve()) in summary

            # pick TPU as the default accelerator and finish
            ob.query_one("#ob-acc-tpu").press()
            await pilot.pause()
            assert ob.accel == "tpu"
            ob.query_one("#ob-next").press()
            await _wait_for(pilot, lambda: isinstance(app.screen, MainScreen), label="main screen after onboarding")

            # config + credentials persisted
            cfg = config.load_config()
            assert cfg["setup_complete"] is True
            assert cfg["workspace"] == str(fake_env.ws.resolve())
            assert cfg["kaggle_username"] == "testuser"
            assert cfg["default_accelerator"] == "tpu"
            assert cfg["github_repo"] == ""
            assert cfg["notify"] is True and cfg["install_requirements"] is True
            creds = config.get_kaggle_creds()
            assert creds and creds["username"] == "testuser" and creds["key"] == "testkey"
            saved = json.loads((fake_env.home / "kaggle.json").read_text(encoding="utf-8"))
            assert saved == {"username": "testuser", "key": "testkey"}

            # main dashboard loaded
            ms = app.screen
            assert app.manager is not None and app.manager.workspace == fake_env.ws.resolve()
            await _wait_for(pilot, lambda: len(ms.files) == 2 and len(ms._filtered_files) == 2, label="workspace files")
            assert sorted(f["path"] for f in ms.files) == ["demo.py", "nb.ipynb"]
            await _wait_for(pilot, lambda: len(ms.query_one("#file-list", ListView).children) == 2, label="file list mounted")
            # files are listed newest-first and the first one is selected automatically
            assert ms.selected_file == ms.files[0]["path"]
            assert ms.selected_file in _text(ms.query_one("#selected-file"))
            assert ms.accel == "tpu"  # default from onboarding

            # five tabs, About + Guide markdown populated
            panes = ms.query(TabPane)
            assert len(list(panes)) == 5
            about_md = ms.query_one("#about-md", Markdown).source
            assert "Ashraful Islam Tanzil" in about_md and "aitanzil.me" in about_md
            assert ms.query_one("#guide-md", Markdown).source == GUIDE_MD
            assert "GPU Mama" in profile.short_bio() or "Ashraful" in profile.author_line()

    asyncio.run(scenario())


# --------------------------------------------------------------------------- main dashboard
def test_main_push_run_flow_shows_outputs_logs_and_refetch(fake_env):
    fake_env.setup()
    fake_env.write("demo.py", "print('hi from tui')\n")
    fake_env.write("nb.ipynb", NOTEBOOK)

    async def scenario():
        app = GpuMamaApp()
        async with app.run_test(size=(150, 48)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen, MainScreen), type(app.screen)
            ms = app.screen
            await _wait_for(
                pilot,
                lambda: len(ms.files) == 2 and len(ms.query_one("#file-list", ListView).children) == 2,
                label="file list",
            )
            assert ms.accel == "gpu"

            # configure the run form
            ms.query_one("#acc-none").press()
            await pilot.pause()
            assert ms.accel == "none"
            ms.query_one("#in-title").value = "Demo TUI Push"
            ms.query_one("#in-slug").value = "demo-tui"
            ms.query_one("#in-datasets").value = "owner/d1, owner/d2"
            ms.query_one("#in-model-sources").value = "owner/m/pt/1"
            ms.query_one("#in-machine-shape").value = "CpuOnly"
            ms.selected_file = "demo.py"

            ms.query_one("#btn-push").press()
            await pilot.pause()
            await _wait_for(pilot, lambda: bool(ms.selected_job_id), label="job queued")
            job_id = ms.selected_job_id
            job = app.manager.get_job(job_id)
            assert job["file"] == "demo.py"
            opts = job["options"]
            assert opts["title"] == "Demo TUI Push"
            assert opts["slug"] == "demo-tui"
            assert opts["accelerator"] == "none"
            assert opts["datasets"] == ["owner/d1", "owner/d2"]
            assert opts["model_sources"] == ["owner/m/pt/1"]
            assert opts["machine_shape"] == "CpuOnly"
            assert opts["no_run"] is False
            assert opts["install_requirements"] == "auto"
            # jumps to the Runs tab and clears title/slug for the next run
            assert ms.query_one("#tabs", TabbedContent).active == "tab-runs"
            assert ms.query_one("#in-title").value == "" and ms.query_one("#in-slug").value == ""

            # drive the fake Kaggle job to completion
            deadline = time.time() + 25
            while time.time() < deadline:
                job = app.manager.get_job(job_id)
                if job["status"] == "running":
                    app.manager.check_job(job_id)
                    job = app.manager.get_job(job_id)
                if job["status"] in pipeline.TERMINAL_STATUSES:
                    break
                await asyncio.sleep(0.05)
                await pilot.pause()
            assert job["status"] == "complete", job.get("error")
            assert job["kernel_slug"] == "testuser/demo-tui"
            assert job["kernel_version"] == 1
            assert (fake_env.ws.resolve() / ".kaggle-outputs" / "demo-tui" / "v1" / "model.png").exists()
            assert (fake_env.ws.resolve() / ".kaggle-outputs" / "demo-tui" / "latest" / "model.png").exists()

            # the Runs tab shows the finished job, its outputs and both logs
            ms.refresh_jobs()
            await _wait_for(pilot, lambda: "COMPLETE" in _text(ms.query_one("#job-title")), label="job detail")
            title = _text(ms.query_one("#job-title"))
            assert job_id in title and "demo.py" in title
            meta = _text(ms.query_one("#job-meta"))
            assert "testuser/demo-tui v1" in meta
            assert "Outputs:" in meta and str((fake_env.ws / ".kaggle-outputs" / "demo-tui" / "v1").resolve()) in meta
            await _wait_for(pilot, lambda: "fake kaggle execution log" in _log_text(ms.query_one("#job-klog", RichLog)), label="kernel log view")
            assert "Outputs saved" in _log_text(ms.query_one("#job-log", RichLog))
            # no GitHub repo configured -> the GitHub switch is hidden/off, so the push is skipped
            assert "GitHub push disabled for this run." in _log_text(ms.query_one("#job-log", RichLog))
            assert ms.query_one("#btn-job-klog").disabled is False
            assert ms.query_one("#btn-job-refetch").disabled is False
            assert ms.query_one("#btn-job-open").disabled is False
            assert ms.query_one("#btn-job-web").disabled is False

            # "Kernel log" button refreshes the Kaggle execution log
            logs_before = sum(1 for c in fake_env.calls() if c[:2] == ["kernels", "logs"])
            ms.query_one("#btn-job-klog").press()
            await _wait_for(
                pilot,
                lambda: sum(1 for c in fake_env.calls() if c[:2] == ["kernels", "logs"]) > logs_before,
                label="kernel log refresh call",
            )

            # "Re-fetch outputs" downloads them again
            outputs_before = sum(1 for c in fake_env.calls() if c[:2] == ["kernels", "output"])
            ms.query_one("#btn-job-refetch").press()
            await pilot.pause()

            async def refetched():
                cur = app.manager.get_job(job_id)
                if cur["status"] == "running":
                    app.manager.check_job(job_id)
                cur = app.manager.get_job(job_id)
                return cur["status"] == "complete" and \
                    sum(1 for c in fake_env.calls() if c[:2] == ["kernels", "output"]) > outputs_before

            deadline = time.time() + 15
            ok = False
            while time.time() < deadline:
                if await refetched():
                    ok = True
                    break
                await asyncio.sleep(0.05)
                await pilot.pause()
            assert ok, "re-fetch did not download outputs again"

    asyncio.run(scenario())


def test_push_form_validates_and_shows_errors(fake_env):
    fake_env.setup()
    fake_env.write("demo.py", "print('hi')\n")

    async def scenario():
        app = GpuMamaApp()
        async with app.run_test(size=(150, 48)) as pilot:
            await pilot.pause()
            ms = app.screen
            await _wait_for(pilot, lambda: len(ms.files) == 1, label="file list")
            ms.selected_file = None
            ms.query_one("#btn-push").press()
            await pilot.pause()
            err = ms.query_one("#push-error", Static)
            assert "hidden" not in err.classes
            assert "Choose a notebook or script first" in _text(err)

            ms.selected_file = "demo.py"
            ms.query_one("#in-timeout").value = "soon"
            ms.query_one("#btn-push").press()
            await pilot.pause()
            assert "positive number of seconds" in _text(err)
            assert app.manager.list_jobs() == []

    asyncio.run(scenario())


# --------------------------------------------------------------------------- toolbox + settings
def test_toolbox_forms_run_ops_confirm_delete_and_settings(fake_env):
    fake_env.setup()
    fake_env.write("data/train/x.csv", "x\n")

    async def scenario():
        app = GpuMamaApp()
        async with app.run_test(size=(150, 48)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen, MainScreen)
            ms = app.screen

            # switch to the Toolbox tab like a user would (a hidden RichLog defers writes until visible)
            ms._activate_tab("tab-toolbox")
            await pilot.pause()
            assert ms.query_one("#tabs", TabbedContent).active == "tab-toolbox"

            # ---- default toolbox: first Kernels op (kernels.list) gets a generated form
            await _wait_for(
                pilot,
                lambda: ms._current_op is not None and ms._current_op.id == "kernels.list" and len(ms.query_one("#op-fields").children) > 0,
                label="first op form",
            )
            assert ms.query_one("#opf-mine", Switch) is not None
            assert ms.query_one("#opf-search").value == ""
            assert ms.query_one("#btn-op-run").disabled is False
            assert "List / search kernels" in _text(ms.query_one("#op-title"))

            # run it from the form
            ms.query_one("#opf-mine", Switch).value = True
            ms.query_one("#opf-search").value = "llm"
            ms.query_one("#btn-op-run").press()
            await _wait_for(
                pilot,
                lambda: (not ms._op_running) and "Done" in _text(ms.query_one("#op-status")),
                label="kernels.list form run",
            )
            assert fake_env.calls()[-1] == ["kernels", "list", "--mine", "--search", "llm"]
            assert "fake kaggle ok: kernels list --mine --search llm" in _log_text(ms.query_one("#op-output", RichLog))

            # ---- switching category rebuilds the op list; select-with-blank fields mount cleanly
            cat = ms.query_one("#op-category", Select)
            cat.value = "Datasets"
            await _wait_for(
                pilot,
                lambda: all(o.category == "Datasets" for o in ms._op_list) and ms._current_op is not None
                and ms._current_op.id == "datasets.list" and _has_widget(ms, "#opf-file_type"),
                label="datasets category",
            )
            file_type = ms.query_one("#opf-file_type")
            assert isinstance(file_type, Select)
            assert isinstance(ms.query_one("#opf-sort_by"), Select)

            # ---- handler op: datasets.upload runs in a worker thread
            await ms._build_op_form(ops.op_by_id("datasets.upload"))
            await pilot.pause()
            assert ms._current_op.id == "datasets.upload"
            ms.query_one("#opf-folder").value = "data/train"
            ms.query_one("#btn-op-run").press()
            await _wait_for(
                pilot,
                lambda: (not ms._op_running) and "Done" in _text(ms.query_one("#op-status")),
                label="datasets.upload run",
            )
            assert "testuser/train-data" in fake_env.datasets()
            assert not (fake_env.ws / "data" / "train" / "dataset-metadata.json").exists()
            assert "Dataset is ready: testuser/train-data" in _log_text(ms.query_one("#op-output", RichLog))

            # ---- dangerous op asks for confirmation first
            await ms._build_op_form(ops.op_by_id("kernels.delete"))
            await pilot.pause()
            ms.query_one("#opf-kernel").value = "owner/victim"
            ms.query_one("#btn-op-run").press()
            await pilot.pause()
            assert isinstance(app.screen, ConfirmScreen), type(app.screen)
            assert not any(c[:2] == ["kernels", "delete"] for c in fake_env.calls())
            app.screen.query_one("#confirm-cancel").press()
            await pilot.pause()
            assert isinstance(app.screen, MainScreen)
            assert not any(c[:2] == ["kernels", "delete"] for c in fake_env.calls())
            assert app.screen is ms

            # ---- Settings modal: toggle notifications + requirements off and save
            ms.query_one("#btn-settings").press()
            await pilot.pause()
            assert isinstance(app.screen, SettingsScreen), type(app.screen)
            settings = app.screen
            assert settings.query_one("#set-notify", Switch).value is True
            assert settings.query_one("#set-req", Switch).value is True
            settings.query_one("#set-notify", Switch).value = False
            settings.query_one("#set-req", Switch).value = False
            settings.query_one("#set-save").press()
            await _wait_for(pilot, lambda: isinstance(app.screen, MainScreen), label="settings closed")
            await pilot.pause()
            cfg = config.load_config()
            assert cfg["notify"] is False and cfg["install_requirements"] is False
            assert cfg["setup_complete"] is True and cfg["kaggle_username"] == "testuser"
            assert ms.query_one("#sw-req", Switch).value is False
            # credentials survive a settings save with a blank key field
            creds = config.get_kaggle_creds()
            assert creds and creds["key"] == "testkey"

            # ---- settings validation: bad workspace keeps the modal open with an error
            ms.action_settings()
            await pilot.pause()
            assert isinstance(app.screen, SettingsScreen)
            app.screen.query_one("#set-workspace").value = str(fake_env.tmp_path / "missing-ws")
            app.screen.query_one("#set-save").press()
            await pilot.pause()
            assert isinstance(app.screen, SettingsScreen)
            assert "does not exist" in _text(app.screen.query_one("#set-error"))
            app.screen.query_one("#set-cancel").press()
            await pilot.pause()
            assert isinstance(app.screen, MainScreen)

    asyncio.run(scenario())


def _has_widget(screen, selector):
    try:
        screen.query_one(selector)
        return True
    except Exception:
        return False
