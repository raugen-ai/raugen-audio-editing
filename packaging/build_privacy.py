"""Remove personal build paths and inspect frozen Linux/Windows packages."""

from __future__ import annotations

import ast
import io
from pathlib import Path
import re
import sys
from zipfile import is_zipfile, ZipFile


def sanitize_sysconfig(source: str, home: str) -> str:
    """Keep Python's build settings while replacing developer home directories."""
    tree = ast.parse(source)
    values = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "build_time_vars" for t in node.targets)
    )
    for key, value in values.items():
        if isinstance(value, str):
            value = value.replace(home, "/opt/build")
            values[key] = re.sub(r"/(?:home|Users)/[^/\s'\";]+", "/opt/build", value)
    return "# Sanitized Python build settings for the frozen application.\n" + f"build_time_vars = {values!r}\n"


def sanitize_analysis(analysis, workpath: str, code_caches: dict) -> None:
    """Replace collected sysconfig modules before PyInstaller writes the PYZ."""
    output = Path(workpath) / "private-paths-removed"
    output.mkdir(parents=True, exist_ok=True)
    cache = code_caches.get(id(analysis.pure), {})
    for index, (name, source, kind) in enumerate(analysis.pure):
        if not name.startswith("_sysconfigdata_"):
            continue
        target = output / f"{name}.py"
        target.write_text(sanitize_sysconfig(Path(source).read_text(), str(Path.home())))
        analysis.pure[index] = (name, str(target), kind)
        cache.pop(name, None)


def check_archive(path: Path, forbidden: tuple[str, ...] | None = None) -> None:
    """Inspect decompressed entries, including frozen Python and nested ZIP files."""
    from PyInstaller.archive.readers import CArchiveReader

    forbidden = forbidden or (str(Path.home()), str(Path(__file__).resolve().parent.parent))
    needles = [s.encode(encoding) for s in forbidden for encoding in ("utf-8", "utf-16le")]
    hits = set()

    def check(name: str, data: bytes) -> None:
        if any(needle in data for needle in needles):
            hits.add(name)
        stream = io.BytesIO(data)
        if is_zipfile(stream):
            with ZipFile(stream) as archive:
                for entry in archive.infolist():
                    if not entry.is_dir():
                        check(f"{name}!{entry.filename}", archive.read(entry))

    archive = CArchiveReader(str(path))
    with path.open("rb") as stream:
        check("bootloader", stream.read(archive._start_offset))
    for name, entry in archive.toc.items():
        if entry[-1] == "z":
            pyz = archive.open_embedded_archive(name)
            for module in pyz.toc:
                data = pyz.extract(module, raw=True)
                if data:
                    check(f"{name}/{module}", data)
        else:
            check(name, archive.extract(name))
    if hits:
        raise ValueError("Personal build paths found in " + ", ".join(sorted(hits)))


if __name__ == "__main__":
    for argument in sys.argv[1:]:
        check_archive(Path(argument))
        print(f"{Path(argument).name} passed the personal build path check")
