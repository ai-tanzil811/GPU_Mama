"""Frozen entry point for GPU Mama.

Run as a normal Python module so that ``gpu_mama`` is treated as a proper package
and relative imports inside ``gpu_mama/*`` resolve correctly both from source and
when bundled by PyInstaller into a single-file .exe / .app.
"""
from gpu_mama.cli import run

if __name__ == "__main__":
    run()
