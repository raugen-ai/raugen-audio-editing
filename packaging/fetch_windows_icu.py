"""Download the ICU DLLs that Qt loads beside Qt6Core.dll on Windows."""

from __future__ import annotations

import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ICU_DIR = ROOT / "windows-icu"
ICU_URL = "https://github.com/unicode-org/icu/releases/download/release-78.2/icu4c-78.2-Win64-MSVC2022.zip"
VERSIONED = ("icuuc78.dll", "icuin78.dll", "icudt78.dll")
UNVERSIONED = {
    "icuuc78.dll": "icuuc.dll",
    "icuin78.dll": "icuin.dll",
    "icudt78.dll": "icudt.dll",
}


def ready() -> bool:
    return all((ICU_DIR / name).exists() for name in (*VERSIONED, *UNVERSIONED.values()))


def main() -> None:
    if ready():
        print(f"ICU DLLs already in {ICU_DIR}")
        return
    ICU_DIR.mkdir(parents=True, exist_ok=True)
    archive = ICU_DIR / "icu4c-78.2-Win64-MSVC2022.zip"
    print(f"Downloading {ICU_URL}")
    urllib.request.urlretrieve(ICU_URL, archive)
    with zipfile.ZipFile(archive) as zf:
        members = {Path(name).name: name for name in zf.namelist()}
        for name in VERSIONED:
            source = members.get(name)
            if source is None:
                raise SystemExit(f"{name} missing from ICU archive")
            target = ICU_DIR / name
            with zf.open(source) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            shutil.copy2(target, ICU_DIR / UNVERSIONED[name])
        license_name = members.get("LICENSE")
        if license_name:
            with zf.open(license_name) as src, (ICU_DIR / "LICENSE").open("wb") as dst:
                shutil.copyfileobj(src, dst)
    archive.unlink(missing_ok=True)
    print(f"Wrote ICU DLLs to {ICU_DIR}")


if __name__ == "__main__":
    main()
