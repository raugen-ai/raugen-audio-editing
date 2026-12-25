# -*- mode: python ; coding: utf-8 -*-

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve().parent
ICON_DIR = ROOT / "packaging" / "icons"
APP_NAME = "raugen-audio-editing"

datas = []
binaries = []
hiddenimports = [
    "numpy",
    "imageio_ffmpeg",
    "PySide6.QtMultimedia",
]

for package in ("numpy", "imageio_ffmpeg"):
    collected = collect_all(package)
    datas += collected[0]
    binaries += collected[1]
    hiddenimports += collected[2]

if sys.platform == "win32":
    import PySide6

    pyside_dir = Path(PySide6.__file__).resolve().parent
    for icu in (pyside_dir / "icudtl.dat", pyside_dir / "resources" / "icudtl.dat"):
        if icu.exists():
            datas.append((str(icu), "PySide6/resources" if icu.parent.name == "resources" else "PySide6"))
    plugins = pyside_dir / "plugins"
    if plugins.exists():
        datas.append((str(plugins), "PySide6/plugins"))
    icu_dir = ROOT / "packaging" / "windows-icu"
    icu_dlls = sorted(icu_dir.glob("*.dll"))
    if not icu_dlls:
        raise SystemExit("Missing Windows ICU DLLs. Run packaging/fetch_windows_icu.py")
    for dll in icu_dlls:
        binaries.append((str(dll), "PySide6"))
    icu_license = icu_dir / "LICENSE"
    if icu_license.exists():
        datas.append((str(icu_license), "PySide6"))

icon = None
if (ICON_DIR / "studio.ico").exists():
    icon = str(ICON_DIR / "studio.ico")
elif (ICON_DIR / "studio.icns").exists():
    icon = str(ICON_DIR / "studio.icns")

a = Analysis(
    [str(ROOT / "raugen_audio_editing" / "__main__.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "pytest",
        "PySide6.Qt3DAnimation",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DExtras",
        "PySide6.Qt3DInput",
        "PySide6.Qt3DLogic",
        "PySide6.QtBluetooth",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtGraphs",
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtQuick3D",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtWebEngineWidgets",
    ],
    noarchive=False,
)
from PyInstaller.config import CONF

sys.path.insert(0, str(ROOT / "packaging"))
from build_privacy import sanitize_analysis

sanitize_analysis(a, CONF["workpath"], CONF["code_cache"])
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=icon,
)
