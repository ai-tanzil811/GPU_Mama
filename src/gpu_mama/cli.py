"""Command line interface for GPU Mama.

Run without arguments to open the TUI (on a terminal) or print help. Every TUI feature is also a
subcommand: ``push``, ``fetch``, ``watch``, ``status``, ``logs``, ``op`` (the full Kaggle toolbox),
``about``, ``onboard``, ``gui`` and a raw ``kaggle`` passthrough.
"""
import argparse
import getpass
import json
import os
import sys
import time
import webbrowser
from pathlib import Path

from . import APP_NAME, __version__, config, git_ops, kaggle_cli, pipeline, profile


def _resolve_ws(arg=None):
    if arg:
        return Path(arg).expanduser().resolve()
    cfg = config.load_config()
    return Path(cfg.get("workspace") or os.getcwd()).expanduser().resolve()


def _ask(label, default=""):
    if not sys.stdin or not sys.stdin.isatty():
        return default
    suffix = " [%s]" % default if default else ""
    try:
        answer = input("%s%s: " % (label, suffix)).strip()
    except EOFError:
        return default
    return answer or default


def _ask_secret(label, default=""):
    if not sys.stdin or not sys.stdin.isatty():
        return default
    suffix = " (leave blank to keep current)" if default else ""
    try:
        answer = getpass.getpass("%s%s: " % (label, suffix)).strip()
    except EOFError:
        return default
    return answer or default


# ------------------------------------------------------------------ tui
def cmd_tui(args):
    try:
        from .tui.app import run_tui
    except ImportError as exc:
        print(
            "ERROR: the TUI needs the 'textual' package (%s).\n"
            "Install it with:  python -m pip install \"gpu-mama[tui]\"  or  python -m pip install textual" % exc,
            file=sys.stderr,
        )
        return 1
    return run_tui(workspace=getattr(args, "workspace", None), onboard=bool(getattr(args, "onboard", False)))


# ------------------------------------------------------------------ about
def cmd_about(args):
    if getattr(args, "json", False):
        print(json.dumps(profile.PROFILE, indent=2, default=str, ensure_ascii=False))
        return 0
    if getattr(args, "open", False):
        try:
            webbrowser.open(profile.WEBSITE)
        except Exception:
            pass
    if getattr(args, "markdown", False):
        print(profile.about_markdown())
    else:
        print(profile.about_text())
    return 0


# ------------------------------------------------------------------ gui
def cmd_gui(args):
    from . import gui

    return gui.serve(
        workspace=getattr(args, "workspace", None),
        host=getattr(args, "host", "127.0.0.1"),
        port=getattr(args, "port", 8765),
        open_browser=not getattr(args, "no_browser", False),
    )


# ------------------------------------------------------------------ onboard
def cmd_onboard(args):
    cfg = config.load_config()
    creds = config.get_kaggle_creds() or {}
    username = args.username or _ask("Kaggle username", cfg.get("kaggle_username") or creds.get("username", ""))
    if not username:
        print("Kaggle username is required.")
        return 1
    key = getattr(args, "key", None) or _ask_secret("Kaggle API key (from kaggle.com/settings)", creds.get("key", ""))
    if not key:
        print("Kaggle API key is required.")
        return 1
    if not getattr(args, "no_validate", False):
        status, msg = kaggle_cli.validate_credentials(username, key)
        if status == "invalid":
            print("ERROR: " + msg)
            return 1
        if status == "network":
            print("Warning: " + msg)
        else:
            print(msg)
    ws_raw = args.workspace or _ask("Workspace folder (where your code lives)", cfg.get("workspace") or os.getcwd())
    ws = Path(ws_raw).expanduser()
    if not ws.is_dir():
        print("ERROR: Workspace folder does not exist: %s" % ws)
        return 1
    ws = ws.resolve()
    repo = getattr(args, "repo", None)
    if repo is None:
        repo = _ask("GitHub repo (owner/repo or URL, optional)", cfg.get("github_repo") or "")
    if repo:
        try:
            git_ops.normalize_repo(repo)
        except Exception as exc:
            print("ERROR: %s" % exc)
            return 1
    branch = getattr(args, "branch", None) or _ask("GitHub branch", cfg.get("github_branch") or "main")
    token = getattr(args, "token", None)
    if token is None:
        token = _ask_secret("GitHub personal access token (optional)", cfg.get("github_token") or "")
    accel = getattr(args, "accelerator", None) or _ask("Default accelerator (gpu/tpu/none)", cfg.get("default_accelerator") or "gpu")
    accel = accel.strip().lower()
    if accel not in config.ACCELERATORS:
        print("ERROR: accelerator must be gpu, tpu or none.")
        return 1
    outputs = getattr(args, "outputs", None) or cfg.get("outputs_subdir") or ".kaggle-outputs"
    config.save_kaggle_creds(username, key)
    cfg.update({
        "kaggle_username": username,
        "workspace": str(ws),
        "outputs_subdir": outputs,
        "github_repo": repo.strip(),
        "github_branch": branch.strip() or "main",
        "github_token": token.strip(),
        "default_accelerator": accel,
        "setup_complete": True,
    })
    config.save_config(cfg)
    print("")
    print("Saved. Kaggle user: %s | workspace: %s | inputs in: %s" % (username, ws, config.kaggle_json_path()))
    print("Outputs will be saved in: %s" % config.resolve_outputs_root(ws, outputs))
    print("Open the TUI with:  gpu-mama   (or run `gpu-mama --help` for the CLI)")
    return 0


# ------------------------------------------------------------------ push
def cmd_push(args):
    ws = _resolve_ws(getattr(args, "workspace", None))
    if not ws.is_dir():
        print("ERROR: workspace folder not found: %s" % ws)
        return 1
    file_arg = str(args.file or "").strip()
    if not file_arg:
        print("ERROR: file is required.")
        return 1
    p = Path(file_arg).expanduser()
    if not p.is_absolute():
        candidate = (ws / p).resolve()
        if candidate.exists():
            p = candidate
        elif Path(file_arg).exists():
            p = Path(file_arg).resolve()
        else:
            p = candidate
    else:
        p = p.resolve()
    try:
        rel = p.relative_to(ws).as_posix()
    except ValueError:
        print("ERROR: The file must be inside the workspace folder %s" % ws)
        return 1
    cfg = config.load_config()
    req_mode = "auto" if cfg.get("install_requirements", True) else "off"
    if getattr(args, "requirements", None) is not None:
        req_mode = "on" if args.requirements else "off"
    options = {
        "accelerator": args.accelerator or cfg.get("default_accelerator") or "gpu",
        "internet": (cfg.get("default_internet", True) if args.internet is None else args.internet),
        "private": (cfg.get("default_private", True) if args.private is None else args.private),
        "push_github": (bool(cfg.get("push_github", True)) and not args.no_github),
        "title": args.title or "",
        "slug": args.slug or "",
        "datasets": args.datasets or [],
        "competitions": args.competitions or [],
        "kernel_sources": args.kernel_sources or [],
        "model_sources": args.model_sources or [],
        "local_datasets": args.local_data or [],
        "install_requirements": req_mode,
        "no_run": bool(getattr(args, "no_run", False)),
        "machine_shape": args.machine_shape or "",
    }
    if args.timeout:
        options["timeout_seconds"] = args.timeout
    mgr = pipeline.get_manager(ws, start_poller=False)
    try:
        job = mgr.submit(rel, options)
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc)
        return 1
    if getattr(args, "json", False) and not args.wait:
        print(json.dumps(job, indent=2))
        return 0
    if not args.json:
        print("Queued job %s for %s (%s, internet=%s, private=%s)" % (
            job["id"], rel, options["accelerator"], options["internet"], options["private"]))
    if not args.wait:
        if not args.json:
            print("Kaggle keeps running even if you close this terminal. Check later with:  gpu-mama status --workspace \"%s\"" % ws)
            print("Fetch outputs with:  gpu-mama fetch --workspace \"%s\"   (or run: gpu-mama watch)" % ws)
        return 0

    last = [None]

    def on_change(j):
        if args.json:
            return
        key = (j.get("status"), j.get("remote_status"))
        if key != last[0]:
            last[0] = key
            extra = (" (%s)" % j["remote_status"]) if j.get("remote_status") and j.get("status") == "running" else ""
            print("[%s] %s%s" % (time.strftime("%H:%M:%S"), j.get("status"), extra))
            sys.stdout.flush()

    final = mgr.wait_for_job(job["id"], timeout=args.wait_timeout, interval=5.0, on_change=on_change)
    if final is None:
        print("ERROR: job disappeared.")
        return 1
    if args.json:
        print(json.dumps(final, indent=2))
    else:
        print("Final status: %s" % final.get("status"))
        if final.get("url"):
            print("Kernel: %s%s" % (final["url"], (" (version %s)" % final["kernel_version"]) if final.get("kernel_version") else ""))
        if final.get("output_dir"):
            print("Outputs: %s" % final["output_dir"])
        if final.get("latest_dir"):
            print("Latest:  %s" % final["latest_dir"])
        if final.get("error"):
            print("Error: %s" % final["error"])
    return 0 if final.get("status") == "complete" else 1


# ------------------------------------------------------------------ status
def cmd_status(args):
    ws = _resolve_ws(getattr(args, "workspace", None))
    mgr = pipeline.get_manager(ws, start_poller=False)
    jobs = mgr.list_jobs()
    if getattr(args, "json", False):
        print(json.dumps({"workspace": str(ws), "jobs": jobs}, indent=2))
        return 0
    if not jobs:
        print("No runs in %s yet." % ws)
        return 0
    print("Workspace: %s" % ws)
    print("%-22s %-9s %-8s %-45s %s" % ("ID", "STATUS", "ACCEL", "FILE", "KERNEL / OUTPUT"))
    for j in jobs:
        o = j.get("options") or {}
        acc = str(o.get("accelerator") or "").upper()
        detail = j.get("kernel_slug") or ""
        if j.get("kernel_version"):
            detail += " v%s" % j["kernel_version"]
        if j.get("output_dir") and j.get("status") in ("complete", "error", "cancel"):
            detail += "  ->  " + str(j.get("output_dir"))
        print("%-22s %-9s %-8s %-45s %s" % (j.get("id", ""), j.get("status", ""), acc, j.get("file", "")[:45], detail))
        if j.get("error"):
            print("    error: %s" % str(j["error"])[:300])
    return 0


# ------------------------------------------------------------------ fetch
def cmd_fetch(args):
    ws = _resolve_ws(getattr(args, "workspace", None))
    mgr = pipeline.get_manager(ws, start_poller=False)
    deadline = time.time() + args.timeout if getattr(args, "timeout", None) else None
    while True:
        mgr.check_active_jobs()
        running = [j for j in mgr.list_jobs() if j.get("status") in ("running", "fetching")]
        if not args.watch or not running:
            break
        if deadline and time.time() > deadline:
            break
        time.sleep(10)
    jobs = mgr.list_jobs()
    if getattr(args, "json", False):
        print(json.dumps({"workspace": str(ws), "jobs": jobs}, indent=2))
        return 0
    if not jobs:
        print("No runs in %s yet." % ws)
        return 0
    for j in jobs:
        line = "%s  %-9s  %s" % (j.get("id", ""), j.get("status", ""), j.get("file", ""))
        if j.get("output_dir") and j.get("status") in ("complete", "error", "cancel"):
            line += "  ->  " + str(j["output_dir"])
        print(line)
    return 0


# ------------------------------------------------------------------ watch
def cmd_watch(args):
    ws = _resolve_ws(getattr(args, "workspace", None))
    if not ws.is_dir():
        print("ERROR: workspace folder not found: %s" % ws)
        return 1
    mgr = pipeline.get_manager(ws, start_poller=False)
    interval = max(1.0, float(getattr(args, "interval", 20) or 20))
    once = bool(getattr(args, "once", False))
    forever = bool(getattr(args, "forever", False))
    deadline = time.time() + args.timeout if getattr(args, "timeout", None) else None
    last = {}
    first_pass = True
    if not getattr(args, "quiet", False):
        print("Watching %s (poll every %gs) - Ctrl+C to stop. Kaggle keeps running after you leave." % (ws, interval))
        sys.stdout.flush()
    while True:
        for job in mgr.list_jobs():
            if job.get("status") == "running":
                try:
                    mgr.check_job(job["id"])
                except Exception:
                    pass
        jobs = mgr.list_jobs()
        active = [j for j in jobs if j.get("status") in pipeline.ACTIVE_STATUSES]
        if not getattr(args, "quiet", False) or not first_pass:
            for j in jobs:
                key = (j.get("status"), j.get("remote_status"), bool(j.get("output_dir")))
                if last.get(j["id"]) != key:
                    last[j["id"]] = key
                    if getattr(args, "quiet", False) and first_pass and j.get("status") in pipeline.TERMINAL_STATUSES:
                        continue
                    extra = (" (%s)" % j["remote_status"]) if j.get("remote_status") else ""
                    tail = ("  ->  " + str(j["output_dir"])) if j.get("output_dir") else ""
                    print("%s  %-8s %-25s %s%s%s" % (
                        time.strftime("%H:%M:%S"), j.get("status", ""), j.get("id", ""), j.get("file", ""), extra, tail))
            sys.stdout.flush()
        first_pass = False
        if once:
            break
        if not forever and not active:
            break
        if deadline and time.time() >= deadline:
            break
        time.sleep(min(interval, max(0.2, deadline - time.time())) if deadline else interval)
    return 0


# ------------------------------------------------------------------ logs
def cmd_logs(args):
    ws = _resolve_ws(getattr(args, "workspace", None))
    mgr = pipeline.get_manager(ws, start_poller=False)
    job = mgr.get_job(args.job_id)
    if not job:
        print("Job not found: %s" % args.job_id)
        return 1
    if getattr(args, "kernel_log", False):
        if not job.get("kernel_slug"):
            print("This job was never launched on Kaggle.")
            return 1
        if not getattr(args, "cached", False):
            try:
                job = mgr.refresh_kernel_log(args.job_id) or job
            except Exception as exc:  # noqa: BLE001
                print("Could not fetch the Kaggle execution log: %s" % exc, file=sys.stderr)
        text = job.get("kaggle_log") or ""
        if getattr(args, "json", False):
            print(json.dumps(job, indent=2))
        else:
            print(text or "(no Kaggle execution log stored for this run yet)")
        return 0
    if getattr(args, "json", False):
        print(json.dumps(job, indent=2))
        return 0
    print("\n".join(job.get("log") or []))
    return 0


# ------------------------------------------------------------------ about / ops
def _print_op_list():
    from . import ops

    print("GPU Mama toolbox - %d operations (run with: gpu-mama op <id> --field value ...)" % len(ops.OPS))
    for category in ops.CATEGORIES:
        print("")
        print("%s" % category)
        for op in ops.ops_in(category):
            flag = "  [danger]" if op.danger else ""
            print("  %-36s %s%s" % (op.id, op.title, flag))
    print("")
    print("Raw passthrough:  gpu-mama kaggle <kaggle args...>   (e.g. gpu-mama kaggle kernels list --mine)")
    print("Every operation also accepts --extra \"...\" to append raw arguments, and 'raw' runs anything verbatim.")


def _print_op_help(op):
    print("%s  (%s)" % (op.title, op.id))
    print(op.description)
    print("")
    print("Usage: gpu-mama op %s [options]" % op.id)
    if not op.fields:
        print("  (no options)")
    for f in op.fields:
        kind = {"switch": "flag", "select": "choice", "password": "secret"}.get(f.kind, "value")
        req = " (required)" if f.required else ""
        print("  --%-22s %-8s %s%s" % (f.name, kind, f.label or f.name, req))
        if f.choices:
            print("  %-27s choices: %s" % ("", ", ".join(str(c) for c in f.choices if c != "")))
        if f.help:
            print("  %-27s %s" % ("", f.help))
        if f.kind == "switch":
            print("  %-27s use --%s to turn off" % ("", f.name))
    if op.extra_args:
        print("  --extra                  extra raw arguments appended to the kaggle command")
    if op.danger:
        print("")
        print("  WARNING: this operation permanently deletes something on Kaggle.")


def _parse_op_args(op, tokens):
    fields = {f.name: f for f in op.fields}
    values = {}
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("-h", "--help"):
            raise _OpHelp()
        if not tok.startswith("--"):
            raise ValueError("Unexpected argument '%s'. Use --field value (see: gpu-mama op %s --help)." % (tok, op.id))
        body = tok[2:]
        val = None
        if "=" in body:
            body, val = body.split("=", 1)
        name = body
        negated = False
        if name not in fields:
            # accept both --sort-by and --sort_by spellings
            dashed = name.replace("-", "_")
            if dashed.startswith("no_") and dashed[3:] in fields and fields[dashed[3:]].kind == "switch" and val is None:
                negated = True
                name = dashed[3:]
            elif dashed in fields:
                name = dashed
            elif name.startswith("no-") and name[3:] in fields and fields[name[3:]].kind == "switch" and val is None:
                negated = True
                name = name[3:]
        if name not in fields:
            raise ValueError("Unknown option --%s for '%s'. Available: %s" % (
                body, op.id, ", ".join("--" + n for n in fields) or "(none)"))
        f = fields[name]
        if f.kind == "switch":
            if val is not None:
                values[name] = val.strip().lower() in ("1", "true", "yes", "on")
            else:
                values[name] = not negated
        else:
            if val is None:
                i += 1
                if i >= len(tokens):
                    raise ValueError("Option --%s needs a value." % name)
                val = tokens[i]
            if f.kind == "select" and f.choices and val not in f.choices:
                raise ValueError("Invalid value '%s' for --%s. Choose from: %s" % (
                    val, name, ", ".join(str(c) for c in f.choices if c != "")))
            if f.required and str(val).strip() == "":
                raise ValueError("Option --%s is required." % name)
            values[name] = val
        i += 1
    return values


class _OpHelp(Exception):
    pass


def _extract_global_op_flags(tokens):
    """Pull --workspace and --json out of `op` tokens (allowed anywhere)."""
    workspace = None
    as_json = False
    rest = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "--json":
            as_json = True
        elif tok == "--workspace":
            i += 1
            if i >= len(tokens):
                raise ValueError("--workspace needs a folder path.")
            workspace = tokens[i]
        elif tok.startswith("--workspace="):
            workspace = tok.split("=", 1)[1]
        else:
            rest.append(tok)
        i += 1
    return rest, workspace, as_json


def run_op_cli(tokens, workspace=None, as_json=False):
    from . import ops

    tokens = list(tokens or [])
    if tokens and tokens[0] == "--":
        tokens = tokens[1:]
    if not tokens or tokens[0] in ("--list", "-l", "list", "-h", "--help", "help"):
        _print_op_list()
        return 0
    op_id = tokens[0]
    try:
        op = ops.op_by_id(op_id)
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    try:
        values = _parse_op_args(op, tokens[1:])
    except _OpHelp:
        _print_op_help(op)
        return 0
    except ValueError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    try:
        ops.validate_required(op, values)
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr)
        if op.fields:
            print("Run `gpu-mama op %s --help` for options." % op.id, file=sys.stderr)
        return 2
    ws = _resolve_ws(workspace)
    cfg = config.load_config()
    creds = config.get_kaggle_creds() or {}
    ctx = {
        "workspace": ws,
        "outputs_root": config.resolve_outputs_root(ws, cfg.get("outputs_subdir") or ".kaggle-outputs"),
        "username": creds.get("username", ""),
    }
    logger = None if as_json else (lambda msg: print(msg, flush=True))
    res = ops.execute_op(op, values, ctx=ctx, log=logger)
    if as_json:
        print(json.dumps({"ok": res.rc == 0, "rc": res.rc, "output": res.output, "meta": res.meta}, indent=2, default=str))
    elif res.output:
        print(res.output)
    elif res.rc == 0:
        print("Done.")
    return int(res.rc)


def cmd_op(args):
    tokens = list(getattr(args, "args", None) or [])
    workspace, as_json = None, False
    try:
        tokens, workspace, as_json = _extract_global_op_flags(tokens)
    except ValueError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    return run_op_cli(tokens, workspace=workspace or getattr(args, "workspace", None), as_json=as_json or bool(getattr(args, "json", False)))


def cmd_kaggle(args):
    tokens = list(getattr(args, "args", None) or [])
    if tokens and tokens[0] == "--":
        tokens = tokens[1:]
    return run_op_cli_passthrough(tokens)


def run_op_cli_passthrough(argv):
    argv = list(argv or [])
    if argv and argv[0] == "--":
        argv = argv[1:]
    if not argv:
        argv = ["--help"]
    try:
        rc, out = kaggle_cli.run_kaggle(argv, timeout=None)
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1
    if out:
        print(out)
    return int(rc)


# ------------------------------------------------------------------ parser
def build_parser():
    parser = argparse.ArgumentParser(
        prog="gpu-mama",
        description="%s %s - run notebooks/scripts on Kaggle GPUs/TPUs from your terminal and fetch outputs automatically." % (APP_NAME, __version__),
        epilog="No arguments opens the interactive TUI on a terminal. Run `gpu-mama <command> --help` for details.",
    )
    parser.add_argument("--version", action="version", version="%s %s" % (APP_NAME, __version__))
    sub = parser.add_subparsers(dest="command")

    p_tui = sub.add_parser("tui", help="Open the interactive terminal UI (default when run with no arguments).")
    p_tui.add_argument("--workspace", help="Project folder to open.")
    p_tui.add_argument("--onboard", action="store_true", help="Re-run the guided setup wizard (welcome, author, Kaggle, workspace, GitHub, defaults).")
    p_tui.set_defaults(func=cmd_tui)

    p_gui = sub.add_parser("gui", help="Open the optional local web UI in your browser.")
    p_gui.add_argument("--workspace", help="Project folder to open first.")
    p_gui.add_argument("--port", type=int, default=8765, help="Local port (default 8765; auto-picks a free port if busy).")
    p_gui.add_argument("--host", default="127.0.0.1", help="Host to bind (default 127.0.0.1, local only).")
    p_gui.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically.")
    p_gui.set_defaults(func=cmd_gui)

    p_about = sub.add_parser("about", help="About the author (Ashraful Islam Tanzil / aitanzil.me).")
    p_about.add_argument("--markdown", action="store_true", help="Print Markdown instead of plain text.")
    p_about.add_argument("--json", action="store_true", help="Print the profile as JSON.")
    p_about.add_argument("--open", action="store_true", help="Open aitanzil.me in the browser.")
    p_about.set_defaults(func=cmd_about)

    p_on = sub.add_parser("onboard", help="One-time setup in the terminal (Kaggle key, workspace, GitHub). The TUI has a guided wizard too.")
    p_on.add_argument("--username")
    p_on.add_argument("--key")
    p_on.add_argument("--workspace")
    p_on.add_argument("--outputs", help="Outputs folder (relative to workspace or absolute).")
    p_on.add_argument("--repo", help="GitHub repo (owner/repo or URL).")
    p_on.add_argument("--branch")
    p_on.add_argument("--token", help="GitHub personal access token.")
    p_on.add_argument("--accelerator", choices=list(config.ACCELERATORS))
    p_on.add_argument("--no-validate", action="store_true", help="Skip online credential check.")
    p_on.set_defaults(func=cmd_onboard)

    p_push = sub.add_parser("push", help="Push a notebook/script to Kaggle and start (or save) a run.")
    p_push.add_argument("file", help="Notebook (.ipynb) or script (.py) inside the workspace.")
    p_push.add_argument("--workspace", help="Project folder (default: saved workspace or current folder).")
    p_push.add_argument("--accelerator", choices=list(config.ACCELERATORS), help="gpu, tpu or none (default from settings).")
    p_push.add_argument("--internet", dest="internet", action="store_true", default=None, help="Enable internet (default from settings).")
    p_push.add_argument("--no-internet", dest="internet", action="store_false", help="Disable internet.")
    p_push.add_argument("--private", dest="private", action="store_true", default=None, help="Private kernel (default from settings).")
    p_push.add_argument("--public", dest="private", action="store_false", help="Public kernel.")
    p_push.add_argument("--no-github", action="store_true", help="Skip the GitHub push for this run.")
    p_push.add_argument("--title", help="Run title (default from file name).")
    p_push.add_argument("--slug", help="Kernel slug name (default from title).")
    p_push.add_argument("--datasets", action="append", default=[], metavar="OWNER/DATASET", help="Dataset source(s) to attach; repeatable.")
    p_push.add_argument("--competitions", action="append", default=[], metavar="SLUG", help="Competition source(s); repeatable.")
    p_push.add_argument("--kernel-sources", dest="kernel_sources", action="append", default=[], metavar="OWNER/KERNEL", help="Other kernels to attach; repeatable.")
    p_push.add_argument("--model-sources", dest="model_sources", action="append", default=[], metavar="OWNER/MODEL/VARIATION", help="Model variation source(s) to attach; repeatable.")
    p_push.add_argument("--local-data", dest="local_data", action="append", default=[], metavar="FOLDER", help="Local folder to upload as a Kaggle dataset and attach to the run; repeatable.")
    p_push.add_argument("--requirements", dest="requirements", action="store_true", default=None, help="Install requirements.txt in the run (auto-detected next to the file or in the workspace root).")
    p_push.add_argument("--no-requirements", dest="requirements", action="store_false", help="Do not inject requirements.txt.")
    p_push.add_argument("--no-run", dest="no_run", action="store_true", help="Save a new kernel version on Kaggle without running it (--no-run).")
    p_push.add_argument("--machine-shape", dest="machine_shape", help="Explicit GPU/TPU machine shape (e.g. NvidiaTeslaT4, TpuV5E8).")
    p_push.add_argument("--timeout", type=int, help="Kaggle session timeout in seconds.")
    p_push.add_argument("--wait", action="store_true", help="Wait for the run to finish and download its outputs.")
    p_push.add_argument("--wait-timeout", dest="wait_timeout", type=float, help="Give up waiting after this many seconds (job keeps running).")
    p_push.add_argument("--json", action="store_true", help="Print JSON.")
    p_push.set_defaults(func=cmd_push)

    p_status = sub.add_parser("status", help="List runs in the workspace.")
    p_status.add_argument("--workspace")
    p_status.add_argument("--json", action="store_true")
    p_status.set_defaults(func=cmd_status)

    p_fetch = sub.add_parser("fetch", help="Check running Kaggle jobs and download finished outputs.")
    p_fetch.add_argument("--workspace")
    p_fetch.add_argument("--watch", action="store_true", help="Keep checking until running jobs finish.")
    p_fetch.add_argument("--timeout", type=float, help="With --watch, stop checking after this many seconds.")
    p_fetch.add_argument("--json", action="store_true")
    p_fetch.set_defaults(func=cmd_fetch)

    p_watch = sub.add_parser("watch", help="Watch pending runs: poll Kaggle and fetch outputs as they finish, then exit (daemon-friendly).")
    p_watch.add_argument("--workspace")
    p_watch.add_argument("--interval", type=float, default=20.0, help="Seconds between polls (default 20).")
    p_watch.add_argument("--once", action="store_true", help="Check once and exit (for cron / Task Scheduler).")
    p_watch.add_argument("--forever", action="store_true", help="Keep watching even when no runs are active.")
    p_watch.add_argument("--quiet", action="store_true", help="Only print status changes.")
    p_watch.add_argument("--timeout", type=float, help="Stop after this many seconds.")
    p_watch.set_defaults(func=cmd_watch)

    p_logs = sub.add_parser("logs", help="Show the pipeline log of a run (or its Kaggle execution log with --kernel-log).")
    p_logs.add_argument("job_id")
    p_logs.add_argument("--workspace")
    p_logs.add_argument("--kernel-log", dest="kernel_log", action="store_true", help="Fetch and print the Kaggle execution log for the kernel.")
    p_logs.add_argument("--cached", action="store_true", help="With --kernel-log, print the stored log without contacting Kaggle.")
    p_logs.add_argument("--json", action="store_true")
    p_logs.set_defaults(func=cmd_logs)

    p_op = sub.add_parser(
        "op",
        help="Run any Kaggle operation from the toolbox (gpu-mama op --list).",
        usage="gpu-mama op --list | gpu-mama op [--workspace WS] <op-id> [--field value ...] [--extra \"raw args\"]",
        description=(
            "Toolbox operations: kernels, datasets, competitions, models, search, quota, config and raw kaggle "
            "commands. Run `gpu-mama op --list` to see every id and `gpu-mama op <id> --help` for an "
            "operation's options. Workspace and JSON flags (--workspace, --json) may appear anywhere."
        ),
    )
    p_op.set_defaults(func=cmd_op)

    p_kg = sub.add_parser(
        "kaggle",
        help="Raw passthrough to the official Kaggle CLI: gpu-mama kaggle <args...>.",
        usage="gpu-mama kaggle <kaggle args...>",
        description="Runs the official `kaggle` command verbatim with your saved credentials, e.g. `gpu-mama kaggle datasets list --mine`.",
    )
    p_kg.set_defaults(func=cmd_kaggle)

    return parser


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if _is_frozen() and not argv:
        # Frozen (.exe / .app) with no arguments: open the local web GUI so users who can't use a
        # terminal still get a graphical setup + run experience.
        argv = ["gui"]
    if argv and argv[0] == "op":
        try:
            tokens, workspace, as_json = _extract_global_op_flags(argv[1:])
        except ValueError as exc:
            print("ERROR: %s" % exc, file=sys.stderr)
            return 2
        try:
            return run_op_cli(tokens, workspace=workspace, as_json=as_json) or 0
        except KeyboardInterrupt:
            print("\nStopped.")
            return 130
        except Exception as exc:  # noqa: BLE001
            print("ERROR: %s" % exc, file=sys.stderr)
            return 1
    if argv and argv[0] == "kaggle":
        try:
            return run_op_cli_passthrough(argv[1:]) or 0
        except KeyboardInterrupt:
            print("\nStopped.")
            return 130
        except Exception as exc:  # noqa: BLE001
            print("ERROR: %s" % exc, file=sys.stderr)
            return 1
    parser = build_parser()
    if not argv:
        if sys.stdin.isatty() and sys.stdout.isatty():
            argv = ["tui"]
        else:
            parser.print_help()
            return 0
    args = parser.parse_args(argv)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 0
    try:
        return func(args) or 0
    except KeyboardInterrupt:
        print("\nStopped.")
        return 130
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1


def run():
    sys.exit(main())


if __name__ == "__main__":
    run()
