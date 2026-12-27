"""Build the single-file executable archive: release/gpu-mama.pyz (run with any Python 3.9+).

Kept in its own directory (``release/``) so PyPI build artifacts in ``dist/`` stay clean for
``python -m build`` / ``twine check dist/*``. Also deliberately NOT named ``build.py``, which would
shadow the installed ``build`` package when running ``python -m build``.
"""
import shutil
import zipfile
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
RELEASE = ROOT / "release"


def keep(path: Path) -> bool:
    return "__pycache__" not in path.parts and path.suffix not in (".pyc", ".pyo")


def main():
    RELEASE.mkdir(exist_ok=True)
    target = RELEASE / "gpu-mama.pyz"
    tmp = RELEASE / "gpu-mama.uncompressed.pyz"
    if target.exists():
        target.unlink()
    zipapp.create_archive(
        SRC,
        target=tmp,
        interpreter="/usr/bin/env python3",
        main="gpu_mama.cli:run",
        filter=keep,
    )
    # ship compressed (smaller download/share)
    with zipfile.ZipFile(tmp, "r") as zin, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item, zin.read(item.filename))
    tmp.unlink()
    for name in ("GpuMama.cmd",):
        src = ROOT / name
        if src.exists():
            shutil.copy2(src, RELEASE / name)
    print("Built %s (%d bytes)" % (target, target.stat().st_size))
    print("Launcher: %s" % (RELEASE / "GpuMama.cmd"))


if __name__ == "__main__":
    main()
