"""Build the HFS+ and UDIF tools used to write a Mac DMG on Linux."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, destination: Path, expected: str) -> None:
    if destination.is_file() and sha256(destination) == expected:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "raugen-pdf-packaging"})
    with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as stream:
        shutil.copyfileobj(response, stream)
    if sha256(temporary) != expected:
        temporary.unlink()
        raise SystemExit(f"Download checksum mismatch: {url}")
    temporary.replace(destination)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT / "build" / "dmg-tools")
    parser.add_argument("--include-dir", type=Path, action="append", default=[])
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    lock = json.loads((PACKAGING / "dmg-tools-lock.json").read_text())
    archive = work / "source.tar.gz"
    download(lock["url"], archive, lock["sha256"])
    extracted = work / "source"
    if extracted.exists():
        shutil.rmtree(extracted)
    with tarfile.open(archive) as source:
        source.extractall(extracted, filter="data")
    source = next(extracted.iterdir())
    subprocess.run(
        ["patch", "-p1", "-d", str(source), "-i", str(PACKAGING / "libdmg-hfsplus.patch")],
        check=True,
    )
    common = [source / "common" / "abstractfile.c"]
    hfs = [
        source / "hfs" / name
        for name in "btree.c catalog.c extents.c fastunicodecompare.c flatfile.c hfslib.c rawfile.c utility.c volume.c".split()
    ]
    flags = ["gcc", "-std=gnu99", "-O2", "-I" + str(source / "includes")]
    flags += ["-I" + str(path.resolve()) for path in args.include_dir]
    with (work / "build.log").open("w") as log:
        subprocess.run(
            [*flags, *map(str, common + hfs + [source / "hfs" / "hfs.c"]), "-o", str(work / "hfsplus")],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        dmg = [
            source / "dmg" / name
            for name in "adc.c base64.c checksum.c dmgfile.c dmglib.c filevault.c io.c partition.c resources.c udif.c dmg.c".split()
        ]
        subprocess.run(
            [*flags, *map(str, common + hfs + dmg), "-l:libz.so.1", "-o", str(work / "dmg")],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    print(f"Built {work / 'hfsplus'} and {work / 'dmg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
