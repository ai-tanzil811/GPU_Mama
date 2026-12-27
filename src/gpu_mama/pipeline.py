"""Core pipeline: package a notebook/script, upload local data, push to GitHub, launch on Kaggle, fetch outputs."""
import base64
import copy
import datetime
import hashlib
import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from . import config, git_ops, kaggle_cli, notify, ops
from .kaggle_cli import GpuMamaError

ACTIVE_STATUSES = ("queued", "packaging", "pushing_github", "launching", "running", "fetching")
TERMINAL_STATUSES = ("complete", "error", "cancel")
TERMINAL_REMOTE = {"complete", "error", "cancel", "cancelled"}
POLL_INTERVAL = float(os.environ.get("GPU_MAMA_POLL_INTERVAL", "20"))
MAX_POLL_ERRORS = 15
MAX_LOG_LINES = 800
MAX_KAGGLE_LOG_LINES = 400


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, str):
        parts = value.replace("\r", "\n").replace(",", "\n").split("\n")
        return [p.strip() for p in parts if p.strip()]
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            out.extend(_as_list(str(item)))
        return out
    return [str(value).strip()]


def _as_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _req_mode(value):
    """Return 'auto' | 'on' | 'off'."""
    if value is None:
        return "auto"
    if isinstance(value, bool):
        return "on" if value else "off"
    text = str(value).strip().lower()
    if text in ("", "auto", "default"):
        return "auto"
    if text in ("1", "true", "yes", "on"):
        return "on"
    return "off"


def default_title_for(file_rel):
    stem = Path(file_rel).stem
    stem = stem.replace("_", " ").replace("-", " ").strip()
    stem = " ".join(stem.split())
    if len(stem) < 5:
        stem = (stem + " run").strip()
    return stem[:80]


def requirements_snippet(req_text):
    """Python lines that materialize requirements.txt in /kaggle/working and pip install it."""
    b64 = base64.b64encode(req_text.encode("utf-8")).decode("ascii")
    return [
        "# gpu-mama: install requirements.txt (injected automatically; your original file is untouched)",
        "import base64 as _ks_b64, pathlib as _ks_pathlib, subprocess as _ks_subprocess, sys as _ks_sys",
        "_ks_req = _ks_b64.b64decode('%s').decode('utf-8')" % b64,
        "_ks_req_path = _ks_pathlib.Path('/kaggle/working/requirements.txt')",
        "_ks_req_path.write_text(_ks_req, encoding='utf-8')",
        "_ks_subprocess.check_call([_ks_sys.executable, '-m', 'pip', 'install', '-q', '-r', str(_ks_req_path)])",
        "",
    ]


def inject_requirements(source, ext, req_text):
    """Return the code text with requirements installation prepended. Never touches the source file."""
    text = source.read_text(encoding="utf-8")
    if ext == ".py":
        return "\n".join(requirements_snippet(req_text)) + "\n" + text
    try:
        nb = json.loads(text)
    except Exception as exc:
        raise ValueError("not a valid notebook (%s)" % exc)
    cells = nb.get("cells")
    if not isinstance(cells, list):
        raise ValueError("notebook has no cells list")
    snippet = requirements_snippet(req_text)
    new_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"gpu_mama": "requirements"},
        "outputs": [],
        "source": [line if line.endswith("\n") else line + "\n" for line in snippet],
    }
    cells.insert(0, new_cell)
    return json.dumps(nb, indent=1)


def find_requirements(source, workspace):
    """Look for requirements.txt next to the source file, then in the workspace root."""
    for candidate in (source.parent / "requirements.txt", Path(workspace) / "requirements.txt"):
        try:
            if candidate.is_file() and candidate.resolve() != source:
                return candidate
        except OSError:
            continue
    return None


class PipelineError(GpuMamaError):
    pass


class ShipManager:
    """Owns jobs for one workspace. Thread-safe; one background poller per workspace."""

    def __init__(self, workspace):
        self.workspace = Path(workspace).expanduser().resolve()
        self.store_dir = self.workspace / ".gpu-mama"
        self.jobs_path = self.store_dir / "jobs.json"
        self.lock = threading.RLock()
        self.jobs = self._load_jobs()
        self._checking = set()
        self._stop = threading.Event()
        self._poller = None
        self._recover()

    # ------------------------------------------------------------------ storage
    def _load_jobs(self):
        try:
            with open(self.jobs_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            jobs = data.get("jobs", []) if isinstance(data, dict) else []
            if isinstance(jobs, list):
                return [j for j in jobs if isinstance(j, dict) and j.get("id")]
        except Exception:
            pass
        return []

    def _save(self):
        with self.lock:
            self.store_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.jobs_path.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"jobs": self.jobs}, fh, indent=2, default=str)
            os.replace(tmp, self.jobs_path)

    def _recover(self):
        changed = False
        with self.lock:
            for job in self.jobs:
                st = job.get("status")
                if st == "fetching":
                    # interrupted mid-download: let the poller see it as running and retry
                    job["status"] = "running"
                    job.setdefault("log", []).append("[recovered] Tool was closed while downloading outputs; will retry.")
                    changed = True
                elif st in ("queued", "packaging", "pushing_github", "launching"):
                    job["status"] = "error"
                    job["error"] = "Interrupted when the tool was closed before the job was launched."
                    job.setdefault("log", []).append("[recovered] Job was interrupted before launch. Press Push & Run to try again.")
                    job["updated_at"] = time.time()
                    changed = True
                job.setdefault("kernel_version", job.get("kernel_version") or 0)
                job.setdefault("kaggle_log", "")
                job.setdefault("versions", [])
            if changed:
                self._save()

    # ------------------------------------------------------------------ helpers
    def _scrub(self, text):
        text = str(text or "")
        try:
            creds = config.get_kaggle_creds() or {}
            key = creds.get("key") or ""
            if key:
                text = text.replace(key, "***")
        except Exception:
            pass
        try:
            token = config.load_config().get("github_token") or ""
            if token:
                text = text.replace(token, "***")
        except Exception:
            pass
        return text

    def _append_log(self, job_id, text, save=True):
        from .kaggle_cli import strip_ansi

        lines = str(strip_ansi(text)).replace("\r\n", "\n").replace("\r", "\n").split("\n")
        lines = [self._scrub(line.rstrip()) for line in lines if line.strip() != "" or len(lines) == 1]
        with self.lock:
            job = self._find(job_id)
            if not job:
                return
            log = job.setdefault("log", [])
            log.extend(lines)
            if len(log) > MAX_LOG_LINES:
                del log[: len(log) - MAX_LOG_LINES]
            job["updated_at"] = time.time()
            if save:
                self._save()

    def _find(self, job_id):
        for job in self.jobs:
            if job.get("id") == job_id:
                return job
        return None

    def _set(self, job_id, save=True, **fields):
        with self.lock:
            job = self._find(job_id)
            if not job:
                return None
            job.update(fields)
            job["updated_at"] = time.time()
            if save:
                self._save()
            return copy.deepcopy(job)

    def _fail(self, job_id, message):
        self._append_log(job_id, "ERROR: " + str(message))
        job = self._set(job_id, status="error", error=self._scrub(str(message)), finished_at=time.time())
        if job:
            self._notify("GPU Mama: run failed", "%s - %s" % (job.get("file", ""), str(message)[:160]))

    def _notify(self, title, message):
        try:
            notify.notify(title, message)
        except Exception:
            pass

    def list_jobs(self):
        with self.lock:
            jobs = copy.deepcopy(self.jobs)
        jobs.sort(key=lambda j: j.get("created_at") or 0, reverse=True)
        return jobs

    def get_job(self, job_id):
        with self.lock:
            job = self._find(job_id)
            return copy.deepcopy(job) if job else None

    # ------------------------------------------------------------------ submit
    def submit(self, file_rel, options=None):
        options = dict(options or {})
        if not file_rel or not str(file_rel).strip():
            raise PipelineError("Choose a notebook (.ipynb) or Python script (.py) first.")
        target = Path(str(file_rel))
        if not target.is_absolute():
            target = self.workspace / target
        target = target.resolve()
        try:
            rel = target.relative_to(self.workspace).as_posix()
        except ValueError:
            raise PipelineError("The file must be inside the workspace folder.")
        if not target.is_file():
            raise PipelineError("File not found: %s" % rel)
        ext = target.suffix.lower()
        if ext not in (".ipynb", ".py"):
            raise PipelineError("Only Jupyter notebooks (.ipynb) and Python scripts (.py) are supported.")
        accelerator = str(options.get("accelerator") or "gpu").strip().lower()
        if accelerator not in config.ACCELERATORS:
            raise PipelineError("Accelerator must be one of: gpu, tpu, none.")
        opts = {
            "accelerator": accelerator,
            "internet": _as_bool(options.get("internet"), True),
            "private": _as_bool(options.get("private"), True),
            "push_github": _as_bool(options.get("push_github"), True),
            "title": str(options.get("title") or "").strip(),
            "slug": str(options.get("slug") or "").strip(),
            "datasets": _as_list(options.get("datasets")),
            "competitions": _as_list(options.get("competitions")),
            "kernel_sources": _as_list(options.get("kernel_sources")),
            "model_sources": _as_list(options.get("model_sources")),
            "local_datasets": _as_list(options.get("local_datasets")),
            "install_requirements": _req_mode(options.get("install_requirements", options.get("requirements"))),
            "no_run": _as_bool(options.get("no_run"), False),
            "machine_shape": str(options.get("machine_shape") or "").strip(),
        }
        timeout = options.get("timeout_seconds")
        if timeout not in (None, ""):
            try:
                timeout = int(timeout)
                if timeout > 0:
                    opts["timeout_seconds"] = timeout
            except Exception:
                pass
        now = time.time()
        job = {
            "id": "j" + time.strftime("%Y%m%d-%H%M%S", time.localtime(now)) + "-" + secrets.token_hex(2),
            "file": rel,
            "options": opts,
            "status": "queued",
            "created_at": now,
            "updated_at": now,
            "started_at": None,
            "finished_at": None,
            "kernel_slug": "",
            "kernel_version": 0,
            "url": "",
            "title": opts["title"] or default_title_for(rel),
            "output_dir": "",
            "latest_dir": "",
            "files": [],
            "github": None,
            "remote_status": "",
            "poll_errors": 0,
            "requirements_file": "",
            "uploaded_datasets": [],
            "kaggle_log": "",
            "log": [],
        }
        with self.lock:
            self.jobs.append(job)
            self._save()
        self._append_log(
            job["id"],
            "Job %s queued: %s (accelerator=%s, internet=%s, private=%s)" % (
                job["id"], rel, opts["accelerator"], opts["internet"], opts["private"]),
        )
        t = threading.Thread(target=self._run_job, args=(job["id"],), name="gpumama-" + job["id"], daemon=True)
        t.start()
        return copy.deepcopy(job)

    # ------------------------------------------------------------------ job worker
    def _choose_kernel_name(self, job_id, title, explicit_slug, file_rel):
        if explicit_slug:
            base = kaggle_cli.slugify_title(explicit_slug) or "kernel-run"
            return base
        base = kaggle_cli.slugify_title(title) or kaggle_cli.slugify_title(Path(file_rel).stem) or "kernel-run"
        with self.lock:
            used_by_other = set()
            for j in self.jobs:
                if j.get("id") == job_id:
                    continue
                slug = str(j.get("kernel_slug") or "")
                if "/" in slug and j.get("file") != file_rel:
                    used_by_other.add(slug.split("/", 1)[1].lower())
        if base.lower() in used_by_other:
            suffix = hashlib.md5(file_rel.encode("utf-8")).hexdigest()[:6]
            base = (base[:43].rstrip("-") + "-" + suffix)
        return base

    def _run_job(self, job_id):
        try:
            job = self.get_job(job_id)
            if not job:
                return
            opts = job["options"]
            rel = job["file"]
            cfg = config.load_config()

            # --- credentials
            creds = config.get_kaggle_creds()
            if not creds:
                raise PipelineError(
                    "Kaggle credentials are not configured. Open Settings and add your Kaggle "
                    "username and API key (or create ~/.kaggle/kaggle.json)."
                )
            username = creds["username"]

            # --- package the kernel
            self._set(job_id, status="packaging", started_at=time.time())
            self._append_log(job_id, "Packaging %s for Kaggle..." % rel)
            source = (self.workspace / rel).resolve()
            if not source.is_file():
                raise PipelineError("File not found: %s" % rel)
            ext = source.suffix.lower()
            kernel_type = "notebook" if ext == ".ipynb" else "script"

            title = opts.get("title") or default_title_for(rel)
            explicit_slug = opts.get("slug") or ""
            if explicit_slug and not opts.get("title"):
                pretty = explicit_slug.replace("-", " ").replace("_", " ").strip().title()
                if pretty:
                    title = pretty if len(pretty) >= 5 else (pretty + " run")
            if len(title) < 5:
                title = title + " run"
            title = title[:80]
            kernel_name = self._choose_kernel_name(job_id, title, explicit_slug, rel)
            kernel_id = "%s/%s" % (username, kernel_name)
            kernel_dir = self.store_dir / "kernels" / kernel_name
            if kernel_dir.exists():
                shutil.rmtree(kernel_dir, ignore_errors=True)
            kernel_dir.mkdir(parents=True, exist_ok=True)
            code_file = kernel_name + ext
            dest = kernel_dir / code_file

            # --- requirements.txt injection (auto/on/off)
            req_mode = opts.get("install_requirements", "auto")
            req_file = find_requirements(source, self.workspace) if req_mode != "off" else None
            req_note = ""
            if req_file is not None and not opts.get("internet"):
                self._append_log(job_id, "requirements.txt found (%s) but internet is OFF - skipping pip install." % req_file.name)
                req_file = None
            if req_file is not None:
                try:
                    req_text = req_file.read_text(encoding="utf-8", errors="replace")
                    dest.write_text(inject_requirements(source, ext, req_text), encoding="utf-8")
                    req_note = str(req_file)
                    self._append_log(job_id, "Will install requirements from %s before running." % req_file)
                    self._set(job_id, requirements_file=req_note)
                except Exception as exc:  # noqa: BLE001
                    if req_mode == "on":
                        raise PipelineError("Could not inject requirements.txt: %s" % exc)
                    self._append_log(job_id, "Could not use requirements.txt (%s) - uploading the original file." % exc)
                    shutil.copy2(source, dest)
            elif req_mode == "on":
                self._append_log(job_id, "Install requirements requested, but no requirements.txt was found next to the file or in the workspace root.")
                shutil.copy2(source, dest)
            else:
                shutil.copy2(source, dest)

            acc = opts["accelerator"]
            metadata = {
                "id": kernel_id,
                "title": title,
                "code_file": code_file,
                "language": "python",
                "kernel_type": kernel_type,
                "is_private": bool(opts["private"]),
                "enable_gpu": acc == "gpu",
                "enable_tpu": acc == "tpu",
                "enable_internet": bool(opts["internet"]),
                "dataset_sources": list(opts.get("datasets") or []),
                "competition_sources": list(opts.get("competitions") or []),
                "kernel_sources": list(opts.get("kernel_sources") or []),
                "model_sources": list(opts.get("model_sources") or []),
            }
            if opts.get("machine_shape"):
                metadata["machine_shape"] = opts["machine_shape"]
            meta_path = kernel_dir / "kernel-metadata.json"

            def write_metadata():
                with open(meta_path, "w", encoding="utf-8") as fh:
                    json.dump(metadata, fh, indent=2)

            write_metadata()
            self._set(job_id, kernel_slug=kernel_id, title=title,
                      url="https://www.kaggle.com/code/%s" % kernel_id)
            acc_label = {"gpu": "GPU", "tpu": "TPU", "none": "CPU only"}[acc]
            self._append_log(
                job_id,
                "Kernel: %s | %s | internet %s | %s" % (
                    kernel_id, acc_label, "on" if opts["internet"] else "off",
                    "private" if opts["private"] else "public"),
            )
            if acc == "tpu" and not opts.get("machine_shape"):
                self._append_log(job_id, "Note: using Kaggle's default TPU shape. Add a machine shape in Advanced if you need a specific TPU/GPU type.")

            # --- upload local data folders as Kaggle datasets and attach them
            uploaded = []
            for local_folder in opts.get("local_datasets") or []:
                self._append_log(job_id, "Uploading local data folder '%s' as a Kaggle dataset..." % local_folder)
                try:
                    dataset_id = ops.upload_dataset(
                        local_folder,
                        workspace=self.workspace,
                        log=lambda msg, jid=job_id: self._append_log(jid, "  [data] " + str(msg)),
                    )
                except Exception as exc:  # noqa: BLE001
                    raise PipelineError("Uploading local data folder '%s' failed: %s" % (local_folder, exc))
                uploaded.append(dataset_id)
                if dataset_id not in metadata["dataset_sources"]:
                    metadata["dataset_sources"].append(dataset_id)
            if uploaded:
                write_metadata()
                self._set(job_id, uploaded_datasets=uploaded)
                self._append_log(job_id, "Attached datasets: %s" % ", ".join(uploaded))

            # --- optional GitHub push
            if opts.get("push_github") and cfg.get("github_repo"):
                self._set(job_id, status="pushing_github")
                token = cfg.get("github_token") or ""
                outputs_sub = str(cfg.get("outputs_subdir") or ".kaggle-outputs").strip()
                excludes = []
                if outputs_sub and not Path(outputs_sub).is_absolute():
                    excludes.append(outputs_sub.replace("\\", "/").strip("/") + "/")
                excludes += [".kaggle-outputs/", "downloads/"]
                try:
                    res = git_ops.push_to_github(
                        self.workspace,
                        cfg["github_repo"],
                        cfg.get("github_branch") or "main",
                        token,
                        "gpu-mama: run %s" % rel,
                        [rel],
                        excludes=excludes,
                        log=lambda msg, jid=job_id: self._append_log(jid, msg),
                    )
                    self._set(job_id, github=res)
                except git_ops.GitError as exc:
                    raise PipelineError("GitHub push failed: %s" % exc)
            elif opts.get("push_github"):
                self._append_log(job_id, "GitHub repo is not configured - skipping GitHub push.")
            else:
                self._append_log(job_id, "GitHub push disabled for this run.")

            # --- launch on Kaggle
            self._set(job_id, status="launching")
            self._append_log(job_id, "Pushing kernel to Kaggle...")
            push_args = ["kernels", "push", "-p", str(kernel_dir)]
            if opts.get("timeout_seconds"):
                push_args += ["--timeout", str(opts["timeout_seconds"])]
            if opts.get("no_run"):
                push_args.append("--no-run")
            rc, out = kaggle_cli.run_kaggle(push_args, creds=creds, timeout=300)
            rc, out = self._sanitize_output(out, rc)
            self._append_log(job_id, out or "(no output)")
            failed = rc != 0 or "Kernel push error" in out or "Traceback (most recent call last)" in out
            if failed:
                raise PipelineError(
                    "Kaggle push failed (exit code %s). See the job log above for details." % rc
                )
            url = kaggle_cli.parse_pushed_url(out) or job.get("url")
            remote_version = kaggle_cli.parse_kernel_version(out)
            if not remote_version:
                with self.lock:
                    prev_versions = [int(j.get("kernel_version") or 0) for j in self.jobs
                                     if j.get("kernel_slug") == kernel_id and j.get("id") != job_id]
                remote_version = (max(prev_versions) if prev_versions else 0) + 1
            if opts.get("no_run"):
                self._append_log(job_id, "Saved kernel version %s on Kaggle without running (--no-run)." % remote_version)
                self._set(job_id, status="complete", kernel_version=remote_version, url=url,
                          remote_status="saved", finished_at=time.time())
                return
            self._append_log(job_id, "Launched on Kaggle (version %s). It keeps running even if this app or your PC is turned off." % remote_version)
            self._set(job_id, status="running", remote_status="queued", url=url, poll_errors=0, kernel_version=remote_version)
        except PipelineError as exc:
            self._fail(job_id, exc)
        except GpuMamaError as exc:
            self._fail(job_id, exc)
        except Exception as exc:  # noqa: BLE001
            self._fail(job_id, "Unexpected error: %s" % exc)

    def _sanitize_output(self, out, rc):
        return rc, self._scrub(out or "")

    # ------------------------------------------------------------------ polling + fetch
    def start_poller(self, interval=POLL_INTERVAL):
        with self.lock:
            if self._poller and self._poller.is_alive():
                return
            self._stop.clear()
            self._poller = threading.Thread(
                target=self._poll_loop, args=(interval,), name="gpumama-poller", daemon=True
            )
            self._poller.start()

    def stop_poller(self):
        self._stop.set()

    def _poll_loop(self, interval):
        while not self._stop.is_set():
            try:
                self.check_active_jobs()
            except Exception:
                pass
            self._stop.wait(interval)

    def check_active_jobs(self):
        for job in self.list_jobs():
            if job.get("status") == "running":
                self.check_job(job["id"])

    def check_job(self, job_id):
        """Ask Kaggle for the status; if terminal, download outputs. Safe to call from anywhere."""
        job = self.get_job(job_id)
        if not job or job.get("status") != "running":
            return self.get_job(job_id)
        kernel_id = job.get("kernel_slug")
        if not kernel_id:
            return job
        with self.lock:
            if job_id in self._checking:
                return self.get_job(job_id)
            self._checking.add(job_id)
        try:
            rc, out = kaggle_cli.run_kaggle(["kernels", "status", kernel_id], timeout=60)
            status = kaggle_cli.parse_kernel_status(out) if rc == 0 else ""
            if not status:
                with self.lock:
                    cur = self._find(job_id)
                    if not cur or cur.get("status") != "running":
                        return self.get_job(job_id)
                    cur["poll_errors"] = int(cur.get("poll_errors") or 0) + 1
                    cur["last_poll_error"] = self._scrub(out[:400])
                    cur["updated_at"] = time.time()
                    errors = cur["poll_errors"]
                    self._save()
                if errors >= MAX_POLL_ERRORS:
                    self._fail(job_id, "Could not read Kaggle status after %d attempts: %s" % (errors, out[:300]))
                return self.get_job(job_id)
            with self.lock:
                cur = self._find(job_id)
                if not cur or cur.get("status") != "running":
                    return self.get_job(job_id)
                cur["poll_errors"] = 0
                prev = cur.get("remote_status") or ""
                cur["remote_status"] = status
                cur["updated_at"] = time.time()
                self._save()
            if status != prev and status not in TERMINAL_REMOTE:
                self._append_log(job_id, "Kaggle status: %s" % status)
            if status in TERMINAL_REMOTE:
                self._append_log(job_id, "Kaggle reports status: %s. Downloading outputs..." % status)
                self._set(job_id, status="fetching")
                self._fetch_outputs(job_id, status)
            return self.get_job(job_id)
        except Exception as exc:  # noqa: BLE001
            self._append_log(job_id, "Polling error: %s" % exc)
            return self.get_job(job_id)
        finally:
            with self.lock:
                self._checking.discard(job_id)

    def _fetch_kernel_log(self, kernel_id):
        try:
            rc, out = kaggle_cli.run_kaggle(["kernels", "logs", kernel_id], timeout=120)
            if rc == 0 and out and out.strip():
                return self._scrub(out).strip()
        except Exception:
            pass
        return ""

    def refresh_kernel_log(self, job_id):
        """Fetch the Kaggle execution log for a job and store it in job['kaggle_log']."""
        job = self.get_job(job_id)
        if not job:
            raise PipelineError("Job not found.")
        kernel_id = job.get("kernel_slug")
        if not kernel_id:
            raise PipelineError("This job was never launched on Kaggle.")
        text = self._fetch_kernel_log(kernel_id)
        if not text:
            text = "(Kaggle returned no execution log yet. The run may still be starting.)"
        lines = text.splitlines()
        if len(lines) > MAX_KAGGLE_LOG_LINES:
            lines = lines[-MAX_KAGGLE_LOG_LINES:]
        self._set(job_id, kaggle_log="\n".join(lines))
        return self.get_job(job_id)

    def _output_dir_for(self, job, outputs_root, slug_name):
        version = int(job.get("kernel_version") or 0) or 1
        return outputs_root / slug_name / ("v%d" % version)

    def _fetch_outputs(self, job_id, remote_status):
        try:
            job = self.get_job(job_id)
            cfg = config.load_config()
            kernel_id = job["kernel_slug"]
            slug_name = kernel_id.split("/", 1)[1]
            outputs_root = config.resolve_outputs_root(self.workspace, cfg.get("outputs_subdir") or ".kaggle-outputs")
            out_dir = self._output_dir_for(job, outputs_root, slug_name)
            latest_dir = outputs_root / slug_name / "latest"
            if out_dir.exists():
                shutil.rmtree(out_dir, ignore_errors=True)
            out_dir.mkdir(parents=True, exist_ok=True)
            self._append_log(job_id, "Saving outputs to: %s" % out_dir)

            # Best-effort: keep the Kaggle execution log alongside the output files.
            kernel_log = self._fetch_kernel_log(kernel_id)
            if kernel_log:
                try:
                    (out_dir / "kernel.log").write_text(kernel_log + "\n", encoding="utf-8")
                    lines = kernel_log.splitlines()
                    self._set(job_id, kaggle_log="\n".join(lines[-MAX_KAGGLE_LOG_LINES:]))
                except Exception:
                    pass

            rc, out = kaggle_cli.run_kaggle(
                ["kernels", "output", kernel_id, "-p", str(out_dir)], timeout=1800
            )
            rc, out = self._sanitize_output(out, rc)
            if out:
                self._append_log(job_id, out)
            if rc != 0:
                self._append_log(job_id, "Note: kaggle kernels output exited with code %s (some runs produce no files)." % rc)

            downloaded = []
            for root, _dirs, names in os.walk(out_dir):
                for name in names:
                    if name == "run-summary.txt":
                        continue
                    p = Path(root) / name
                    downloaded.append(p.relative_to(out_dir).as_posix())
            downloaded.sort()
            final_status = "complete" if remote_status == "complete" else ("cancel" if remote_status.startswith("cancel") else "error")

            lines = [
                "GPU Mama run summary",
                "========================",
                "Kernel:   %s" % kernel_id,
                "Version:  %s" % (job.get("kernel_version") or 1),
                "URL:      https://www.kaggle.com/code/%s" % kernel_id,
                "Status:   %s" % remote_status.upper(),
                "File:     %s" % job.get("file", ""),
                "Run at:   %s" % _now_iso(),
                "Saved to: %s" % out_dir,
                "Latest:   %s" % latest_dir,
                "",
                "Output files (%d):" % len(downloaded),
            ]
            lines += ["  " + f for f in downloaded] or ["  (none returned by Kaggle)"]
            if job.get("requirements_file"):
                lines += ["", "Installed requirements from: %s" % job["requirements_file"]]
            if job.get("uploaded_datasets"):
                lines += ["Uploaded datasets: " + ", ".join(job["uploaded_datasets"])]
            if remote_status != "complete":
                lines += ["", "The run did not complete successfully. Check kernel.log above, the job log, or the Kaggle page for details."]
            (out_dir / "run-summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            saved_files = downloaded + ["run-summary.txt"]

            # mirror the newest output to <slug>/latest for a stable path
            mirrored = ""
            try:
                if latest_dir.exists():
                    shutil.rmtree(latest_dir, ignore_errors=True)
                shutil.copytree(out_dir, latest_dir)
                mirrored = str(latest_dir)
            except Exception as exc:  # noqa: BLE001
                self._append_log(job_id, "Note: could not update the 'latest' copy (%s)." % exc)

            self._append_log(
                job_id,
                "Outputs saved (%d file%s): %s" % (
                    len(downloaded), "" if len(downloaded) == 1 else "s", out_dir),
                save=False,
            )
            self._set(job_id, status=final_status, output_dir=str(out_dir), latest_dir=mirrored,
                      files=saved_files, finished_at=time.time(), remote_status=remote_status)
            if final_status == "complete":
                self._notify("GPU Mama: run complete", "%s finished - %d output file(s) saved to %s" % (
                    job.get("file", "Run"), len(downloaded), out_dir))
            else:
                self._notify("GPU Mama: run %s" % final_status, "%s on Kaggle - check the log in GPU Mama." % (
                    job.get("file", "Run")))
        except Exception as exc:  # noqa: BLE001
            self._fail(job_id, "Kernel finished (%s) but saving outputs failed: %s" % (remote_status, exc))

    def wait_for_job(self, job_id, timeout=None, interval=5.0, on_change=None):
        """Blocking helper for CLI --wait. Returns the final job dict."""
        deadline = time.time() + timeout if timeout else None
        last_status = None
        last_remote = None
        try:
            override = float(os.environ.get("GPU_MAMA_WAIT_INTERVAL", "0") or 0)
        except Exception:
            override = 0.0
        if override > 0:
            interval = override
        while True:
            job = self.get_job(job_id)
            if not job:
                return None
            if job.get("status") == "running":
                job = self.check_job(job_id) or job
            if on_change and (job.get("status") != last_status or job.get("remote_status") != last_remote):
                last_status, last_remote = job.get("status"), job.get("remote_status")
                try:
                    on_change(job)
                except Exception:
                    pass
            if job.get("status") in TERMINAL_STATUSES:
                return job
            if deadline and time.time() > deadline:
                return job
            # poll quickly while the job is still packaging/launching, then at the normal interval
            sleep_for = interval if job.get("status") == "running" else min(interval, 0.5)
            time.sleep(max(0.05, sleep_for))

    def refetch(self, job_id):
        """Re-run the status check / output download for a job that has a kernel."""
        job = self.get_job(job_id)
        if not job:
            raise PipelineError("Job not found.")
        if not job.get("kernel_slug"):
            raise PipelineError("This job was never launched on Kaggle.")
        if job.get("status") in ("queued", "packaging", "pushing_github", "launching", "fetching"):
            raise PipelineError("This job is still busy; wait for it to finish.")
        if job.get("remote_status") == "saved":
            raise PipelineError("This job was saved with --no-run; there are no outputs to fetch.")
        with self.lock:
            cur = self._find(job_id)
            cur["status"] = "running"
            cur["remote_status"] = ""
            cur["poll_errors"] = 0
            cur["finished_at"] = None
            cur["updated_at"] = time.time()
            self._save()
        self._append_log(job_id, "Re-checking Kaggle status and fetching outputs again...")
        t = threading.Thread(target=self.check_job, args=(job_id,), daemon=True)
        t.start()
        return self.get_job(job_id)


# ---------------------------------------------------------------- manager registry
_registry_lock = threading.RLock()
_managers = {}


def _ws_key(ws):
    return str(ws).lower() if os.name == "nt" else str(ws)


def get_manager(workspace, start_poller=True):
    ws = Path(workspace).expanduser().resolve()
    key = _ws_key(ws)
    with _registry_lock:
        mgr = _managers.get(key)
        if mgr is None:
            mgr = ShipManager(ws)
            _managers[key] = mgr
        if start_poller:
            mgr.start_poller()
        return mgr


def stop_all_pollers():
    with _registry_lock:
        for mgr in _managers.values():
            mgr.stop_poller()
