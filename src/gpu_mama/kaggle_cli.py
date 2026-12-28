"""Thin wrapper around the official Kaggle CLI + credential validation."""
import base64
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

from . import __version__, config

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
URL_RE = re.compile(r"https://www\.kaggle\.com/code/[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+")


class GpuMamaError(RuntimeError):
    pass


def strip_ansi(text):
    return ANSI_RE.sub("", str(text or ""))


def find_kaggle():
    override = os.environ.get("GPU_MAMA_KAGGLE_EXE")
    if override:
        return override
    exe = shutil.which("kaggle")
    if exe:
        return exe
    candidates = []
    exe_dir = os.path.dirname(sys.executable)
    for name in ("kaggle.exe", "kaggle", "kaggle.cmd", "kaggle.bat"):
        candidates.append(os.path.join(exe_dir, "Scripts", name))
        candidates.append(os.path.join(exe_dir, name))
    local = os.environ.get("LOCALAPPDATA")
    if local and sys.platform == "win32":
        for py in ("Python313", "Python312", "Python311", "Python310"):
            candidates.append(os.path.join(local, "Programs", "Python", py, "Scripts", "kaggle.exe"))
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return None


def cli_version():
    exe = find_kaggle()
    if not exe:
        return ""
    try:
        cmd = _wrap_cmd(exe, ["--version"])
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        text = strip_ansi((proc.stdout or "") + " " + (proc.stderr or "")).strip()
        return text.splitlines()[0] if text else ""
    except Exception:
        return ""


def _wrap_cmd(exe, args):
    if sys.platform == "win32" and exe.lower().endswith((".cmd", ".bat")):
        return ["cmd", "/c", exe] + list(args)
    return [exe] + list(args)


def _run_kaggle_in_process(args, creds, timeout=180):
    """Run the Kaggle CLI in-process (used when the app is bundled into an .exe/.app and no
    standalone ``kaggle`` executable is available on the user's PATH).

    It imports the bundled ``kaggle.cli`` package, substitutes ``sys.argv`` with the kaggle
    subcommand arguments, captures stdout/stderr and the exit code (``kaggle.cli.main`` calls
    ``exit(1)`` on failure), and restores everything afterwards.
    """
    import io
    import contextlib

    from kaggle.cli import main as kaggle_main

    creds = creds or config.get_kaggle_creds()
    if not creds:
        raise GpuMamaError(
            "Kaggle credentials are missing. Add your Kaggle username and API key in Settings, "
            "or create ~/.kaggle/kaggle.json."
        )

    env = os.environ.copy()
    env["KAGGLE_USERNAME"] = creds["username"]
    env["KAGGLE_KEY"] = creds["key"]
    env["GPU_MAMA"] = "1"
    old_env = {k: os.environ.get(k) for k in ("KAGGLE_USERNAME", "KAGGLE_KEY", "GPU_MAMA")}
    os.environ.update(env)

    old_argv = sys.argv[:]
    sys.argv = ["kaggle"] + list(args)

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    rc = 0
    try:
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                kaggle_main()
            except SystemExit as exc:
                rc = int(exc.code or 0)
    except Exception as exc:  # noqa: BLE001
        rc = 1
        err_buf.write("Failed to run Kaggle CLI: %s" % exc)
    finally:
        sys.argv = old_argv
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    out = strip_ansi(out_buf.getvalue())
    err = strip_ansi(err_buf.getvalue())
    combined = "\n".join(x for x in (out.strip(), err.strip()) if x)
    return rc, combined


def run_kaggle(args, creds=None, timeout=180):
    """Run `kaggle <args>`. Returns (returncode, combined_output). Never raises for CLI errors.

    When the app is frozen into a single-file executable (PyInstaller) there is no separate
    ``kaggle`` console script on PATH, so we fall back to running the bundled Kaggle CLI
    in-process via :func:`_run_kaggle_in_process`.
    """
    exe = find_kaggle()
    if not exe and not getattr(sys, "frozen", False):
        raise GpuMamaError(
            "Kaggle CLI was not found. Install it with:  python -m pip install kaggle  "
            "(then reopen GPU Mama)."
        )
    if exe:
        creds = creds or config.get_kaggle_creds()
        if not creds:
            raise GpuMamaError(
                "Kaggle credentials are missing. Add your Kaggle username and API key in Settings, "
                "or create ~/.kaggle/kaggle.json."
            )
        env = os.environ.copy()
        env["KAGGLE_USERNAME"] = creds["username"]
        env["KAGGLE_KEY"] = creds["key"]
        env["GPU_MAMA"] = "1"
        try:
            proc = subprocess.run(
                _wrap_cmd(exe, args),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return 124, "kaggle %s timed out after %s seconds." % (" ".join(args[:2]), timeout)
        except Exception as exc:
            return 1, "Failed to run Kaggle CLI: %s" % exc
        out = strip_ansi(proc.stdout or "")
        err = strip_ansi(proc.stderr or "")
        combined = "\n".join(x for x in (out.strip(), err.strip()) if x)
        return proc.returncode, combined
    # Bundled / frozen: run Kaggle in-process.
    return _run_kaggle_in_process(args, creds, timeout=timeout)


def parse_kernel_status(output):
    """Parse `kaggle kernels status` text. Handles old ('complete') and new ('KernelWorkerStatus.COMPLETE')."""
    m = re.search(r'status\s+"?([A-Za-z_.]+)"?', str(output or ""), re.I)
    if not m:
        return ""
    token = m.group(1).rstrip(".")
    return token.split(".")[-1].lower()


def parse_pushed_url(output):
    m = URL_RE.search(str(output or ""))
    if not m:
        return ""
    return m.group(0).rstrip(".,)")


VERSION_RE = re.compile(r"kernel\s+version\s+(\d+)", re.I)


def parse_kernel_version(output):
    """Extract N from 'Kernel version N successfully pushed'. Returns int or 0."""
    m = VERSION_RE.search(str(output or ""))
    try:
        return int(m.group(1)) if m else 0
    except Exception:
        return 0


def slugify_title(title):
    text = str(title or "").strip().lower()
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"[^a-z0-9\-]+", "", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text[:50].strip("-")


def validate_credentials(username, key, timeout=20):
    """Check Kaggle username + API key against Kaggle's REST API.

    Returns (status, message) where status is 'ok', 'invalid' or 'network'.
    """
    username = str(username or "").strip()
    key = str(key or "").strip()
    if not username or not key:
        return "invalid", "Kaggle username and API key are both required."
    url = "https://www.kaggle.com/api/v1/kernels/list?user=%s&pageSize=1" % urllib.parse.quote(username)
    req = urllib.request.Request(url)
    token = base64.b64encode(("%s:%s" % (username, key)).encode("utf-8")).decode("ascii")
    req.add_header("Authorization", "Basic " + token)
    req.add_header("User-Agent", "GpuMama/%s" % __version__)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if 200 <= resp.status < 300:
                return "ok", "Kaggle credentials verified for %s." % username
            return "invalid", "Kaggle returned HTTP %s while checking the credentials." % resp.status
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return (
                "invalid",
                "Kaggle rejected that username/API key (HTTP %s). Create a new token at "
                "https://www.kaggle.com/settings and try again." % exc.code,
            )
        return "network", "Kaggle returned HTTP %s while checking the credentials." % exc.code
    except Exception as exc:
        return "network", "Could not reach Kaggle to verify the credentials (%s)." % exc


def install_kaggle_cli(timeout=300):
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--user", "--upgrade", "kaggle"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception as exc:
        return False, "pip install failed: %s" % exc
    tail = "\n".join(strip_ansi((proc.stdout or "") + "\n" + (proc.stderr or "")).strip().splitlines()[-12:])
    return proc.returncode == 0, tail
