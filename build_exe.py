"""Build GPU Mama into a distributable installer.

Usage:

    # Windows -> release/GPU-Mama-Setup-<version>.exe   (installer wizard:
    #            Start Menu + Desktop shortcut, Add/Remove Programs uninstaller)
    python build_exe.py

    # macOS   -> release/GPU-Mama-<version>.dmg           (.app inside a DMG)
    python build_exe.py

How it works:
  Windows
    1. PyInstaller builds a one-dir app in build/pyinstaller/dist/GPU Mama/
       (one-dir starts in ~1s, unlike one-file which unpacks ~100 MB each time).
    2. NSIS compiles installer.nsi into release/GPU-Mama-Setup-<version>.exe.
       If NSIS isn't installed, a portable copy is downloaded into .build-tools/
       automatically (no admin rights needed).
  macOS
    1. PyInstaller builds a .app bundle.
    2. hdiutil wraps it into a .dmg.

The installer is per-user (installs to %LOCALAPPDATA%\\Programs\\GPU Mama) so it
needs no administrator rights. After install, launching "GPU Mama" opens the
browser UI at http://127.0.0.1:8765 - no terminal or pip needed.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPEC = ROOT / "gpu-mama.spec"
INSTALLER_NSI = ROOT / "installer.nsi"
RELEASE = ROOT / "release"
BUILD = ROOT / "build" / "pyinstaller"
DIST = BUILD / "dist"
WORK = BUILD / "work"
TOOLS = ROOT / ".build-tools"
NSIS_VERSION = "3.13"
NSIS_URL = (
    f"https://sourceforge.net/projects/nsis/files/NSIS%203/{NSIS_VERSION}/"
    f"nsis-{NSIS_VERSION}.zip/download"
)
APP_NAME = "GPU Mama"


def version() -> str:
    text = (ROOT / "src" / "gpu_mama" / "__init__.py").read_text(encoding="utf-8")
    m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    if not m:
        raise RuntimeError("Could not read __version__ from src/gpu_mama/__init__.py")
    return m.group(1)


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
    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True, exist_ok=True)
    print("Cleaned build/pyinstaller/")


def find_makensis() -> str | None:
    """Find makensis.exe: env override, PATH, common install dirs, or portable cache."""
    for env in ("GPU_MAMA_MAKENSIS", "NSIS_MAKENSIS"):
        val = os.environ.get(env)
        if val and Path(val).exists():
            return val
    found = shutil.which("makensis")
    if found:
        return found
    candidates = [
        Path(r"C:\Program Files (x86)\NSIS\makensis.exe"),
        Path(r"C:\Program Files\NSIS\makensis.exe"),
        TOOLS / ("nsis-%s" % NSIS_VERSION) / ("nsis-%s" % NSIS_VERSION) / "makensis.exe",
        TOOLS / ("nsis-%s" % NSIS_VERSION) / "makensis.exe",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    # maybe already extracted somewhere under .build-tools
    for p in TOOLS.glob("nsis-*/**/makensis.exe"):
        return str(p)
    return None


def download_portable_nsis() -> str:
    """Download + extract the portable NSIS zip into .build-tools/ (no admin needed)."""
    TOOLS.mkdir(parents=True, exist_ok=True)
    zip_path = TOOLS / ("nsis-%s.zip" % NSIS_VERSION)
    extract_dir = TOOLS / ("nsis-%s" % NSIS_VERSION)
    if not zip_path.exists() or zip_path.stat().st_size < 100_000:
        print("NSIS not found; downloading portable NSIS %s ..." % NSIS_VERSION)
        req = urllib.request.Request(NSIS_URL, headers={"User-Agent": "gpu-mama-build/1.0"})
        with urllib.request.urlopen(req, timeout=180) as resp, open(zip_path, "wb") as fh:
            shutil.copyfileobj(resp, fh)
    if not extract_dir.exists():
        print("Extracting NSIS ...")
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(extract_dir)
    for p in extract_dir.glob("**/makensis.exe"):
        return str(p)
    die("Downloaded NSIS archive did not contain makensis.exe.")


def ensure_makensis() -> str:
    mk = find_makensis()
    if mk:
        return mk
    return download_portable_nsis()


def run_pyinstaller() -> None:
    print("Running PyInstaller (this takes a minute or two)...")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--workpath",
            str(WORK),
            "--distpath",
            str(DIST),
            str(SPEC),
        ],
        cwd=str(ROOT),
    )
    if result.returncode != 0:
        die("PyInstaller failed (exit code %s)." % result.returncode)


def build_windows_installer(app_ver: str) -> Path:
    app_dir = DIST / APP_NAME
    if not (app_dir / (APP_NAME + ".exe")).exists():
        # fallback: look for the exe anywhere under DIST
        matches = list(DIST.glob("**/%s.exe" % APP_NAME))
        if not matches:
            die("Could not find the built '%s.exe' in build/pyinstaller/dist/." % APP_NAME)
        app_dir = matches[0].parent

    # The NSIS script expects the one-dir output at dist\GPU Mama (relative to cwd).
    staged = ROOT / "dist" / APP_NAME
    if staged.exists():
        shutil.rmtree(staged)
    staged.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(app_dir, staged)

    makensis = ensure_makensis()
    RELEASE.mkdir(exist_ok=True)
    # remove stale artifacts from older builds
    for old in RELEASE.glob("GPU-Mama-Setup-*.exe"):
        old.unlink()
    for old_name in ("GPU Mama.exe", "GPU Mama.app"):
        old = RELEASE / old_name
        if old.is_dir():
            shutil.rmtree(old)
        elif old.exists():
            old.unlink()

    version4 = app_ver if app_ver.count(".") == 3 else app_ver + ".0"
    print("Compiling installer with %s ..." % makensis)
    result = subprocess.run(
        [
            makensis,
            "/DPRODUCT_VERSION=%s" % app_ver,
            "/DPRODUCT_VERSION4=%s" % version4,
            str(INSTALLER_NSI),
        ],
        cwd=str(ROOT),
    )
    if result.returncode != 0:
        die("NSIS failed (exit code %s)." % result.returncode)

    shutil.rmtree(staged.parent, ignore_errors=True)  # cleanup temp dist/GPU Mama
    try:
        staged.parent.rmdir()  # remove dist/ if now empty
    except OSError:
        pass

    out = RELEASE / ("GPU-Mama-Setup-%s.exe" % app_ver)
    if not out.exists():
        die("Installer was not produced at %s" % out)
    print("Built installer -> %s (%.1f MB)" % (out, out.stat().st_size / (1024 * 1024)))
    return out


def build_macos_dmg(app_ver: str) -> None:
    apps = list(DIST.glob("*.app"))
    if not apps:
        die("Could not find the built .app bundle in build/pyinstaller/dist/.")
    app = apps[0]
    RELEASE.mkdir(exist_ok=True)
    for old in RELEASE.glob("GPU-Mama-*.dmg"):
        old.unlink()
    target_dmg = RELEASE / ("GPU-Mama-%s.dmg" % app_ver)
    result = subprocess.run(
        [
            "hdiutil",
            "create",
            "-volname",
            APP_NAME,
            "-srcfolder",
            str(app),
            "-ov",
            "-format",
            "UDZO",
            str(target_dmg),
        ]
    )
    if result.returncode != 0:
        die("hdiutil failed (exit code %s)." % result.returncode)
    print("Built DMG -> %s" % target_dmg)
    print("Note: to distribute without Gatekeeper warnings, sign + notarize the .app:")
    print("  codesign --deep --force --options runtime --sign 'Developer ID Application: ...' '%s'" % app)
    print("  xcrun notarytool submit '%s' --keychain-profile ... --wait" % target_dmg)


def main() -> None:
    app_ver = version()
    ensure_pyinstaller()
    clean()
    run_pyinstaller()

    if sys.platform == "darwin":
        build_macos_dmg(app_ver)
        print("Done. Open release/GPU-Mama-%s.dmg and drag GPU Mama to Applications." % app_ver)
    elif sys.platform == "win32":
        build_windows_installer(app_ver)
        print("Done. Double-click release/GPU-Mama-Setup-%s.exe to install GPU Mama." % app_ver)
        print("After install: Start Menu -> GPU Mama (or the Desktop shortcut).")
        print("First run: enter your Kaggle username + API key in the browser UI, pick a workspace, then Push & Run.")
    else:
        print("Built one-dir app in %s (no installer packaging for %s)." % (DIST, sys.platform))


if __name__ == "__main__":
    main()
