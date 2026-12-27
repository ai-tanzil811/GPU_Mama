"""Tests for the Kaggle Toolbox catalog, dataset upload helper and `gpu-mama op` CLI."""
import json
from pathlib import Path

import pytest

from gpu_mama import cli, ops
from gpu_mama.ops import OpError

CTX = {
    "workspace": Path("/work/ws"),
    "outputs_root": Path("/work/ws/.kaggle-outputs"),
    "username": "owner",
}


def _argvs(op_id, values, ctx=None):
    op = ops.op_by_id(op_id)
    return op.build(dict(values), dict(ctx or CTX))


# --------------------------------------------------------------------------- catalog
def test_catalog_is_well_formed_and_unique():
    ids = [op.id for op in ops.OPS]
    assert len(ids) == len(set(ids))
    assert len(ops.OPS) >= 40
    assert ops.CATEGORIES == ["Kernels", "Datasets", "Competitions", "Models", "Account & search"]
    for op in ops.OPS:
        assert op.title and op.description, op.id
        assert op.category in ops.CATEGORIES, op.id
        assert op.build is not None or op.handler, op.id
        field_names = [f.name for f in op.fields]
        assert len(field_names) == len(set(field_names)), op.id
        for f in op.fields:
            assert f.kind in ("text", "password", "switch", "select"), (op.id, f.name)
            if f.kind == "select":
                assert f.choices, (op.id, f.name)
    # every category has at least one op and ops_in/op_by_id agree
    for cat in ops.CATEGORIES:
        in_cat = ops.ops_in(cat)
        assert in_cat and all(o.category == cat for o in in_cat)
    assert ops.op_by_id("kernels.logs").id == "kernels.logs"
    with pytest.raises(OpError):
        ops.op_by_id("does.not.exist")


def test_every_op_builds_or_validates_with_dummy_values():
    """Each non-handler op either builds an argv or raises a clean OpError when fields are missing."""
    ctx = dict(CTX)
    for op in ops.OPS:
        if op.handler:
            continue
        values = {}
        for f in op.fields:
            if f.required:
                values[f.name] = "value"
        argv = op.build(dict(values), dict(ctx))
        assert isinstance(argv, list) and argv, op.id
        assert all(isinstance(a, str) for a in argv), op.id


def test_dangerous_ops_require_confirmation_and_have_no_extra_args():
    for op_id in ("kernels.delete", "datasets.delete"):
        op = ops.op_by_id(op_id)
        assert op.confirm is True and op.danger is True and op.extra_args is False
    assert ops.op_by_id("raw").extra_args is False
    # builders force -y so a delete can never hang on an interactive prompt
    assert _argvs("kernels.delete", {"kernel": "owner/k"}) == ["kernels", "delete", "owner/k", "-y"]
    assert _argvs("datasets.delete", {"dataset": "owner/d"}) == ["datasets", "delete", "owner/d", "-y"]


# --------------------------------------------------------------------------- builders
@pytest.mark.parametrize(
    "op_id,values,expected",
    [
        ("kernels.status", {"kernel": "owner/k"}, ["kernels", "status", "owner/k"]),
        ("kernels.files", {"kernel": "owner/k"}, ["kernels", "files", "owner/k"]),
        ("kernels.logs", {"kernel": "owner/k"}, ["kernels", "logs", "owner/k"]),
        ("kernels.logs", {"kernel": "owner/k", "follow": True}, ["kernels", "logs", "owner/k", "-f"]),
        ("kernels.topics", {"kernel": "owner/k"}, ["kernels", "topics", "owner/k"]),
        ("kernels.init", {}, ["kernels", "init", "-p", str(Path("/work/ws"))]),
        ("kernels.init", {"path": "sub"}, ["kernels", "init", "-p", "sub"]),
        ("kernels.output", {"kernel": "owner/my-k"},
         ["kernels", "output", "owner/my-k", "-p", str(Path("/work/ws/.kaggle-outputs") / "my-k" / "manual")]),
        ("kernels.output", {"kernel": "owner/my-k", "path": "out", "file_pattern": r"\.csv$", "force": True},
         ["kernels", "output", "owner/my-k", "-p", "out", "--file-pattern", r"\.csv$", "-o"]),
        ("kernels.pull", {"kernel": "owner/my-k"},
         ["kernels", "pull", "owner/my-k", "-p", str(Path("/work/ws/downloads/kernels/my-k"))]),
        ("kernels.pull", {"kernel": "owner/my-k", "path": "here", "metadata": True},
         ["kernels", "pull", "owner/my-k", "-p", "here", "-m"]),
        ("kernels.push", {"path": "k/kernel", "accelerator": "NvidiaTeslaT4", "timeout": "3600", "no_run": True},
         ["kernels", "push", "-p", str((Path("/work/ws") / "k" / "kernel").resolve()),
          "--accelerator", "NvidiaTeslaT4", "--timeout", "3600", "--no-run"]),
        ("datasets.list", {"mine": True, "search": "cats", "file_type": "csv", "page_size": "50"},
         ["datasets", "list", "--mine", "--search", "cats", "--file-type", "csv", "--page-size", "50"]),
        ("datasets.files", {"dataset": "owner/d"}, ["datasets", "files", "owner/d"]),
        ("datasets.download", {"dataset": "owner/d", "file_name": "a.csv", "unzip": True, "force": True},
         ["datasets", "download", "owner/d", "-p", str(Path("/work/ws/downloads/datasets/d")),
          "-f", "a.csv", "--unzip", "-o"]),
        ("datasets.version", {"path": "ds", "message": "v2 notes", "dir_mode": "zip"},
         ["datasets", "version", "-p", "ds", "-m", "v2 notes", "-r", "zip"]),
        ("datasets.create", {"path": "ds", "public": True}, ["datasets", "create", "-p", "ds", "--public"]),
        ("datasets.metadata", {"dataset": "owner/d", "update": True},
         ["datasets", "metadata", "owner/d", "-p", str(Path("/work/ws")), "--update"]),
        ("datasets.status", {"dataset": "owner/d"}, ["datasets", "status", "owner/d"]),
        ("datasets.topics", {"dataset": "owner/d"}, ["datasets", "topics", "owner/d"]),
        ("competitions.list", {"group": "entered", "category": "featured", "search": "tab", "page_size": "10"},
         ["competitions", "list", "--group", "entered", "--category", "featured", "-s", "tab", "--page-size", "10"]),
        ("competitions.files", {"competition": "titanic"}, ["competitions", "files", "titanic"]),
        ("competitions.download", {"competition": "titanic", "unzip": True},
         ["competitions", "download", "titanic", "-p", str(Path("/work/ws/downloads/competitions/titanic")), "--unzip"]),
        ("competitions.submit", {"competition": "titanic", "message": "baseline", "file_name": "submission.csv",
                                 "wait": "600", "poll_interval": "30", "sandbox": True},
         ["competitions", "submit", "titanic", "-m", "baseline", "-f", "submission.csv", "--wait", "600",
          "--poll-interval", "30", "--sandbox"]),
        ("competitions.submit", {"competition": "titanic", "message": "from kernel", "kernel": "owner/k",
                                 "version": "3"},
         ["competitions", "submit", "titanic", "-m", "from kernel", "-k", "owner/k", "-v", "3"]),
        ("competitions.submissions", {"competition": "titanic"}, ["competitions", "submissions", "titanic"]),
        ("competitions.submission", {"submission_ref": "12345"}, ["competitions", "submission", "12345"]),
        ("competitions.leaderboard", {"competition": "titanic", "show": True, "download": True, "public": True},
         ["competitions", "leaderboard", "titanic", "-s", "-d", "--public", "-p",
          str(Path("/work/ws/downloads/competitions/titanic"))]),
        ("competitions.submission-download", {"submission_id": "12345", "path": "dl", "force": True},
         ["competitions", "submission-download", "12345", "-p", "dl", "-o"]),
        ("competitions.submission-limits", {"competition": "titanic"},
         ["competitions", "submission-limits", "titanic"]),
        ("competitions.team-submissions", {"team_id": "99"}, ["competitions", "team-submissions", "99"]),
        ("models.list", {"search": "llama"}, ["models", "list", "--search", "llama"]),
        ("models.get", {"model": "owner/m", "path": "here"}, ["models", "get", "owner/m", "-p", "here"]),
        ("models.variations.list", {"model_instance": "owner/m", "page_size": "5"},
         ["models", "variations", "list", "owner/m", "--page-size", "5"]),
        ("models.variations.files", {"model_instance": "owner/m/pt/1"},
         ["models", "variations", "files", "owner/m/pt/1"]),
        ("models.variations.versions.list", {"model_instance": "owner/m/pt/1"},
         ["models", "variations", "versions", "list", "owner/m/pt/1"]),
        ("models.variations.versions.download", {"model_version": "owner/m/pt/1/2", "untar": True, "force": True},
         ["models", "variations", "versions", "download", "owner/m/pt/1/2", "-p",
          str(Path("/work/ws/downloads/models/2")), "--untar", "-f"]),
        ("search", {"query": "time series", "type": "dataset,notebook", "mine": True, "sort_by": "votes",
                    "page_size": "10"},
         ["search", "time series", "-t", "dataset,notebook", "--sort-by", "votes", "--mine", "--page-size", "10"]),
        ("quota", {}, ["quota"]),
        ("config.view", {}, ["config", "view"]),
        ("config.set", {"name": "competition", "value": "titanic"},
         ["config", "set", "-n", "competition", "-v", "titanic"]),
        ("config.unset", {"name": "proxy"}, ["config", "unset", "-n", "proxy"]),
        ("raw", {"args": "kernels list --mine --page-size 5"},
         ["kernels", "list", "--mine", "--page-size", "5"]),
    ],
)
def test_builders_generate_expected_argv(op_id, values, expected):
    assert _argvs(op_id, values) == expected


def test_required_value_missing_in_builder_raises_op_error():
    with pytest.raises(OpError):
        _argvs("kernels.status", {})
    with pytest.raises(OpError):
        _argvs("kernels.push", {})
    with pytest.raises(OpError):
        _argvs("competitions.submit", {"competition": "titanic"})  # message missing
    with pytest.raises(OpError):
        _argvs("raw", {"args": ""})


def test_validate_required_lists_missing_labels():
    op = ops.op_by_id("competitions.submit")
    with pytest.raises(OpError) as info:
        ops.validate_required(op, {})
    msg = str(info.value)
    assert "Competition slug" in msg and "Submission message" in msg
    # switches never count as missing
    ops.validate_required(ops.op_by_id("kernels.list"), {})


# --------------------------------------------------------------------------- execute_op
def _ctx(env):
    return {"workspace": env.ws, "outputs_root": env.ws / ".kaggle-outputs", "username": "testuser"}


def test_execute_op_runs_kaggle_with_extra_args(configured_env):
    res = ops.execute_op("kernels.list", {"mine": True, "search": "llm", "extra": "--page-size 7"}, ctx=_ctx(configured_env))
    assert res.rc == 0
    assert "fake kaggle ok" in res.output
    assert configured_env.calls()[-1] == ["kernels", "list", "--mine", "--search", "llm", "--page-size", "7"]


def test_execute_op_raw_and_no_extra(configured_env):
    res = ops.execute_op("raw", {"args": "quota --foo bar"}, ctx=_ctx(configured_env))
    assert res.rc == 0
    # raw ops ignore the `extra` field on purpose
    assert configured_env.calls()[-1] == ["quota", "--foo", "bar"]
    # malformed raw quoting returns a clean error instead of raising
    bad = ops.execute_op("raw", {"args": 'kernels "unclosed'}, ctx=_ctx(configured_env))
    assert bad.rc == 1 and "ERROR:" in bad.output


def test_execute_op_missing_required_and_missing_creds(fake_env):
    res = ops.execute_op("kernels.status", {}, ctx=_ctx(fake_env))
    assert res.rc == 1 and "Missing required field" in res.output
    res2 = ops.execute_op("quota", {}, ctx=_ctx(fake_env))
    assert res2.rc == 1 and "credentials are missing" in res2.output
    assert fake_env.calls() == []


def test_execute_op_uses_handler_for_dataset_upload(configured_env):
    configured_env.write("data/train/a.csv", "x,y\n1,2\n")
    op = ops.op_by_id("datasets.upload")
    assert op.handler == "dataset_upload" and op.build is None
    res = ops.execute_op(op, {"folder": "data/train"}, ctx=_ctx(configured_env))
    assert res.rc == 0, res.output
    assert res.meta["dataset_id"] == "testuser/train-data"
    assert "Dataset is ready" in res.output
    assert "testuser/train-data" in configured_env.datasets()
    assert not (configured_env.ws / "data" / "train" / "dataset-metadata.json").exists()


# --------------------------------------------------------------------------- upload_dataset
def test_upload_dataset_create_restores_existing_metadata(configured_env):
    folder = configured_env.ws / "data" / "train"
    folder.mkdir(parents=True)
    (folder / "a.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (folder / "b.txt").write_text("hello", encoding="utf-8")
    original_meta = {
        "id": "me/my-existing-data",
        "title": "My Existing Dataset",
        "licenses": [{"name": "CC-BY-SA-4.0"}],
        "description": "keep me",
    }
    original_text = json.dumps(original_meta, indent=4)
    (folder / "dataset-metadata.json").write_text(original_text, encoding="utf-8")

    logs = []
    did = ops.upload_dataset("data/train", workspace=configured_env.ws, log=logs.append)
    assert did == "me/my-existing-data"

    # user's own metadata file is restored byte-for-byte
    assert (folder / "dataset-metadata.json").read_text(encoding="utf-8") == original_text

    state = configured_env.datasets()[did]
    assert state["public"] is False
    assert len(state["versions"]) == 1
    meta = state["versions"][0]["meta"]
    assert meta["id"] == "me/my-existing-data"
    assert meta["title"] == "My Existing Dataset"
    assert meta["licenses"] == [{"name": "CC-BY-SA-4.0"}]
    assert meta["description"] == "keep me"

    calls = configured_env.calls()
    assert ["datasets", "status", did] in calls
    assert ["datasets", "create", "-p", str(folder.resolve())] in calls
    text = "\n".join(logs)
    assert "Preparing dataset" in text and "2 files" in text
    assert "Dataset is new - creating it (private)" in text
    assert "Dataset is ready: %s" % did in text


def test_upload_dataset_new_folder_normalizes_slug_title_and_removes_temp_metadata(configured_env):
    # "data" is 4 chars (< 6), so the slug gets "-data" appended -> "data-data"
    folder = configured_env.ws / "data"
    folder.mkdir()
    (folder / "x.csv").write_text("x\n", encoding="utf-8")

    did = ops.upload_dataset("data", workspace=configured_env.ws, public=True)
    assert did == "testuser/data-data"
    assert not (folder / "dataset-metadata.json").exists()

    state = configured_env.datasets()[did]
    assert state["public"] is True
    meta = state["versions"][0]["meta"]
    assert meta["id"] == "testuser/data-data"
    assert meta["title"] == "data dataset"
    assert meta["licenses"] and len(meta["licenses"]) == 1
    create_call = [c for c in configured_env.calls() if c[:2] == ["datasets", "create"]][0]
    assert "--public" in create_call


def test_upload_dataset_existing_creates_new_version_with_options(configured_env):
    folder = configured_env.ws / "data" / "train"
    folder.mkdir(parents=True)
    (folder / "x.csv").write_text("x\n", encoding="utf-8")
    # pre-seed an existing dataset so upload takes the `datasets version` path
    (configured_env.state / "datasets.json").write_text(json.dumps({
        "testuser/train-data": {"checks": 0, "public": False, "versions": [{"meta": {"id": "testuser/train-data"}, "args": [], "notes": ""}]},
    }), encoding="utf-8")

    logs = []
    did = ops.upload_dataset(
        "data/train", version_notes="added rows", dir_mode="zip", ignore_patterns="*.tmp",
        workspace=configured_env.ws, log=logs.append,
    )
    assert did == "testuser/train-data"
    state = configured_env.datasets()[did]
    assert len(state["versions"]) == 2
    assert state["versions"][1]["notes"] == "added rows"
    version_calls = [c for c in configured_env.calls() if c[:2] == ["datasets", "version"]]
    assert len(version_calls) == 1
    call = version_calls[0]
    assert call[call.index("-m") + 1] == "added rows"
    assert call[call.index("-r") + 1] == "zip"
    assert call[call.index("--ignore-patterns") + 1] == "*.tmp"
    assert "Dataset exists - uploading a new version" in "\n".join(logs)
    assert not (folder / "dataset-metadata.json").exists()


def test_upload_dataset_failure_restores_metadata_and_raises(configured_env):
    folder = configured_env.ws / "data" / "train"
    folder.mkdir(parents=True)
    (folder / "x.csv").write_text("x\n", encoding="utf-8")
    original = '{"id": "me/orig", "title": "Original Title"}'
    (folder / "dataset-metadata.json").write_text(original, encoding="utf-8")
    configured_env.fail_dataset_upload(True)

    with pytest.raises(OpError) as info:
        ops.upload_dataset("data/train", workspace=configured_env.ws)
    assert "Kaggle dataset upload failed" in str(info.value)
    assert (folder / "dataset-metadata.json").read_text(encoding="utf-8") == original


def test_upload_dataset_validation_errors(configured_env):
    with pytest.raises(OpError):
        ops.upload_dataset("does/not/exist", workspace=configured_env.ws)
    empty = configured_env.ws / "empty-folder"
    empty.mkdir()
    with pytest.raises(OpError) as info:
        ops.upload_dataset("empty-folder", workspace=configured_env.ws)
    assert "no files to upload" in str(info.value)
    assert configured_env.calls() == []


def test_upload_dataset_requires_credentials(fake_env):
    fake_env.write("data/train/x.csv", "x\n")
    with pytest.raises(OpError) as info:
        ops.upload_dataset("data/train", workspace=fake_env.ws)
    assert "credentials are missing" in str(info.value)
    assert fake_env.calls() == []
    # the staging metadata was still cleaned up after the failure
    assert not (fake_env.ws / "data" / "train" / "dataset-metadata.json").exists()


def test_upload_dataset_wait_false_skips_polling(configured_env):
    configured_env.write("data/train/x.csv", "x\n")
    did = ops.upload_dataset("data/train", workspace=configured_env.ws, wait=False)
    assert did == "testuser/train-data"
    calls = configured_env.calls()
    # no status polling after the create call when wait=False
    create_idx = next(i for i, c in enumerate(calls) if c[:2] == ["datasets", "create"])
    assert all(c[:2] != ["datasets", "status"] for c in calls[create_idx + 1:])


# --------------------------------------------------------------------------- CLI
def test_cli_op_list_and_help(capsys, configured_env):
    assert cli.main(["op", "--list"]) == 0
    out = capsys.readouterr().out
    assert "operations" in out and "kernels.logs" in out and "datasets.upload" in out
    assert "Kernels" in out and "Competitions" in out and "Models" in out

    assert cli.main(["op", "kernels.logs", "--help"]) == 0
    help_out = capsys.readouterr().out
    assert "--kernel" in help_out and "Kernel (owner/name)" in help_out and "Usage:" in help_out

    # default `op` invocation prints the list too
    assert cli.main(["op"]) == 0
    assert "datasets.upload" in capsys.readouterr().out


def test_cli_op_missing_required_and_bad_option(capsys, configured_env):
    assert cli.main(["op", "datasets.status"]) == 2
    err = capsys.readouterr().err
    assert "Missing required field" in err and "datasets.status" in err

    assert cli.main(["op", "kernels.status", "--nope", "x"]) == 2
    assert "Unknown option" in capsys.readouterr().err

    assert cli.main(["op", "no.such.op"]) == 2
    assert "Unknown operation" in capsys.readouterr().err

    assert cli.main(["op", "kernels.push", "--path"]) == 2
    assert "needs a value" in capsys.readouterr().err

    assert cli.main(["op", "kernels.list", "--sort_by", "bogus"]) == 2
    assert "Invalid value" in capsys.readouterr().err
    assert cli.main(["op", "datasets.download", "--nope", "x"]) == 2
    assert "Unknown option" in capsys.readouterr().err


def test_cli_op_dynamic_fields_and_json(capsys, configured_env):
    rc = cli.main(["op", "kernels.logs", "--kernel", "owner/name", "--follow", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True and data["rc"] == 0
    assert "fake kaggle execution log" in data["output"]
    assert configured_env.calls()[-1] == ["kernels", "logs", "owner/name", "-f"]

    # dashed option spellings work too (--sort-by == --sort_by)
    rc = cli.main(["op", "kernels.list", "--sort-by", "votes"])
    assert rc == 0
    capsys.readouterr()
    assert configured_env.calls()[-1] == ["kernels", "list", "--sort-by", "votes"]

    # --no-<switch> turns a switch off; --switch=false works too
    rc = cli.main(["op", "--workspace", str(configured_env.ws), "kernels.list", "--mine", "--no-mine"])
    assert rc == 0
    capsys.readouterr()
    assert configured_env.calls()[-1] == ["kernels", "list"]

    rc = cli.main(["op", "kernels.list", "--mine=false", "--search=abc"])
    assert rc == 0
    capsys.readouterr()
    assert configured_env.calls()[-1] == ["kernels", "list", "--search", "abc"]


def test_cli_op_relative_paths_resolve_against_workspace(capsys, configured_env):
    rc = cli.main(["op", "--workspace", str(configured_env.ws), "kernels.pull", "--kernel", "owner/my-kernel", "--metadata"])
    assert rc == 0
    capsys.readouterr()
    call = configured_env.calls()[-1]
    assert call[:3] == ["kernels", "pull", "owner/my-kernel"]
    assert call[call.index("-p") + 1] == str(configured_env.ws.resolve() / "downloads" / "kernels" / "my-kernel")
    assert "-m" in call


def test_cli_op_dataset_upload(capsys, configured_env):
    configured_env.write("data/train/x.csv", "x\n")
    rc = cli.main(["op", "--workspace", str(configured_env.ws), "datasets.upload", "--folder", "data/train", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["meta"]["dataset_id"] == "testuser/train-data"
    assert "Dataset is ready" in data["output"]


def test_cli_kaggle_passthrough(capsys, configured_env):
    rc = cli.main(["kaggle", "datasets", "list", "--mine", "--page-size", "5"])
    assert rc == 0
    assert "fake kaggle ok: datasets list --mine --page-size 5" in capsys.readouterr().out
    assert configured_env.calls()[-1] == ["datasets", "list", "--mine", "--page-size", "5"]

    # flags before the passthrough args are not swallowed by argparse
    assert cli.main(["kaggle", "--version"]) == 0
    assert "Kaggle CLI fake 1.0" in capsys.readouterr().out


def test_cli_about_and_version(capsys):
    assert cli.main(["about"]) == 0
    out = capsys.readouterr().out
    assert "Ashraful Islam Tanzil" in out and "aitanzil.me" in out and "Highlights" in out

    assert cli.main(["about", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["name"] == "Ashraful Islam Tanzil" and data["website"] == "https://aitanzil.me"

    assert cli.main(["about", "--markdown"]) == 0
    md = capsys.readouterr().out
    assert md.startswith("# ") and "Ashraful Islam Tanzil" in md

    with pytest.raises(SystemExit) as info:
        cli.main(["--version"])
    assert info.value.code == 0
    assert "GPU Mama 1.0.0" in capsys.readouterr().out
