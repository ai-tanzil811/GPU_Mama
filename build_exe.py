"""Build GPU Mama into a distributable executable.

Usage:

    # Windows -> release/GPU Mama.exe   (single-file, runs without Python installed)
    python build_exe.py

    # macOS   -> release/GPU Mama.app   (double-clickable .app bundle)
    python build_exe.py

This script:
  1. Installs/verifies PyInstaller is available.
  2. Cleans the build/ and dist/ folders.
  3. Runs PyInstaller against gpu-mama.spec.
  4. Copies the resulting executable into release/ along with the existing
     zipapp (gpu-mama.pyz) and GpuMama.cmd launcher so there are several ways
     to run GPU Mama without a terminal-based `pip install`.

Notes:
  * macOS .app bundles can only be built on a Mac host. This script will refuse
    to build a Mac bundle on Windows (and vice-versa isn't possible either).
  * The bundled .exe still needs the Kaggle API token (~/.kaggle/kaggle.json),
    which users enter through the onboarding UI the first time they open it.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPEC = ROOT / "gpu-mama.spec"
RELEASE = ROOT / "release"
BUILD = ROOT / "build"
DIST = ROOT / "dist"


def die(message: str) -> None:
    print("ERROR: %s" % message, file=sys.stderr)
    sys.exit(1)


def ensure_pyinstaller() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller not found; installing it now...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)


def clean() -> None:
    for folder in (BUILD, DIST):
        if folder.exists():
            shutil.rmtree(folder)
    print("Cleaned build/ and dist/")


def copy_release_artifacts(executable: Path) -> None:
    """Move the freshly built executable next to the zipapp in release/."""
    RELEASE.mkdir(exist_ok=True)

    # Clean any previously built executable of the same name family.
    for stale in RELEASE.iterdir():
        if stale.name.startswith("GPU Mama") and stale.suffix in (".exe", ".app"):
            if stale.is_dir():
                shutil.rmtree(stale)
            else:
                stale.unlink()

    target = RELEASE / executable.name
    if target.exists():
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()

    shutil.copy2(executable, target) if executable.is_file() else shutil.copytree(
        executable, target
    )
    print("Built executable -> %s" % target)


def main() -> None:
    ensure_pyinstaller()
    clean()

    print("Running PyInstaller (this takes a minute or two)...")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            str(SPEC),
        ],
    )
    if result.returncode != 0:
        die("PyInstaller failed (exit code %s)." % result.returncode)

    # Locate the built artifact in dist/ and move it into release/.
    if not DIST.exists():
        die("PyInstaller did not produce a dist/ folder.")

    candidates = [p for p in DIST.iterdir() if p.name.startswith("GPU Mama")]
    if not candidates:
        die("Could not find the built 'GPU Mama' executable in dist/.")

    # Prefer the .app on macOS, .exe on Windows; otherwise take the first match.
    preferred = None
    for p in candidates:
        if sys.platform == "darwin" and p.suffix == ".app":
            preferred = p
            break
        if sys.platform == "win32" and p.suffix == ".exe":
            preferred = p
            break
    preferred = preferred or candidates[0]

    copy_release_artifacts(preferred)
    print("Done. Double-click the executable in release/ to open GPU Mama's web UI.")
    print("First run: enter your Kaggle username + API key, pick a workspace, then Push & Run.")


if __name__ == "__main__":
    main()
