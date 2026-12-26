"""Portable timeline archives. Never extract files or resolve paths from a project."""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict
from io import BytesIO
from zipfile import ZIP_STORED, BadZipFile, ZipFile

import numpy as np

from .model import Clip, Compressor, Eq, Marker, MixEffects, Project, Range, Source, StudioError, Track

SUFFIX = ".raugen-audio"
MAX_BYTES = 399_000_000  # Leave room for multipart headers on a 400 MB upload.
MAX_MANIFEST = 4_000_000


def _require(condition, reason="Invalid audio project data."):
    if not condition:
        raise StudioError(reason)


def _number(value, minimum=0, maximum=1_000_000):
    _require(type(value) in (int, float) and minimum <= value <= maximum and math.isfinite(value))


def _name(value):
    _require(isinstance(value, str) and 0 < len(value) <= 1024 and value.isprintable())
    value.encode("utf-8")


def _validate(project: Project):
    """Apply the same constraints on save and open, including the rendered mix size."""
    _name(project.file_name)
    _require(not re.search(r'[/\\:"]', project.file_name) and project.file_name not in {".", ".."})
    _require(type(project.sample_rate) is int and 1 <= project.sample_rate <= 768000)
    _require(type(project.channels) is int and project.channels in (1, 2))
    _number(project.cursor)
    if project.selection is not None:
        _number(project.selection.start)
        _number(project.selection.end)
    ids = set()

    def register(key):
        _require(isinstance(key, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", key) and key not in ids)
        ids.add(key)

    for key, source in project.sources.items():
        register(key)
        _name(source.name)
        _require(source.id == key and source.sample_rate == project.sample_rate)
        _require(source.samples.ndim == 2 and source.channels == project.channels and len(source.samples))
        _require(np.isfinite(source.samples).all(), "Invalid audio samples in project.")

    def fades(item):
        _number(item.gain_db, -180, 60)
        _number(item.fade_in)
        _number(item.fade_out)

    fades(project.effects)
    clips = set()
    used = set()
    _require(len(project.tracks) <= 256, "Too many tracks in this project.")
    for track in project.tracks:
        register(track.id)
        _name(track.name)
        _number(track.gain_db, -180, 60)
        _number(track.pan, -1, 1)
        _require(type(track.mute) is bool and type(track.solo) is bool)
        _number(track.eq.low_cut, 0, 100000)
        for gain in (track.eq.low, track.eq.mid, track.eq.high):
            _number(gain, -90, 60)
        comp = track.compressor
        _require(type(comp.on) is bool)
        _number(comp.threshold, -60, 0)
        _number(comp.ratio, 1, 20)
        _number(comp.attack, 0, 2)
        _number(comp.release, 0, 9)
        _number(comp.output, -90, 60)
        for clip in track.clips:
            register(clip.id)
            clips.add(clip.id)
            _require(clip.source in project.sources, "A clip is missing its source audio.")
            used.add(clip.source)
            _number(clip.at)
            _number(clip.start)
            _number(clip.end, clip.start, project.sources[clip.source].duration + 1e-9)
            _require(clip.end > clip.start and type(clip.reverse) is bool)
            fades(clip)

    _require(used == project.sources.keys())
    _require(clips, "Open audio before saving a project.")
    _require(project.selected_clip is None or project.selected_clip in clips)
    _require(project.duration * project.sample_rate * project.channels * 4 <= MAX_BYTES,
             "The rendered timeline is too large for a portable project.")
    for marker in project.markers:
        register(marker.id)
        _name(marker.name)
        _number(marker.time)
        if marker.end is not None:
            _number(marker.end, marker.time)


def dump_project(project: Project) -> bytes:
    # Snapshot without undo, clipboard, or takes no longer used on the timeline.
    saved = Project()
    saved.restore(project.snapshot())
    used = {clip.source for track in saved.tracks for clip in track.clips}
    saved.sources = {key: source for key, source in saved.sources.items() if key in used}
    _validate(saved)
    manifest = json.dumps({
        "format": "raugen-audio", "version": 1,
        "sample_rate": saved.sample_rate, "channels": saved.channels,
        "file_name": saved.file_name, "cursor": saved.cursor, "selected_clip": saved.selected_clip,
        "selection": asdict(saved.selection) if saved.selection else None,
        "effects": asdict(saved.effects),
        "markers": [asdict(item) for item in saved.markers],
        "tracks": [asdict(track) for track in saved.tracks],
        "sources": [{"id": s.id, "name": s.name} for s in saved.sources.values()],
    }, allow_nan=False).encode()
    size = len(manifest) + sum(source.samples.size * 4 for source in saved.sources.values())
    _require(len(manifest) <= MAX_MANIFEST and size <= MAX_BYTES, "Project exceeds the archive size limit.")
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("project.json", manifest)
        for index, source in enumerate(saved.sources.values()):
            archive.writestr(f"audio/{index}.f32", source.samples.astype("<f4", copy=False).tobytes())
    _require(stream.tell() <= MAX_BYTES, "Project exceeds 399 MB.")
    return stream.getvalue()


def _read(archive: ZipFile) -> Project:
    members = archive.infolist()
    _require(all(item.compress_type == ZIP_STORED and item.compress_size == item.file_size for item in members))
    _require(sum(item.file_size for item in members) <= MAX_BYTES)
    _require(archive.getinfo("project.json").file_size <= MAX_MANIFEST)
    data = json.loads(archive.read("project.json"))
    _require(data["format"] == "raugen-audio" and type(data["version"]) is int and data["version"] == 1,
             "Unsupported audio project version.")
    project = Project()
    project.sample_rate = data["sample_rate"]
    project.channels = data["channels"]
    _require(type(project.channels) is int and project.channels in (1, 2))
    project.file_name = data["file_name"]
    project.cursor = data["cursor"]
    project.selected_clip = data["selected_clip"]
    project.selection = Range(**data["selection"]) if data["selection"] is not None else None
    project.effects = MixEffects(**data["effects"])
    _require(all(isinstance(data[key], list) for key in ("tracks", "markers", "sources")))
    project.markers = [Marker(**item) for item in data["markers"]]
    for track in data["tracks"]:
        _require(isinstance(track["clips"], list))
        project.tracks.append(Track(
            eq=Eq(**track.pop("eq")), compressor=Compressor(**track.pop("compressor")),
            clips=[Clip(**item) for item in track.pop("clips")], **track,
        ))
    _require(len(members) == len(data["sources"]) + 1)
    for index, entry in enumerate(data["sources"]):
        key = entry["id"]
        _require(key not in project.sources)
        raw = archive.read(f"audio/{index}.f32")
        samples = np.frombuffer(raw, dtype="<f4").reshape(-1, project.channels)
        project.sources[key] = Source(key, entry["name"], samples, project.sample_rate)
    _validate(project)
    return project


def load_project(data: bytes) -> Project:
    _require(len(data) <= MAX_BYTES, "Project exceeds 399 MB.")
    try:
        with ZipFile(BytesIO(data)) as archive:
            return _read(archive)
    except (BadZipFile, KeyError, TypeError, ValueError, OverflowError, RuntimeError, EOFError) as exc:
        raise StudioError("Invalid or incomplete .raugen-audio project.") from exc
