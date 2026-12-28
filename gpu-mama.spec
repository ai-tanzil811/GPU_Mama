# -*- mode: python ; coding: utf-8 -*-

"""
PyInstaller spec for GPU Mama.

Builds a distributable executable for the current host platform:

    # Windows -> release/GPU Mama.exe   (run this host: Windows)
    python build_exe.py

    # macOS   -> release/GPU Mama.app   (run this host: macOS)
    python build_exe.py

The spec is platform-conditional: on Windows it builds a one-file EXE; on macOS
it builds a one-file .app bundle. Branding (icons) can be added by dropping an
icon file next to this spec and pointing `icon=` at it.
"""

import sys
from PyInstaller.building.build_main import Analysis, PYZ, EXE, BUNDLE

block_cipher = None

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
    # macOS -> one-file .app bundle (double-clickable, no terminal window)
    BUNDLE(
        pyz,
        a.scripts,
        [],
        name=name + ".app",
        icon=None,  # drop a .icns next to this spec and set icon="GPU Mama.icns" to brand it
        bundle_identifier="me.aitanzil.gpumama",
        info_plist={
            "NSHighResolutionCapable": "True",
            "NSPrincipalClass": "NSApplication",
            "NSAppleScriptEnabled": "False",
        },
    )
else:
    # Windows (and Linux) -> one-file executable
    EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.zipfiles,
        a.datas,
        [],
        name=name,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=True,  # keep a console so startup errors are visible; set False to hide it
        disabled_windowed=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=None,  # drop an .ico next to this spec and set icon="GPU Mama.ico" to brand it
    )
