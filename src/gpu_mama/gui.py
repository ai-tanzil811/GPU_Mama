"""Local web server + JSON API for the GPU Mama desktop UI."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import APP_NAME, __version__, config, git_ops, kaggle_cli, pipeline
from .kaggle_cli import GpuMamaError
from .web import HTML

SKIP_DIRS = {
    ".git", ".ipynb_checkpoints", ".gpu-mama", ".kaggle-automation", "node_modules",
    ".venv", "venv", "env", "__pycache__", ".mypy_cache", ".pytest_cache", ".idea",
    ".vscode", ".tox", ".ruff_cache", ".next", "dist", "build", "site-packages",
}


def _default_workspace(app_state=None):
    if app_state and app_state.get("initial_workspace"):
        return app_state["initial_workspace"]
    cfg = config.load_config()
    return str(Path(cfg.get("workspace") or os.getcwd()).expanduser().resolve())


def public_config(workspace=None):
    cfg = config.load_config()
    creds = config.get_kaggle_creds()
    ws = str(Path(workspace or cfg.get("workspace") or os.getcwd()).expanduser().resolve())
    kexe = kaggle_cli.find_kaggle()
    return {
        "app": APP_NAME,
        "version": __version__,
        "setup_complete": bool(cfg.get("setup_complete")),
        "kaggle_username": cfg.get("kaggle_username") or (creds or {}).get("username", ""),
        "has_kaggle_key": bool(creds),
        "github_repo": cfg.get("github_repo") or "",
        "has_github_repo": bool(str(cfg.get("github_repo") or "").strip()),
        "github_branch": cfg.get("github_branch") or "main",
        "has_github_token": bool(cfg.get("github_token")),
        "workspace": ws,
        "cwd": os.getcwd(),
        "outputs_subdir": cfg.get("outputs_subdir") or ".kaggle-outputs",
        "default_accelerator": cfg.get("default_accelerator") or "gpu",
        "default_internet": bool(cfg.get("default_internet", True)),
        "default_private": bool(cfg.get("default_private", True)),
        "push_github": bool(cfg.get("push_github", True)),
        "notify": bool(cfg.get("notify", True)),
        "install_requirements": bool(cfg.get("install_requirements", True)),
        "kaggle_cli": {
            "available": bool(kexe),
            "version": kaggle_cli.cli_version() if kexe else "",
        },
        "git": {"available": bool(shutil.which("git"))},
        "home": str(config.home_dir()),
    }


def list_workspace_files(workspace):
    cfg = config.load_config()
    ws = Path(workspace or cfg.get("workspace") or os.getcwd()).expanduser().resolve()
    if not ws.is_dir():
        raise ValueError("Workspace folder not found: %s" % ws)
    outputs_root = config.resolve_outputs_root(ws, cfg.get("outputs_subdir") or ".kaggle-outputs")
    files = []
    max_files = 800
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


def handle_onboard(body):
    cfg = config.load_config()
    username = str(body.get("kaggle_username") or "").strip()
    key_in = str(body.get("kaggle_key") or "").strip()
    existing = config.get_kaggle_creds()
    key = key_in or (existing or {}).get("key", "")
    if not username:
        raise ValueError("Kaggle username is required.")
    if not key:
        raise ValueError("Kaggle API key is required. Create one at https://www.kaggle.com/settings -> API -> Create New Token.")
    status, msg = kaggle_cli.validate_credentials(username, key)
    warning = ""
    if status == "invalid":
        raise ValueError(msg)
    if status == "network":
        warning = msg + " Saved anyway - verify the credentials before your first run."
    workspace_raw = str(body.get("workspace") or cfg.get("workspace") or os.getcwd()).strip()
    ws = Path(workspace_raw).expanduser()
    if not ws.exists():
        raise ValueError("Workspace folder does not exist: %s" % ws)
    if not ws.is_dir():
        raise ValueError("Workspace must be a folder: %s" % ws)
    ws = ws.resolve()
    github_repo = str(body.get("github_repo") or "").strip()
    if github_repo:
        try:
            git_ops.normalize_repo(github_repo)
            github_repo = github_repo.strip()
        except git_ops.GitError as exc:
            raise ValueError(str(exc))
    github_token = cfg.get("github_token") or ""
    token_in = str(body.get("github_token") or "").strip()
    if token_in:
        github_token = token_in
    if body.get("clear_github_token"):
        github_token = ""
    accel = str(body.get("default_accelerator") or "gpu").strip().lower()
    if accel not in config.ACCELERATORS:
        raise ValueError("Default accelerator must be one of: gpu, tpu, none.")
    outputs_subdir = str(body.get("outputs_subdir") or ".kaggle-outputs").strip() or ".kaggle-outputs"
    branch = str(body.get("github_branch") or "main").strip() or "main"

    config.save_kaggle_creds(username, key)
    cfg.update({
        "kaggle_username": username,
        "workspace": str(ws),
        "outputs_subdir": outputs_subdir,
        "github_repo": github_repo,
        "github_branch": branch,
        "github_token": github_token,
        "default_accelerator": accel,
        "default_internet": bool(body.get("default_internet", True)),
        "default_private": bool(body.get("default_private", True)),
        "push_github": bool(body.get("push_github", True)),
        "notify": bool(body.get("notify", cfg.get("notify", True))),
        "install_requirements": bool(body.get("install_requirements", cfg.get("install_requirements", True))),
        "setup_complete": True,
    })
    config.save_config(cfg)
    pipeline.get_manager(ws, start_poller=True)
    out = {
        "config": public_config(str(ws)),
        "message": "Settings saved for %s. Workspace: %s" % (username, ws),
        "warning": warning,
    }
    return out


def open_in_file_manager(path):
    path = str(path)
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "GpuMama/" + __version__

    def log_message(self, fmt, *args):  # quiet server logs
        pass

    # ------------------------------------------------------------- helpers
    def _send(self, code, payload, content_type="application/json"):
        if isinstance(payload, (dict, list)):
            data = json.dumps(payload).encode("utf-8")
        elif isinstance(payload, str):
            data = payload.encode("utf-8")
        else:
            data = payload
        self.send_response(code)
        self.send_header("Content-Type", content_type + "; charset=utf-8" if content_type.startswith("text") or content_type == "application/json" else content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except Exception:
            pass

    def _json_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except Exception:
            length = 0
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            raise ValueError("Invalid JSON request body.")
        return data if isinstance(data, dict) else {}

    def _workspace(self, supplied=None):
        if supplied:
            return str(Path(str(supplied)).expanduser().resolve())
        return _default_workspace(self.server.app)

    def _query_workspace(self, query):
        vals = query.get("workspace")
        return self._workspace(vals[0] if vals else None)

    # ------------------------------------------------------------- GET
    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        try:
            if path in ("/", "/index.html"):
                self._send(200, HTML, "text/html")
                return
            if path == "/api/config":
                ws = self._query_workspace(query)
                self._send(200, public_config(ws))
                return
            if path == "/api/files":
                ws = self._query_workspace(query)
                self._send(200, list_workspace_files(ws))
                return
            if path == "/api/jobs":
                ws = self._query_workspace(query)
                mgr = pipeline.get_manager(ws, start_poller=True)
                self._send(200, {"jobs": mgr.list_jobs()})
                return
            if path == "/api/job":
                ws = self._query_workspace(query)
                job_id = (query.get("id") or [""])[0]
                mgr = pipeline.get_manager(ws, start_poller=True)
                job = mgr.get_job(job_id)
                if not job:
                    self._send(404, {"error": "Job not found."})
                    return
                self._send(200, {"job": job})
                return
            if path == "/api/ping":
                self._send(200, {"ok": True, "app": APP_NAME, "version": __version__})
                return
            self._send(404, {"error": "Not found"})
        except Exception as exc:  # noqa: BLE001
            self._send(400, {"error": str(exc)})

    # ------------------------------------------------------------- POST
    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._json_body()
            if path == "/api/onboard":
                self._send(200, handle_onboard(body))
                return
            if path == "/api/workspace":
                workspace_raw = str(body.get("workspace") or "").strip()
                if not workspace_raw:
                    raise ValueError("Workspace folder is required.")
                ws = Path(workspace_raw).expanduser()
                if not ws.is_dir():
                    raise ValueError("Workspace folder not found: %s" % ws)
                ws = ws.resolve()
                cfg = config.load_config()
                cfg["workspace"] = str(ws)
                config.save_config(cfg)
                pipeline.get_manager(ws, start_poller=True)
                self._send(200, {"workspace": str(ws)})
                return
            if path == "/api/jobs":
                ws = self._workspace(body.get("workspace"))
                mgr = pipeline.get_manager(ws, start_poller=True)
                job = mgr.submit(body.get("file"), body)
                self._send(200, {"job": job})
                return
            if path == "/api/refetch":
                ws = self._workspace(body.get("workspace"))
                mgr = pipeline.get_manager(ws, start_poller=True)
                job = mgr.refetch(str(body.get("job_id") or ""))
                self._send(200, {"job": job})
                return
            if path == "/api/open":
                ws = Path(self._workspace(body.get("workspace")))
                job_id = str(body.get("job_id") or "")
                if job_id:
                    mgr = pipeline.get_manager(ws, start_poller=True)
                    job = mgr.get_job(job_id)
                    if not job:
                        raise ValueError("Job not found.")
                    target = job.get("output_dir") or ""
                    if not target or not Path(target).exists():
                        cfg = config.load_config()
                        target = str(config.resolve_outputs_root(ws, cfg.get("outputs_subdir") or ".kaggle-outputs"))
                    if not Path(target).exists():
                        Path(target).mkdir(parents=True, exist_ok=True)
                    open_in_file_manager(target)
                    self._send(200, {"ok": True, "path": target})
                    return
                open_in_file_manager(str(ws))
                self._send(200, {"ok": True, "path": str(ws)})
                return
            if path == "/api/install-kaggle":
                ok, output = kaggle_cli.install_kaggle_cli()
                self._send(200, {"ok": ok, "output": output})
                return
            self._send(404, {"error": "Not found"})
        except GitError as exc:
            self._send(400, {"error": str(exc)})
        except GpuMamaError as exc:
            self._send(400, {"error": str(exc)})
        except ValueError as exc:
            self._send(400, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001
            self._send(500, {"error": "Server error: %s" % exc})


GitError = git_ops.GitError


class GpuMamaServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(workspace=None, host="127.0.0.1", port=8765):
    cfg = config.load_config()
    ws_raw = workspace or cfg.get("workspace") or os.getcwd()
    ws_path = Path(ws_raw).expanduser()
    if not ws_path.is_dir():
        ws_path = Path(os.getcwd())
    ws_path = ws_path.resolve()
    pipeline.get_manager(ws_path, start_poller=True)
    try:
        httpd = GpuMamaServer((host, int(port)), Handler)
    except OSError:
        httpd = GpuMamaServer((host, 0), Handler)
    httpd.app = {"initial_workspace": str(ws_path)}
    return httpd, ws_path


def serve(workspace=None, host="127.0.0.1", port=8765, open_browser=True):
    httpd, ws_path = create_server(workspace=workspace, host=host, port=port)
    actual_port = httpd.server_address[1]
    display_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = "http://%s:%d/" % (display_host, actual_port)
    print("%s is running at %s" % (APP_NAME, url))
    print("Workspace: %s" % ws_path)
    print("Press Ctrl+C to stop (running Kaggle jobs keep going on Kaggle).")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        pipeline.stop_all_pollers()
    return 0
