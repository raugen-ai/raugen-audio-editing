"""Create a local environment if needed and open the studio."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
MODULE = "raugen_audio_editing"
MIN_PYTHON = (3, 11)


def venv_python() -> Path:
    if sys.platform == "win32":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def run(command: list[str]) -> None:
    subprocess.check_call(command, cwd=ROOT)


def ensure_environment() -> Path:
    if sys.version_info < MIN_PYTHON:
        raise SystemExit("Python 3.11 or later is required.")
    python = venv_python()
    if not python.exists():
        run([sys.executable, "-m", "venv", str(VENV)])
    check = subprocess.run(
        [str(python), "-c", f"import {MODULE}"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if check.returncode != 0:
        requirements = ROOT / "requirements.txt"
        if requirements.is_file():
            run([str(python), "-m", "pip", "install", "-r", str(requirements)])
        run([str(python), "-m", "pip", "install", "-e", "."])
    return python


def main() -> int:
    python = ensure_environment()
    return subprocess.call([str(python), "-m", MODULE, *sys.argv[1:]], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
