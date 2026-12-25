"""Timeline model for the audio editing studio."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from uuid import uuid4

import numpy as np


class StudioError(Exception):
    """A user-facing studio error."""


def new_id() -> str:
    return uuid4().hex[:12]


@dataclass
class Eq:
    low_cut: float = 0.0
    low: float = 0.0
    mid: float = 0.0
    high: float = 0.0

    def is_flat(self) -> bool:
        return not (self.low_cut or self.low or self.mid or self.high)


@dataclass
class Compressor:
    on: bool = False
    threshold: float = -24.0
    ratio: float = 4.0
    attack: float = 0.01
    release: float = 0.2
    output: float = 0.0


@dataclass
class Clip:
    id: str
    source: str
    start: float
    end: float
    at: float
    gain_db: float = 0.0
    fade_in: float = 0.0
    fade_out: float = 0.0
    reverse: bool = False

    def length(self) -> float:
        return max(0.0, self.end - self.start)

    def finish(self) -> float:
        return self.at + self.length()


@dataclass
class Track:
    id: str
    name: str
    clips: list[Clip] = field(default_factory=list)
    gain_db: float = 0.0
    pan: float = 0.0
    mute: bool = False
    solo: bool = False
    eq: Eq = field(default_factory=Eq)
    compressor: Compressor = field(default_factory=Compressor)


@dataclass
class Marker:
    id: str
    time: float
    name: str
    end: float | None = None


@dataclass
class Source:
    id: str
    name: str
    samples: np.ndarray
    sample_rate: int

    @property
    def duration(self) -> float:
        return 0.0 if self.sample_rate <= 0 else len(self.samples) / self.sample_rate

    @property
    def channels(self) -> int:
        return 1 if self.samples.ndim == 1 else int(self.samples.shape[1])


@dataclass
class MixEffects:
    gain_db: float = 0.0
    fade_in: float = 0.0
    fade_out: float = 0.0


@dataclass
class Range:
    start: float
    end: float

    def normalized(self) -> Range:
        start, end = (self.start, self.end) if self.start <= self.end else (self.end, self.start)
        return Range(start, end)

    @property
    def length(self) -> float:
        span = self.normalized()
        return max(0.0, span.end - span.start)


EQ_PRESETS = {
    "flat": Eq(),
    "voice": Eq(low_cut=80, low=-2, mid=2, high=3),
    "warm": Eq(low=3, high=-2),
    "bass": Eq(low=6),
    "bright": Eq(high=5),
    "rumble": Eq(low_cut=100),
    "telephone": Eq(low_cut=400, low=-12, mid=6, high=-12),
}

COMPRESSOR_PRESETS = {
    "gentle": Compressor(on=True, threshold=-18, ratio=2, attack=0.02, release=0.25, output=2),
    "voice": Compressor(on=True, threshold=-24, ratio=4, attack=0.005, release=0.15, output=4),
    "music": Compressor(on=True, threshold=-14, ratio=2, attack=0.03, release=0.3, output=1),
    "heavy": Compressor(on=True, threshold=-32, ratio=8, attack=0.003, release=0.1, output=6),
}


class Project:
    """In-memory audio project with undo history."""

    def __init__(self) -> None:
        self.sources: dict[str, Source] = {}
        self.tracks: list[Track] = []
        self.markers: list[Marker] = []
        self.effects = MixEffects()
        self.sample_rate = 44100
        self.channels = 2
        self.file_name = "audio"
        self.selection: Range | None = None
        self.cursor = 0.0
        self.clipboard: np.ndarray | None = None
        self.selected_clip: str | None = None
        self._undo: list[dict] = []
        self._redo: list[dict] = []

    @property
    def has_audio(self) -> bool:
        return any(track.clips for track in self.tracks)

    @property
    def duration(self) -> float:
        ends = [clip.finish() for track in self.tracks for clip in track.clips]
        return max(ends) if ends else 0.0

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def snapshot(self) -> dict:
        return {
            "sources": self.sources,
            "tracks": deepcopy(self.tracks),
            "markers": deepcopy(self.markers),
            "effects": deepcopy(self.effects),
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "file_name": self.file_name,
            "selection": deepcopy(self.selection),
            "cursor": self.cursor,
            "selected_clip": self.selected_clip,
        }

    def restore(self, state: dict) -> None:
        self.sources = state["sources"]
        self.tracks = state["tracks"]
        self.markers = state["markers"]
        self.effects = state["effects"]
        self.sample_rate = state["sample_rate"]
        self.channels = state["channels"]
        self.file_name = state["file_name"]
        self.selection = state["selection"]
        self.cursor = state["cursor"]
        self.selected_clip = state["selected_clip"]

    def remember(self) -> None:
        self._undo.append(self.snapshot())
        self._redo.clear()
        if len(self._undo) > 40:
            self._undo.pop(0)

    def undo(self) -> None:
        if not self._undo:
            return
        self._redo.append(self.snapshot())
        self.restore(self._undo.pop())

    def redo(self) -> None:
        if not self._redo:
            return
        self._undo.append(self.snapshot())
        self.restore(self._redo.pop())

    def clip(self, clip_id: str | None) -> Clip | None:
        if not clip_id:
            return None
        for track in self.tracks:
            for clip in track.clips:
                if clip.id == clip_id:
                    return clip
        return None

    def track_of(self, clip_id: str | None) -> Track | None:
        if not clip_id:
            return None
        for track in self.tracks:
            if any(clip.id == clip_id for clip in track.clips):
                return track
        return None

    def clip_at(self, time: float, track_id: str | None = None) -> Clip | None:
        tracks = self.tracks if track_id is None else [track for track in self.tracks if track.id == track_id]
        for track in tracks:
            for clip in track.clips:
                if clip.at <= time < clip.finish() or (time == clip.finish() and clip.length() == 0):
                    return clip
        return None
