"""Build a frozen raugen-audio-editing app for the current operating system."""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"
DIST = ROOT / "dist"
RELEASE = DIST / "release"
APP_NAME = "raugen-audio-editing"


def run(command: list[str]) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.check_call(command, cwd=ROOT)


def ensure_icons() -> None:
    studio_ico = PACKAGING / "icons" / "studio.ico"
    studio_png = PACKAGING / "icons" / "studio.png"
    if not studio_ico.exists() or not studio_png.exists():
        run([sys.executable, str(PACKAGING / "make_icons.py")])


def ensure_windows_icu() -> None:
    if platform.system() == "Windows":
        run([sys.executable, str(PACKAGING / "fetch_windows_icu.py")])


def pyinstaller() -> None:
    run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            str(PACKAGING / "raugen_audio_editing_studio.spec"),
        ]
    )


def copy_release(source: Path, name: str) -> Path:
    RELEASE.mkdir(parents=True, exist_ok=True)
    target = RELEASE / name
    if target.exists():
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    if source.is_dir():
        shutil.copytree(source, target)
    else:
        shutil.copy2(source, target)
    return target


def build_windows() -> Path:
    exe = DIST / f"{APP_NAME}.exe"
    if not exe.exists():
        raise SystemExit(f"Missing Windows executable: {exe}")
    from build_privacy import check_archive

    check_archive(exe)
    return copy_release(exe, "raugen-audio-editing.exe")


def build_linux() -> Path:
    binary = DIST / APP_NAME
    if not binary.exists():
        raise SystemExit(f"Missing Linux binary: {binary}")
    from build_privacy import check_archive

    check_archive(binary)
    return copy_release(binary, "raugen-audio-editing-linux")


def main() -> int:
    system = platform.system()
    if system == "Darwin":
        from build_macos_package import main as build_macos_package

        return build_macos_package()
    ensure_icons()
    ensure_windows_icu()
    pyinstaller()
    if system == "Windows":
        artifact = build_windows()
    else:
        artifact = build_linux()
    print(f"Built {artifact}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
