"""Optional GitHub push for GPU Mama (uses the local git CLI, no gh dependency)."""
import os
import re
import shutil
import subprocess

from .kaggle_cli import GpuMamaError


class GitError(GpuMamaError):
    pass


def remote_base():
    """Base URL for git remotes (overridable for self-hosted/testing via env)."""
    return os.environ.get("GPU_MAMA_GITHUB_BASE", "https://github.com").rstrip("/")


def git_exe():
    exe = shutil.which("git")
    if not exe:
        raise GitError(
            "git is not installed or not on PATH. Install Git from https://git-scm.com/downloads "
            "or uncheck 'Push to GitHub' in the run settings."
        )
    return exe


def normalize_repo(repo):
    """Accept 'owner/repo', https URL or SSH URL. Returns (owner/repo, https_clone_url)."""
    text = str(repo or "").strip().rstrip("/")
    if not text:
        raise GitError("GitHub repo is empty.")
    if text.startswith("git@github.com:"):
        text = text[len("git@github.com:"):]
    elif "github.com/" in text:
        text = text.split("github.com/", 1)[1]
    elif "github.com:" in text:
        text = text.split("github.com:", 1)[1]
    if text.lower().endswith(".git"):
        text = text[:-4]
    text = text.strip("/")
    if not re.fullmatch(r"[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+", text):
        raise GitError(
            "GitHub repo must look like 'owner/repo' or 'https://github.com/owner/repo'."
        )
    return text, "https://github.com/%s.git" % text


def sanitize(text, token=""):
    out = str(text or "")
    if token:
        out = out.replace(token, "***")
        out = out.replace(token.replace("/", "%2F"), "***")
    out = re.sub(r"https://[^@\s/]+@github\.com", "https://***@github.com", out)
    out = re.sub(r"gh[pousr]_[A-Za-z0-9_]{10,}", "***", out)
    return out


def _run(args, cwd, timeout=120, env=None, token=""):
    try:
        proc = subprocess.run(
            [git_exe()] + list(args),
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        raise GitError("git %s timed out after %ss" % (args[0] if args else "", timeout))
    except Exception as exc:
        raise GitError(sanitize("git failed to start: %s" % exc, token))
    out = sanitize(((proc.stdout or "") + "\n" + (proc.stderr or "")).strip(), token)
    return proc.returncode, out


def _ensure_exclude(workspace, patterns):
    git_dir = workspace / ".git"
    info_dir = git_dir / "info"
    info_dir.mkdir(parents=True, exist_ok=True)
    exclude = info_dir / "exclude"
    existing = ""
    if exclude.exists():
        existing = exclude.read_text(encoding="utf-8", errors="replace")
    lines = set(line.strip() for line in existing.splitlines())
    missing = [p for p in patterns if p and p not in lines]
    if missing:
        with open(exclude, "a", encoding="utf-8") as fh:
            if existing and not existing.endswith("\n"):
                fh.write("\n")
            fh.write("\n# GPU Mama local state\n")
            for p in missing:
                fh.write(p + "\n")


def push_to_github(workspace, repo, branch, token, message, files, excludes=None, log=None):
    """Commit `files` (paths relative to workspace) and push to the GitHub repo.

    Returns dict with repo, branch, committed (bool). Raises GitError on failure.
    Token (if any) is only used in the push URL and never written to .git/config or logs.
    """
    ws = workspace
    repo_slug, _ = normalize_repo(repo)
    base = remote_base()
    clean_url = "%s/%s.git" % (base, repo_slug)
    branch = (str(branch or "").strip() or "main").replace(" ", "-")
    token = str(token or "").strip()
    log = log or (lambda *_: None)

    def run(args, timeout=120, env=None):
        rc, out = _run(args, ws, timeout=timeout, env=env, token=token)
        return rc, out

    # 1. init repo if needed
    if not (ws / ".git").exists():
        log("Initializing git repository...")
        rc, out = run(["init"])
        if rc != 0:
            raise GitError("git init failed: " + out)
    else:
        log("Using existing git repository.")

    # 2. local identity (only if unset)
    rc, name = run(["config", "user.name"])
    if rc != 0 or not name.strip():
        run(["config", "user.name", "GPU Mama"])
    rc, email = run(["config", "user.email"])
    if rc != 0 or not email.strip():
        run(["config", "user.email", "gpu-mama@users.noreply.github.com"])

    # 3. keep tool state and outputs out of the repo
    default_excludes = [".gpu-mama/", ".kaggle-automation/", "dataset-metadata.json"]
    _ensure_exclude(ws, default_excludes + list(excludes or []))

    # 4. stage + commit the shipped files
    clean_files = []
    for f in files:
        f = str(f).replace("\\", "/").strip()
        if f:
            clean_files.append(f)
    rc, out = run(["add", "--"] + clean_files)
    if rc != 0:
        raise GitError("git add failed: " + out)

    rc, status = run(["diff", "--cached", "--quiet"])
    committed = False
    if rc == 0:
        log("Nothing new to commit on GitHub (file unchanged since last push).")
    elif rc == 1:
        rc2, out2 = run(["commit", "-m", message])
        if rc2 != 0:
            raise GitError("git commit failed: " + out2)
        committed = True
        first_line = out2.splitlines()[0] if out2.splitlines() else "committed"
        log("Committed: " + first_line)
    else:
        raise GitError("git diff failed: " + status)

    # 5. remember clean remote URL (never the token)
    rc, remotes = run(["remote"])
    if "origin" in remotes.split():
        run(["remote", "set-url", "origin", clean_url])
    else:
        run(["remote", "add", "origin", clean_url])

    # 6. push
    if token and base == "https://github.com":
        push_url = "https://x-access-token:%s@github.com/%s.git" % (token, repo_slug)
    else:
        push_url = clean_url
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    log("Pushing to %s (branch %s)..." % (clean_url, branch))
    rc, out = _run(
        ["push", push_url, "HEAD:refs/heads/%s" % branch],
        ws,
        timeout=240,
        env=env,
        token=token,
    )
    if rc != 0:
        hint = ""
        if not token:
            hint = (
                " Tip: add a GitHub personal access token (repo scope) in Settings, or sign in "
                "with Git Credential Manager."
            )
        raise GitError("git push failed: %s%s" % (out[-1500:], hint))
    summary = out.splitlines()[-1] if out.splitlines() else "pushed"
    log("GitHub push done: " + sanitize(summary, token))
    return {"repo": repo_slug, "branch": branch, "committed": committed}
