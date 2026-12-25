"""Build unsigned raugen-audio-editing Mac disk images from native Mac Python and wheels."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import plistlib
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"
LOCK = json.loads((PACKAGING / "macos-python-lock.json").read_text())
APP_NAME = "raugen-audio-editing"
PYTHON_VERSION = LOCK["python_version"]
PYTHON_MINOR = ".".join(PYTHON_VERSION.split(".")[:2])
REQUIREMENTS = [
    "PySide6-Essentials==6.11.3",
    "PySide6-Addons==6.11.3",
    "shiboken6==6.11.3",
    "numpy==2.5.5",
    "imageio-ffmpeg==0.8.2",
]


def run(command: list[str], **kwargs) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, check=True, **kwargs)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, destination: Path, expected: str | None = None) -> None:
    if destination.is_file() and (expected is None or sha256(destination) == expected):
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "raugen-audio-editing-packaging"})
    with urllib.request.urlopen(request, timeout=180) as response, temporary.open("wb") as stream:
        shutil.copyfileobj(response, stream)
    if expected is not None and sha256(temporary) != expected:
        temporary.unlink()
        raise SystemExit(f"Download checksum mismatch: {url}")
    temporary.replace(destination)


def install_wheel(wheel: Path, site: Path, prefix: Path) -> None:
    with zipfile.ZipFile(wheel) as archive:
        for member in archive.infolist():
            parts = PurePosixPath(member.filename).parts
            if not parts or ".." in parts or PurePosixPath(member.filename).is_absolute():
                raise SystemExit(f"Unsafe wheel member: {member.filename}")
            destination = site.joinpath(*parts)
            if parts[0].endswith(".data"):
                if len(parts) == 1 and member.is_dir():
                    continue
                bases = {
                    "purelib": site,
                    "platlib": site,
                    "data": prefix,
                    "scripts": prefix / "bin",
                    "headers": prefix / "include",
                }
                destination = bases[parts[1]].joinpath(*parts[2:])
            if not destination.resolve().is_relative_to(prefix.resolve()):
                raise SystemExit(f"Wheel member escapes Python prefix: {member.filename}")
            if member.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            mode = member.external_attr >> 16
            if stat.S_ISLNK(mode):
                target = archive.read(member).decode()
                if destination.exists() or destination.is_symlink():
                    destination.unlink()
                destination.symlink_to(target)
            else:
                with archive.open(member) as source, destination.open("wb") as output:
                    shutil.copyfileobj(source, output)
                if mode & 0o111:
                    destination.chmod(0o755)


def write_icns(destination: Path) -> None:
    iconset = PACKAGING / "icons" / "studio.iconset"
    mapping = {
        "icp4": "icon_16x16.png",
        "icp5": "icon_32x32.png",
        "ic11": "icon_16x16@2x.png",
        "ic12": "icon_32x32@2x.png",
        "ic07": "icon_128x128.png",
        "ic13": "icon_128x128@2x.png",
        "ic08": "icon_256x256.png",
        "ic14": "icon_256x256@2x.png",
        "ic09": "icon_512x512.png",
        "ic10": "icon_512x512@2x.png",
    }
    chunks = []
    for ostype, name in mapping.items():
        data = (iconset / name).read_bytes()
        chunks.append(ostype.encode() + struct.pack(">I", 8 + len(data)) + data)
    body = b"".join(chunks)
    destination.write_bytes(b"icns" + struct.pack(">I", 8 + len(body)) + body)


def ensure_linux_tools(work: Path) -> dict[str, Path]:
    tools = work / "dmg-tools"
    hfs_root = work / "hfsprogs"
    zlib_root = work / "zlib"
    mkfs = hfs_root / "usr" / "sbin" / "mkfs.hfsplus"
    fsck = hfs_root / "usr" / "sbin" / "fsck.hfsplus"
    if not mkfs.exists() or not fsck.exists():
        deb_dir = work / "debs"
        deb_dir.mkdir(parents=True, exist_ok=True)
        run(["apt-get", "download", "hfsprogs"], cwd=deb_dir)
        deb = next(deb_dir.glob("hfsprogs_*.deb"))
        if hfs_root.exists():
            shutil.rmtree(hfs_root)
        run(["dpkg-deb", "-x", str(deb), str(hfs_root)])
        mkfs.chmod(0o755)
        fsck.chmod(0o755)
    zlib_include = zlib_root / "usr" / "include"
    if not (zlib_include / "zlib.h").exists() and not Path("/usr/include/zlib.h").exists():
        deb_dir = work / "debs"
        deb_dir.mkdir(parents=True, exist_ok=True)
        run(["apt-get", "download", "zlib1g-dev"], cwd=deb_dir)
        deb = next(deb_dir.glob("zlib1g-dev_*.deb"))
        if zlib_root.exists():
            shutil.rmtree(zlib_root)
        run(["dpkg-deb", "-x", str(deb), str(zlib_root)])
    hfsplus = tools / "hfsplus"
    dmg = tools / "dmg"
    if not hfsplus.exists() or not dmg.exists():
        command = [sys.executable, str(PACKAGING / "build_dmg_tools.py"), "--work", str(tools)]
        if (zlib_include / "zlib.h").exists():
            command += ["--include-dir", str(zlib_include)]
        run(command)
    return {"mkfs": mkfs, "fsck": fsck, "hfsplus": hfsplus, "dmg": dmg}


def stage_payload(work: Path, target: str) -> Path:
    specification = LOCK["targets"][target]
    target_work = work / target
    target_work.mkdir(parents=True, exist_ok=True)
    archive = work / Path(specification["url"]).name
    print(f"{target}: downloading CPython {PYTHON_VERSION}", flush=True)
    download(specification["url"], archive, specification["sha256"])
    wheels = target_work / "wheels"
    wheels.mkdir(exist_ok=True)
    requirements = list(REQUIREMENTS)
    command = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "--only-binary=:all:",
        "--python-version",
        PYTHON_MINOR,
        "--implementation",
        "cp",
        "--abi",
        "cp" + PYTHON_MINOR.replace(".", ""),
        "--dest",
        str(wheels),
    ]
    for platform in specification["wheel_platforms"]:
        command += ["--platform", platform]
    command += requirements
    run(command)
    payload = target_work / "payload"
    if payload.exists():
        shutil.rmtree(payload)
    payload.mkdir()
    with tarfile.open(archive) as source:
        source.extractall(payload, filter="data")
    prefix = payload / "python"
    site = prefix / "lib" / f"python{PYTHON_MINOR}" / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    for wheel in sorted(wheels.glob("*.whl")):
        install_wheel(wheel, site, prefix)
    drivers = site / "PySide6" / "Qt" / "plugins" / "sqldrivers"
    if drivers.exists():
        shutil.rmtree(drivers)
    shutil.copytree(
        ROOT / "raugen_audio_editing",
        payload / "raugen_audio_editing",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    (payload / "launch.py").write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "root = Path(__file__).resolve().parent\n"
        "sys.path.insert(0, str(root))\n"
        "from raugen_audio_editing.__main__ import main\n"
        "raise SystemExit(main())\n"
    )
    return payload


def stage_disk(work: Path, target: str, payload: Path) -> Path:
    disk = work / target / "disk"
    if disk.exists():
        shutil.rmtree(disk)
    app = disk / f"{APP_NAME}.app"
    resources = app / "Contents" / "Resources"
    macos = app / "Contents" / "MacOS"
    resources.mkdir(parents=True)
    macos.mkdir(parents=True)
    shutil.copytree(payload, resources / "app", symlinks=True)
    launcher = macos / APP_NAME
    launcher.write_text(
        "#!/bin/sh\n"
        'HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"\n'
        'exec "$HERE/../Resources/app/python/bin/python3" -I "$HERE/../Resources/app/launch.py" "$@"\n'
    )
    launcher.chmod(0o755)
    write_icns(resources / f"{APP_NAME}.icns")
    info = {
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleIdentifier": "ai.raugen.raugen-audio-editing",
        "CFBundleExecutable": APP_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "0.1.0",
        "CFBundleVersion": "0.1.0",
        "CFBundleIconFile": f"{APP_NAME}.icns",
        "LSMinimumSystemVersion": "15.0",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
    }
    with (app / "Contents" / "Info.plist").open("wb") as output:
        plistlib.dump(info, output)
    (disk / "Applications").symlink_to("/Applications")
    return disk


def write_dmg(disk: Path, image: Path, tools: dict[str, Path] | None) -> None:
    image.parent.mkdir(parents=True, exist_ok=True)
    if image.exists():
        image.unlink()
    if sys.platform == "darwin":
        run(["hdiutil", "create", "-volname", APP_NAME, "-srcfolder", str(disk), "-ov", "-format", "UDZO", str(image)])
        run(["hdiutil", "verify", str(image)])
        return
    if tools is None:
        raise SystemExit("Linux DMG creation needs the HFS+ and UDIF tools")
    size = sum(path.stat().st_size for path in disk.rglob("*") if path.is_file() and not path.is_symlink())
    raw = disk.parent / "volume.hfs"
    if raw.exists():
        raw.unlink()
    with raw.open("wb") as output:
        output.truncate(int(size * 1.35) + 192 * 1024 * 1024)
    run([str(tools["mkfs"]), "-v", APP_NAME, str(raw)])
    run([str(tools["hfsplus"]), str(raw), "addall", str(disk)])
    run([str(tools["dmg"]), "build", str(raw), str(image)])


def macho_info(path: Path, cpu: int) -> tuple[int, int, int] | None:
    data = path.read_bytes()
    if data[:4] == b"\xca\xfe\xba\xbe":
        count = struct.unpack(">I", data[4:8])[0]
        chosen = None
        for index in range(count):
            arch, _subtype, offset, size, _align = struct.unpack(">IIIII", data[8 + index * 20 : 28 + index * 20])
            if arch == cpu:
                chosen = data[offset : offset + size]
                break
        if chosen is None:
            raise SystemExit(f"Architecture missing from {path}")
        data = chosen
    if data[:4] not in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe"):
        return None
    commands = struct.unpack("<I", data[16:20])[0]
    offset = 32 if data[:4] == b"\xcf\xfa\xed\xfe" else 28
    minimum = (0, 0, 0)
    actual = struct.unpack("<I", data[4:8])[0]
    if actual != cpu:
        raise SystemExit(f"Wrong Mach-O architecture in {path}: {actual:#x}")
    for _ in range(commands):
        command, length = struct.unpack("<II", data[offset : offset + 8])
        body = data[offset + 8 : offset + length]
        if command == 0x32:
            platform, version = struct.unpack("<II", body[:8])
            if platform == 1:
                minimum = max(minimum, (version >> 16, version >> 8 & 255, version & 255))
        elif command == 0x24:
            version = struct.unpack("<I", body[:4])[0]
            minimum = max(minimum, (version >> 16, version >> 8 & 255, version & 255))
        offset += length
    return minimum


def verify_image(image: Path, disk: Path, target: str, tools: dict[str, Path], work: Path) -> dict:
    with image.open("rb") as stream:
        stream.seek(-512, 2)
        if stream.read(4) != b"koly":
            raise SystemExit(f"{image.name} is missing a UDIF trailer")
    raw = work / target / "verify.hfs"
    extracted = work / target / "extracted"
    if extracted.exists():
        shutil.rmtree(extracted)
    extracted.mkdir(parents=True)
    run([str(tools["dmg"]), "extract", str(image), str(raw)])
    run([str(tools["fsck"]), "-n", str(raw)])
    run([str(tools["hfsplus"]), str(raw), "extractall", "/", str(extracted)])
    app = extracted / f"{APP_NAME}.app"
    launcher = app / "Contents" / "MacOS" / APP_NAME
    if not launcher.exists() or not os.access(launcher, os.X_OK):
        raise SystemExit(f"{image.name} launcher is missing or not executable")
    if not (extracted / "Applications").is_symlink():
        raise SystemExit(f"{image.name} is missing the Applications link")
    cpu = 0x0100000C if target.endswith("arm64") else 0x01000007
    minima = []
    for path in app.rglob("*"):
        if path.is_file() and not path.is_symlink():
            minimum = macho_info(path, cpu)
            if minimum is not None:
                minima.append(minimum)
    if not minima:
        raise SystemExit(f"{image.name} contains no Mach-O files")
    report = {
        "image": image.name,
        "bytes": image.stat().st_size,
        "sha256": sha256(image),
        "target": target,
        "mach_o_files": len(minima),
        "maximum_binary_minimum_macos": ".".join(map(str, max(minima))),
        "native_runtime_tested": False,
    }
    print(json.dumps(report, indent=2), flush=True)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", action="append", choices=sorted(LOCK["targets"]))
    parser.add_argument("--work", type=Path, default=ROOT / "build" / "macos")
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "release")
    args = parser.parse_args()
    targets = args.target or list(LOCK["targets"])
    work = args.work.resolve()
    output = args.output.resolve()
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    tools = None if sys.platform == "darwin" else ensure_linux_tools(work)
    reports = []
    for target in targets:
        payload = stage_payload(work, target)
        disk = stage_disk(work, target, payload)
        image = output / f"{APP_NAME}-{target}.dmg"
        write_dmg(disk, image, tools)
        if tools is not None:
            reports.append(verify_image(image, disk, target, tools, work))
        print(f"Built {image}", flush=True)
    (output / "raugen-audio-editing-macos-build.json").write_text(json.dumps(reports, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
