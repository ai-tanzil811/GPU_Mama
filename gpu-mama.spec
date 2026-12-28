# -*- mode: python ; coding: utf-8 -*-

"""
PyInstaller spec for GPU Mama.

Builds a distributable executable for the current host platform:

    # Windows -> dist/GPU Mama/GPU Mama.exe   (run this host: Windows)
    # macOS   -> dist/GPU Mama.app            (run this host: macOS)
    python build_exe.py

We build in **one-dir** mode (not one-file) on purpose: one-file executables
re-extract the whole bundle to a temp folder on every launch (10-15s on
Windows), whereas one-dir starts in about a second. On Windows the one-dir
output is then wrapped into a proper `GPU Mama Setup.exe` installer by
`build_exe.py` + `installer.nsi`.
"""

import os
import sys
from PyInstaller.building.build_main import Analysis, PYZ, EXE, BUNDLE, COLLECT

block_cipher = None
ICON_ICO = "assets/gpu-mama.ico"
ICON_ICNS = "assets/gpu-mama.icns"
icon_win = ICON_ICO if os.path.exists(ICON_ICO) else None
icon_mac = ICON_ICNS if os.path.exists(ICON_ICNS) else None

a = Analysis(
    ["_entry.py"],
    pathex=[".", "src"],
    binaries=[],
    datas=[],
    hiddenimports=[
        # The Kaggle CLI is imported dynamically inside kaggle_cli.py when frozen.
        "kaggle.cli",
        "kaggle.api",
        "kaggle.rest",
        # TUI + GUI optional deps (kept so `gpu-mama tui` still works inside the exe).
        "textual",
        "textual.app",
        "textual.widgets",
        "textual.screen",
        "textual.reactive",
        "rich",
        "requests",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

name = "GPU Mama"

if sys.platform == "darwin":
    # macOS -> one-dir .app bundle (double-clickable, opens the web UI in the browser)
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=name,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,  # no terminal window for Mac users (web UI opens in browser)
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name=name,
    )
    app = BUNDLE(
        coll,
        name=name + ".app",
        icon=icon_mac,
        bundle_identifier="me.aitanzil.gpumama",
        info_plist={
            "NSHighResolutionCapable": "True",
            "NSPrincipalClass": "NSApplication",
            "NSAppleScriptEnabled": "False",
        },
    )
else:
    # Windows (and Linux) -> one-dir executable that starts fast.
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=name,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=True,  # keeps a console so startup errors are visible; the browser UI opens automatically
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=icon_win,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name=name,
    )
