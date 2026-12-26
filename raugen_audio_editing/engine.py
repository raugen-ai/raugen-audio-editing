"""Load, edit, mix, and convert audio for the local studio."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import wave
from zipfile import ZIP_DEFLATED, ZipFile
from pathlib import Path

import numpy as np

from raugen_audio_editing import project_io
from raugen_audio_editing.model import (
    COMPRESSOR_PRESETS,
    EQ_PRESETS,
    Clip,
    Compressor,
    Eq,
    Marker,
    MixEffects,
    Project,
    Range,
    Source,
    StudioError,
    Track,
    new_id,
)

AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".oga", ".m4a", ".aac", ".flac", ".opus", ".wma", ".webm", ".aif", ".aiff", ".caf"}
VIDEO_EXTS = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".flv"}
TARGET_FORMATS = ("mp3", "wav", "flac", "aac", "m4a", "ogg", "opus", "wma", "alac")
FORMAT_LABELS = {
    "mp3": "MP3",
    "wav": "WAV",
    "flac": "FLAC",
    "aac": "AAC",
    "m4a": "M4A",
    "ogg": "OGG",
    "opus": "Opus",
    "wma": "WMA",
    "alac": "ALAC",
}
FORMAT_HINTS = {
    "mp3": "Plays everywhere",
    "wav": "Uncompressed PCM",
    "flac": "Lossless, compressed",
    "aac": "Raw AAC stream",
    "m4a": "AAC in an MP4 container",
    "ogg": "Vorbis",
    "opus": "Always 48 kHz",
    "wma": "Windows Media Audio",
    "alac": "Apple Lossless in .m4a",
}
BITRATES = {
    "mp3": (128, 192, 256, 320),
    "aac": (128, 192, 256, 320),
    "m4a": (128, 192, 256, 320),
    "ogg": (128, 160, 192),
    "opus": (96, 128, 192, 256),
}
SAMPLE_RATES = (44100, 48000)
WAV_BIT_DEPTHS = (16, 24, 32)
OPEN_FILTER = (
    "Audio and video (*.mp3 *.wav *.ogg *.oga *.m4a *.aac *.flac *.opus *.wma *.webm "
    "*.aif *.aiff *.caf *.mp4 *.m4v *.mov *.mkv *.avi *.wmv *.flv);;"
    "Audio (*.mp3 *.wav *.ogg *.oga *.m4a *.aac *.flac *.opus *.wma *.aif *.aiff *.caf);;"
    "Video (*.mp4 *.m4v *.mov *.mkv *.webm *.avi *.wmv *.flv);;"
    "All files (*)"
)


def ffmpeg_exe() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise StudioError("FFmpeg is required to open and convert this file.") from exc
    return imageio_ffmpeg.get_ffmpeg_exe()


def extension_of(path: str | Path) -> str:
    return Path(path).suffix.lower()


def is_video(path: str | Path) -> bool:
    return extension_of(path) in VIDEO_EXTS


def is_supported(path: str | Path) -> bool:
    ext = extension_of(path)
    return ext in AUDIO_EXTS or ext in VIDEO_EXTS


def format_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    minutes = int(seconds // 60)
    rest = seconds - minutes * 60
    return f"{minutes:d}:{rest:06.3f}"


def db_to_gain(db: float) -> float:
    return float(10 ** (db / 20.0))


def peak_db(samples: np.ndarray) -> float:
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if peak <= 1e-12:
        return -120.0
    return 20.0 * float(np.log10(peak))


def as_stereo(samples: np.ndarray, channels: int) -> np.ndarray:
    data = np.asarray(samples, dtype=np.float32)
    if data.ndim == 1:
        data = data[:, None]
    if data.shape[1] == channels:
        return data
    if channels == 1:
        return data.mean(axis=1, keepdims=True)
    if data.shape[1] == 1:
        return np.repeat(data, channels, axis=1)
    return data[:, :channels]


def resample(samples: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
    if source_rate == target_rate or samples.size == 0:
        return np.asarray(samples, dtype=np.float32)
    data = as_stereo(samples, 1 if samples.ndim == 1 else samples.shape[1])
    duration = len(data) / source_rate
    target_len = max(1, int(round(duration * target_rate)))
    source_x = np.linspace(0.0, 1.0, num=len(data), endpoint=False)
    target_x = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
    channels = [np.interp(target_x, source_x, data[:, index]) for index in range(data.shape[1])]
    return np.stack(channels, axis=1).astype(np.float32)


def _wav_format(path: Path) -> int:
    data = Path(path).read_bytes()
    offset = 12
    while offset + 8 <= len(data):
        chunk = data[offset : offset + 4]
        size = int.from_bytes(data[offset + 4 : offset + 8], "little")
        if chunk == b"fmt ":
            return int.from_bytes(data[offset + 8 : offset + 10], "little")
        offset += 8 + size + (size % 2)
    return 1


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    audio_format = _wav_format(path)
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    if audio_format == 3 and width == 4:
        data = np.frombuffer(frames, dtype="<f4").astype(np.float32)
    elif width == 1:
        data = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 2:
        data = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 3:
        raw = np.frombuffer(frames, dtype=np.uint8).reshape(-1, 3)
        ints = raw[:, 0].astype(np.int32) | (raw[:, 1].astype(np.int32) << 8) | (raw[:, 2].astype(np.int32) << 16)
        ints = np.where(ints >= 1 << 23, ints - (1 << 24), ints)
        data = ints.astype(np.float32) / 8388608.0
    elif width == 4:
        data = np.frombuffer(frames, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise StudioError(f"Unsupported WAV sample width: {width}")
    if channels > 1:
        data = data.reshape(-1, channels)
    return data.astype(np.float32), rate


def write_wav(path: Path, samples: np.ndarray, sample_rate: int, bit_depth: int = 16) -> Path:
    data = as_stereo(samples, 1 if samples.ndim == 1 else samples.shape[1])
    channels = data.shape[1]
    clipped = np.clip(data, -1.0, 1.0)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(channels)
        handle.setframerate(int(sample_rate))
        if bit_depth == 24:
            handle.setsampwidth(3)
            ints = np.clip(np.round(clipped * 8388607.0), -8388608, 8388607).astype(np.int32)
            packed = np.empty((ints.size, 3), dtype=np.uint8)
            flat = ints.reshape(-1)
            packed[:, 0] = flat & 255
            packed[:, 1] = (flat >> 8) & 255
            packed[:, 2] = (flat >> 16) & 255
            handle.writeframes(packed.tobytes())
        elif bit_depth == 32:
            handle.setsampwidth(4)
            ints = np.clip(np.round(clipped.astype(np.float64) * 2147483647.0), -2147483648, 2147483647).astype("<i4")
            handle.writeframes(ints.tobytes())
        else:
            handle.setsampwidth(2)
            ints = np.clip(np.round(clipped * 32767.0), -32768, 32767).astype("<i2")
            handle.writeframes(ints.tobytes())
    return path


def _run_ffmpeg(args: list[str]) -> None:
    command = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", *args]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "FFmpeg failed").strip().splitlines()
        raise StudioError(detail[-1] if detail else "FFmpeg failed")


def decode_file(path: str | Path) -> tuple[np.ndarray, int]:
    source = Path(path)
    if not source.is_file():
        raise StudioError(f"File not found: {source}")
    if not is_supported(source):
        raise StudioError(f"Unsupported file: {source.name}")
    if extension_of(source) == ".wav":
        try:
            return read_wav(source)
        except (wave.Error, StudioError, ValueError):
            pass
    with tempfile.TemporaryDirectory(prefix="raugen-audio-") as folder:
        wav_path = Path(folder) / "decoded.wav"
        args = ["-i", str(source)]
        if is_video(source):
            args += ["-vn"]
        args += ["-acodec", "pcm_s16le", str(wav_path)]
        _run_ffmpeg(args)
        return read_wav(wav_path)


def load_source(path: str | Path) -> Source:
    samples, rate = decode_file(path)
    name = Path(path).name
    if is_video(path):
        name = f"{Path(path).stem}.wav"
    return Source(id=new_id(), name=name, samples=as_stereo(samples, 1 if samples.ndim == 1 else samples.shape[1]), sample_rate=rate)


def apply_fades(samples: np.ndarray, sample_rate: int, fade_in: float, fade_out: float) -> np.ndarray:
    data = np.array(samples, dtype=np.float32, copy=True)
    frames = len(data)
    if frames == 0:
        return data
    fade_in_n = min(frames, max(0, int(round(fade_in * sample_rate))))
    fade_out_n = min(frames, max(0, int(round(fade_out * sample_rate))))
    if fade_in_n:
        ramp = np.linspace(0.0, 1.0, fade_in_n, dtype=np.float32)
        data[:fade_in_n] *= ramp[:, None] if data.ndim == 2 else ramp
    if fade_out_n:
        ramp = np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)
        data[-fade_out_n:] *= ramp[:, None] if data.ndim == 2 else ramp
    return data


def clip_samples(project: Project, clip: Clip) -> np.ndarray:
    source = project.sources[clip.source]
    samples = as_stereo(source.samples, project.channels)
    if source.sample_rate != project.sample_rate:
        samples = resample(samples, source.sample_rate, project.sample_rate)
    start = max(0, int(round(clip.start * project.sample_rate)))
    end = min(len(samples), int(round(clip.end * project.sample_rate)))
    piece = samples[start:end]
    if clip.reverse:
        piece = piece[::-1]
    piece = apply_fades(piece, project.sample_rate, clip.fade_in, clip.fade_out)
    if clip.gain_db:
        piece = piece * db_to_gain(clip.gain_db)
    return piece.astype(np.float32)


def _process_wav(samples: np.ndarray, sample_rate: int, filters: str) -> np.ndarray:
    if not filters or samples.size == 0:
        return samples
    with tempfile.TemporaryDirectory(prefix="raugen-audio-") as folder:
        # Raw float PCM preserves headroom and avoids wave's integer-only WAV reader.
        source = Path(folder) / "in.f32"
        dest = Path(folder) / "out.f32"
        channels = samples.shape[1] if samples.ndim == 2 else 1
        pcm = ["-f", "f32le", "-ar", str(sample_rate), "-ac", str(channels)]
        samples.astype("<f4", copy=False).tofile(source)
        _run_ffmpeg([*pcm, "-i", str(source), "-af", filters, *pcm, str(dest)])
        return np.fromfile(dest, dtype="<f4").reshape(-1, channels)


def apply_eq(samples: np.ndarray, sample_rate: int, eq) -> np.ndarray:
    parts = []
    if eq.low_cut:
        parts.append(f"highpass=f={eq.low_cut:.2f}")
    if eq.low:
        parts.append(f"lowshelf=f=200:g={eq.low:.2f}")
    if eq.mid:
        parts.append(f"equalizer=f=1000:t=q:w=1:g={eq.mid:.2f}")
    if eq.high:
        parts.append(f"highshelf=f=4000:g={eq.high:.2f}")
    return _process_wav(samples, sample_rate, ",".join(parts))


def apply_compressor(samples: np.ndarray, sample_rate: int, compressor) -> np.ndarray:
    if not compressor.on:
        return samples
    filters = (
        f"acompressor=threshold={compressor.threshold:.2f}dB:ratio={compressor.ratio:.2f}:"
        f"attack={max(1, int(round(compressor.attack * 1000)))}:"
        f"release={max(1, int(round(compressor.release * 1000)))}"
    )
    processed = _process_wav(samples, sample_rate, filters)
    if compressor.output:
        processed = processed * db_to_gain(compressor.output)
    return processed.astype(np.float32)


def render(project: Project, *, isolated: Track | None = None) -> np.ndarray:
    """Render the mix, or one aligned track before the master gain and fades."""
    if not project.has_audio:
        return np.zeros((0, project.channels), dtype=np.float32)
    frames = max(1, int(round(project.duration * project.sample_rate)))
    mix = np.zeros((frames, project.channels), dtype=np.float32)
    solo = any(track.solo for track in project.tracks)
    for track in project.tracks:
        if isolated is not None:
            if track is not isolated:
                continue
        elif track.mute or (solo and not track.solo):
            continue
        track_buf = np.zeros_like(mix)
        for clip in track.clips:
            piece = clip_samples(project, clip)
            start = max(0, int(round(clip.at * project.sample_rate)))
            end = min(frames, start + len(piece))
            if end <= start:
                continue
            track_buf[start:end] += piece[: end - start]
        if not track.eq.is_flat():
            track_buf = apply_eq(track_buf, project.sample_rate, track.eq)
            track_buf = as_stereo(track_buf, project.channels)
            if len(track_buf) < frames:
                padded = np.zeros_like(mix)
                padded[: len(track_buf)] = track_buf
                track_buf = padded
            else:
                track_buf = track_buf[:frames]
        track_buf = apply_compressor(track_buf, project.sample_rate, track.compressor)
        track_buf = as_stereo(track_buf, project.channels)
        if len(track_buf) != frames:
            fitted = np.zeros_like(mix)
            fitted[: min(frames, len(track_buf))] = track_buf[:frames]
            track_buf = fitted
        if track.gain_db:
            track_buf *= db_to_gain(track.gain_db)
        if project.channels == 2 and track.pan:
            pan = max(-1.0, min(1.0, track.pan))
            left = np.cos((pan + 1.0) * np.pi / 4.0)
            right = np.sin((pan + 1.0) * np.pi / 4.0)
            track_buf[:, 0] *= left
            track_buf[:, 1] *= right
        if isolated is not None:
            return track_buf
        mix += track_buf
    if project.effects.gain_db:
        mix *= db_to_gain(project.effects.gain_db)
    mix = apply_fades(mix, project.sample_rate, project.effects.fade_in, project.effects.fade_out)
    return np.clip(mix, -1.0, 1.0).astype(np.float32)


def peaks(samples: np.ndarray, buckets: int) -> np.ndarray:
    data = np.asarray(samples, dtype=np.float32)
    if data.ndim == 2:
        data = np.max(np.abs(data), axis=1)
    else:
        data = np.abs(data)
    buckets = max(1, int(buckets))
    if data.size == 0:
        return np.zeros(buckets, dtype=np.float32)
    if data.size < buckets:
        padded = np.zeros(buckets, dtype=np.float32)
        padded[: data.size] = data
        return padded
    usable = (data.size // buckets) * buckets
    out = data[:usable].reshape(buckets, -1).max(axis=1)
    if usable < data.size:
        out[-1] = max(float(out[-1]), float(np.max(data[usable:])))
    return out.astype(np.float32)


def _replace_with_samples(project: Project, samples: np.ndarray, name: str | None = None) -> None:
    source = Source(
        id=new_id(),
        name=name or project.file_name,
        samples=as_stereo(samples, project.channels),
        sample_rate=project.sample_rate,
    )
    clip = Clip(id=new_id(), source=source.id, start=0.0, end=source.duration, at=0.0)
    project.sources = {source.id: source}
    project.tracks = [Track(id=new_id(), name="Track 1", clips=[clip])]
    project.markers = []
    project.effects = MixEffects()
    project.selected_clip = clip.id
    project.selection = None
    project.cursor = 0.0


def open_into(project: Project, path: str | Path, mode: str = "replace") -> None:
    source = load_source(path)
    samples = as_stereo(source.samples, source.channels if source.channels in (1, 2) else 2)
    if samples.shape[1] != source.channels:
        source.samples = samples
    project.remember()
    if mode == "replace" or not project.has_audio:
        project.sources = {source.id: source}
        project.sample_rate = source.sample_rate
        project.channels = 1 if source.channels == 1 else 2
        source.samples = as_stereo(source.samples, project.channels)
        clip = Clip(id=new_id(), source=source.id, start=0.0, end=source.duration, at=0.0)
        project.tracks = [Track(id=new_id(), name="Track 1", clips=[clip])]
        project.markers = []
        project.effects = MixEffects()
        project.file_name = Path(path).stem or "audio"
        project.selected_clip = clip.id
        project.selection = None
        project.cursor = 0.0
        return
    if source.sample_rate != project.sample_rate:
        source.samples = resample(source.samples, source.sample_rate, project.sample_rate)
        source.sample_rate = project.sample_rate
    source.samples = as_stereo(source.samples, project.channels)
    project.sources[source.id] = source
    clip = Clip(id=new_id(), source=source.id, start=0.0, end=source.duration, at=0.0)
    if mode == "append":
        clip.at = project.duration
        project.tracks[0].clips.append(clip)
    elif mode == "insert":
        _insert_gap(project, project.cursor, source.duration)
        clip.at = project.cursor
        project.tracks[0].clips.append(clip)
        project.tracks[0].clips.sort(key=lambda item: item.at)
    elif mode == "track":
        track = Track(id=new_id(), name=f"Track {len(project.tracks) + 1}", clips=[clip])
        project.tracks.append(track)
    else:
        raise StudioError(f"Unknown open mode: {mode}")
    project.selected_clip = clip.id


def _shift_after(project: Project, time: float, delta: float) -> None:
    for track in project.tracks:
        for clip in track.clips:
            if clip.at >= time - 1e-9:
                clip.at = max(0.0, clip.at + delta)
    for marker in project.markers:
        if marker.time >= time - 1e-9:
            marker.time = max(0.0, marker.time + delta)
        if marker.end is not None and marker.end >= time - 1e-9:
            marker.end = max(0.0, marker.end + delta)


def _insert_gap(project: Project, time: float, length: float) -> None:
    for track in project.tracks:
        split_ids = []
        for clip in list(track.clips):
            if clip.at < time < clip.finish():
                split_ids.append(clip.id)
        for clip_id in split_ids:
            _split_clip(project, clip_id, time)
    _shift_after(project, time, length)


def _split_clip(project: Project, clip_id: str, time: float) -> Clip | None:
    track = project.track_of(clip_id)
    clip = project.clip(clip_id)
    if track is None or clip is None:
        return None
    if not (clip.at < time < clip.finish()):
        return None
    offset = time - clip.at
    source_cut = clip.end - offset if clip.reverse else clip.start + offset
    right = Clip(
        id=new_id(),
        source=clip.source,
        start=source_cut if not clip.reverse else clip.start,
        end=clip.end if not clip.reverse else source_cut,
        at=time,
        gain_db=clip.gain_db,
        fade_in=0.0,
        fade_out=clip.fade_out,
        reverse=clip.reverse,
    )
    if clip.reverse:
        clip.start = source_cut
        clip.fade_out = 0.0
    else:
        clip.end = source_cut
        clip.fade_out = 0.0
    track.clips.append(right)
    track.clips.sort(key=lambda item: item.at)
    return right


def selection_or_all(project: Project) -> Range:
    if project.selection and project.selection.length > 0:
        span = project.selection.normalized()
        return Range(max(0.0, span.start), min(project.duration, span.end))
    return Range(0.0, project.duration)


def trim_to_selection(project: Project) -> None:
    if not project.selection or project.selection.length <= 0:
        raise StudioError("Select a part of the audio to trim.")
    span = selection_or_all(project)
    rendered = render(project)
    start = int(round(span.start * project.sample_rate))
    end = int(round(span.end * project.sample_rate))
    project.remember()
    _replace_with_samples(project, rendered[start:end])


def delete_selection(project: Project) -> None:
    if not project.selection or project.selection.length <= 0:
        raise StudioError("Select a part of the audio to delete.")
    span = selection_or_all(project)
    rendered = render(project)
    start = int(round(span.start * project.sample_rate))
    end = int(round(span.end * project.sample_rate))
    kept = np.concatenate([rendered[:start], rendered[end:]], axis=0)
    project.remember()
    _replace_with_samples(project, kept)
    project.cursor = span.start


def copy_selection(project: Project) -> None:
    if not project.has_audio:
        raise StudioError("Open audio first.")
    span = selection_or_all(project)
    rendered = render(project)
    start = int(round(span.start * project.sample_rate))
    end = int(round(span.end * project.sample_rate))
    project.clipboard = rendered[start:end].copy()


def cut_selection(project: Project) -> None:
    copy_selection(project)
    delete_selection(project)


def paste_clipboard(project: Project) -> None:
    if project.clipboard is None or project.clipboard.size == 0:
        raise StudioError("Copy audio before pasting.")
    if not project.has_audio:
        project.remember()
        project.channels = 1 if project.clipboard.ndim == 1 else project.clipboard.shape[1]
        _replace_with_samples(project, project.clipboard)
        return
    rendered = render(project)
    at = int(round(max(0.0, min(project.cursor, project.duration)) * project.sample_rate))
    piece = as_stereo(project.clipboard, project.channels)
    joined = np.concatenate([rendered[:at], piece, rendered[at:]], axis=0)
    project.remember()
    _replace_with_samples(project, joined)
    project.cursor = at / project.sample_rate
    project.selection = Range(project.cursor, project.cursor + len(piece) / project.sample_rate)


def split_at_cursor(project: Project) -> None:
    clip = project.clip(project.selected_clip) or project.clip_at(project.cursor)
    if clip is None:
        raise StudioError("Place the cursor inside a clip to split it.")
    project.remember()
    right = _split_clip(project, clip.id, project.cursor)
    if right is None:
        project._undo.pop()
        raise StudioError("Place the cursor inside a clip to split it.")
    project.selected_clip = right.id


def clip_from_selection(project: Project) -> None:
    if not project.selection or project.selection.length <= 0:
        raise StudioError("Select a part of the audio first.")
    span = project.selection.normalized()
    clip = project.clip_at((span.start + span.end) / 2.0)
    if clip is None:
        raise StudioError("The selection is not inside a clip.")
    project.remember()
    if span.start > clip.at:
        right = _split_clip(project, clip.id, span.start)
        clip = right or clip
    if span.end < clip.finish():
        _split_clip(project, clip.id, span.end)
    project.selected_clip = clip.id


def duplicate_clip(project: Project, clip_id: str) -> None:
    track = project.track_of(clip_id)
    clip = project.clip(clip_id)
    if track is None or clip is None:
        raise StudioError("Select a clip to duplicate.")
    project.remember()
    copy = Clip(
        id=new_id(),
        source=clip.source,
        start=clip.start,
        end=clip.end,
        at=clip.finish(),
        gain_db=clip.gain_db,
        fade_in=clip.fade_in,
        fade_out=clip.fade_out,
        reverse=clip.reverse,
    )
    _shift_after(project, clip.finish(), clip.length())
    track.clips.append(copy)
    track.clips.sort(key=lambda item: item.at)
    project.selected_clip = copy.id


def delete_clip(project: Project, clip_id: str) -> None:
    track = project.track_of(clip_id)
    if track is None:
        raise StudioError("Select a clip to remove.")
    project.remember()
    track.clips = [clip for clip in track.clips if clip.id != clip_id]
    project.selected_clip = None


def insert_silence(project: Project, seconds: float) -> None:
    if seconds <= 0:
        raise StudioError("Silence length must be greater than zero.")
    if not project.has_audio:
        raise StudioError("Open audio first.")
    project.remember()
    _insert_gap(project, project.cursor, seconds)


def add_marker(project: Project, name: str | None = None) -> Marker:
    if not project.has_audio:
        raise StudioError("Open audio first.")
    project.remember()
    marker = Marker(id=new_id(), time=project.cursor, name=name or f"Marker {len(project.markers) + 1}")
    project.markers.append(marker)
    project.markers.sort(key=lambda item: item.time)
    return marker


def region_from_selection(project: Project) -> Marker:
    if not project.selection or project.selection.length <= 0:
        raise StudioError("Select a part of the audio first.")
    span = project.selection.normalized()
    project.remember()
    marker = Marker(
        id=new_id(),
        time=span.start,
        name=f"Region {sum(1 for item in project.markers if item.end is not None) + 1}",
        end=span.end,
    )
    project.markers.append(marker)
    project.markers.sort(key=lambda item: item.time)
    return marker


def add_track(project: Project) -> Track:
    if not project.has_audio:
        raise StudioError("Open audio first.")
    project.remember()
    track = Track(id=new_id(), name=f"Track {len(project.tracks) + 1}")
    project.tracks.append(track)
    return track


def remove_track(project: Project, track_id: str) -> None:
    if len(project.tracks) <= 1:
        raise StudioError("The project needs at least one track.")
    project.remember()
    project.tracks = [track for track in project.tracks if track.id != track_id]
    if project.selected_clip and project.track_of(project.selected_clip) is None:
        project.selected_clip = None


def normalize(project: Project) -> None:
    if not project.has_audio:
        raise StudioError("Open audio first.")
    rendered = render(project)
    current = peak_db(rendered)
    project.remember()
    project.effects.gain_db = max(-24.0, min(12.0, project.effects.gain_db + (-1.0 - current)))


def apply_clip_effect(project: Project, clip_id: str, kind: str, **options) -> None:
    clip = project.clip(clip_id)
    if clip is None:
        raise StudioError("Select a clip first.")
    samples = clip_samples(project, clip)
    rate = project.sample_rate
    if kind == "denoise":
        strength = {"light": 6, "medium": 12, "strong": 20}.get(str(options.get("strength", "medium")), 12)
        samples = _process_wav(samples, rate, f"afftdn=nr={strength}")
    elif kind == "silence":
        samples = shorten_pauses(
            samples,
            rate,
            threshold_db=float(options.get("threshold", -45)),
            min_silence=float(options.get("min_silence", 1.0)),
        )
    elif kind == "speed":
        samples = change_speed(
            samples,
            rate,
            tempo=float(options.get("tempo", 1.0)),
            semitones=float(options.get("semitones", 0.0)),
        )
    elif kind == "loudness":
        target = int(options.get("target", -16))
        samples = _process_wav(samples, rate, f"loudnorm=I={target}:TP=-1.5:LRA=11")
    else:
        raise StudioError(f"Unknown effect: {kind}")
    source = Source(id=new_id(), name=project.sources[clip.source].name, samples=as_stereo(samples, project.channels), sample_rate=rate)
    project.remember()
    project.sources[source.id] = source
    clip.source = source.id
    clip.start = 0.0
    clip.end = source.duration
    clip.reverse = False
    clip.fade_in = 0.0
    clip.fade_out = 0.0
    clip.gain_db = 0.0


def shorten_pauses(samples: np.ndarray, sample_rate: int, threshold_db: float, min_silence: float) -> np.ndarray:
    data = as_stereo(samples, 1 if samples.ndim == 1 else samples.shape[1])
    mono = np.max(np.abs(data), axis=1)
    threshold = db_to_gain(threshold_db)
    quiet = mono < threshold
    min_frames = max(1, int(round(min_silence * sample_rate)))
    keep = max(1, int(round(0.25 * sample_rate)))
    pieces = []
    index = 0
    frames = len(data)
    while index < frames:
        if not quiet[index]:
            end = index + 1
            while end < frames and not quiet[end]:
                end += 1
            pieces.append(data[index:end])
            index = end
            continue
        end = index + 1
        while end < frames and quiet[end]:
            end += 1
        length = end - index
        pieces.append(data[index : index + (keep if length >= min_frames else length)])
        index = end
    if not pieces:
        return data[:0]
    return np.concatenate(pieces, axis=0)


def change_speed(samples: np.ndarray, sample_rate: int, tempo: float, semitones: float) -> np.ndarray:
    tempo = max(0.5, min(2.0, tempo))
    semitones = max(-12.0, min(12.0, semitones))
    filters = []
    if semitones:
        factor = 2 ** (semitones / 12.0)
        filters.append(f"asetrate={sample_rate * factor:.4f}")
        filters.append(f"aresample={sample_rate}")
        tempo_after_pitch = 1.0 / factor
        filters.extend(_atempo_chain(tempo_after_pitch))
    if tempo != 1.0:
        filters.extend(_atempo_chain(tempo))
    if not filters:
        return samples
    return _process_wav(samples, sample_rate, ",".join(filters))


def _atempo_chain(tempo: float) -> list[str]:
    parts = []
    remaining = tempo
    while remaining > 2.0:
        parts.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        parts.append("atempo=0.5")
        remaining /= 0.5
    if abs(remaining - 1.0) > 1e-6:
        parts.append(f"atempo={remaining:.4f}")
    return parts


def convert_file(source: str | Path, dest: str | Path, fmt: str | None = None) -> Path:
    """Convert an audio or video file to another audio format."""
    target = Path(dest)
    kind = (fmt or target.suffix.lower().lstrip(".")).lower()
    if kind == "wave":
        kind = "wav"
    if kind not in TARGET_FORMATS:
        raise StudioError(f"Unsupported format: {kind or target.name}")
    project = Project()
    open_into(project, source)
    return export_audio(project, target, kind)


def export_audio(
    project: Project,
    path: str | Path,
    fmt: str,
    bitrate: int | None = None,
    sample_rate: int | None = None,
    channels: int | None = None,
    bit_depth: int = 16,
    selection_only: bool = False,
) -> Path:
    if fmt not in TARGET_FORMATS:
        raise StudioError(f"Unsupported format: {fmt}")
    if not project.has_audio:
        raise StudioError("Open audio first.")
    samples = render(project)
    rate = project.sample_rate
    if selection_only and project.selection and project.selection.length > 0:
        span = project.selection.normalized()
        start = int(round(span.start * rate))
        end = int(round(span.end * rate))
        samples = samples[start:end]
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    target_rate = 48000 if fmt == "opus" else (sample_rate or rate)
    target_channels = channels or project.channels
    samples = as_stereo(samples, target_channels)
    if target_rate != rate:
        samples = resample(samples, rate, target_rate)
        rate = target_rate
    if fmt == "wav":
        return write_wav(dest, samples, rate, bit_depth if bit_depth in WAV_BIT_DEPTHS else 16)
    with tempfile.TemporaryDirectory(prefix="raugen-audio-") as folder:
        wav_path = Path(folder) / "mix.wav"
        write_wav(wav_path, samples, rate, 24)
        args = ["-i", str(wav_path), "-ar", str(rate), "-ac", str(target_channels)]
        if fmt == "mp3":
            args += ["-codec:a", "libmp3lame"]
            args += ["-q:a", "2"] if bitrate is None else ["-b:a", f"{bitrate}k"]
        elif fmt == "flac":
            args += ["-codec:a", "flac"]
        elif fmt == "aac":
            args += ["-codec:a", "aac", "-b:a", f"{bitrate or 192}k", "-f", "adts"]
        elif fmt == "m4a":
            args += ["-codec:a", "aac", "-b:a", f"{bitrate or 192}k"]
        elif fmt == "ogg":
            args += ["-codec:a", "libvorbis", "-b:a", f"{bitrate or 192}k"]
        elif fmt == "opus":
            args += ["-codec:a", "libopus", "-b:a", f"{bitrate or 128}k"]
        elif fmt == "wma":
            args += ["-codec:a", "wmav2"]
        elif fmt == "alac":
            args += ["-codec:a", "alac"]
        args.append(str(dest))
        _run_ffmpeg(args)
    return dest


def export_regions(project: Project, folder: str | Path, fmt: str = "wav") -> list[Path]:
    regions = [marker for marker in project.markers if marker.end is not None]
    if not regions:
        raise StudioError("Add a region from a selection first.")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    original = project.selection
    try:
        for index, marker in enumerate(regions, start=1):
            project.selection = Range(marker.time, marker.end or marker.time)
            suffix = "m4a" if fmt == "alac" else fmt
            path = folder / f"{project.file_name}-{index}.{suffix}"
            written.append(export_audio(project, path, fmt, selection_only=True))
    finally:
        project.selection = original
    return written


def close_project(project: Project) -> None:
    project.sources = {}
    project.tracks = []
    project.markers = []
    project.effects = MixEffects()
    project.selection = None
    project.cursor = 0.0
    project.clipboard = None
    project.selected_clip = None
    project.file_name = "audio"
    project._undo.clear()
    project._redo.clear()


def _label(name: str) -> str:
    if not isinstance(name, str) or not name.strip() or not name.isprintable() or len(name) > 128:
        raise StudioError("Enter a name between 1 and 128 characters.")
    return name.strip()


class Engine:
    """Central audio engine used by the local studio and other packages."""

    def __init__(self, project: Project | None = None) -> None:
        self.project = project if project is not None else Project()

    @classmethod
    def from_path(cls, path: str | Path, mode: str = "replace") -> Engine:
        engine = cls()
        engine.open(path, mode)
        return engine

    def open(self, path: str | Path, mode: str = "replace") -> None:
        if Path(path).suffix.lower() == project_io.SUFFIX:
            if mode != "replace":
                raise StudioError("Open a project on its own in replace mode.")
            with Path(path).open("rb") as stream:
                self.project = project_io.load_project(stream.read(project_io.MAX_BYTES + 1))
            return
        open_into(self.project, path, mode)

    @classmethod
    def from_project(cls, data: bytes) -> Engine:
        """Open a self-contained .raugen-audio file from bytes."""
        return cls(project_io.load_project(data))

    def to_project(self) -> bytes:
        """Serialize the current edit and its referenced source audio."""
        return project_io.dump_project(self.project)

    def export_project(self, path: str | Path) -> Path:
        """Write an editable project that can be reopened with from_path."""
        dest = Path(path)
        if dest.suffix.lower() != project_io.SUFFIX:
            raise StudioError("Choose a .raugen-audio filename.")
        data = self.to_project()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return dest

    def close(self) -> None:
        close_project(self.project)

    def undo(self) -> None:
        self.project.undo()

    def redo(self) -> None:
        self.project.redo()

    def set_cursor(self, time: float) -> None:
        duration = self.project.duration
        self.project.cursor = max(0.0, min(duration, float(time))) if duration else max(0.0, float(time))

    def set_selection(self, start: float, end: float) -> None:
        self.project.selection = Range(start, end)

    def clear_selection(self) -> None:
        self.project.selection = None

    def select_all(self) -> None:
        if self.project.has_audio:
            self.project.selection = Range(0.0, self.project.duration)

    def select_at(self, time: float) -> None:
        self.set_cursor(time)
        self.project.selection = None
        track = self.current_track()
        clip = self.project.clip_at(self.project.cursor, track.id if track else None)
        clip = clip or self.project.clip_at(self.project.cursor)
        self.project.selected_clip = clip.id if clip else None

    def set_effects(self, gain_db: float, fade_in: float, fade_out: float) -> None:
        if not -180 <= gain_db <= 60 or not 0 <= fade_in <= 1_000_000 or not 0 <= fade_out <= 1_000_000:
            raise StudioError("Use a gain between -180 and 60 dB and nonnegative fades.")
        self.project.remember()
        self.project.effects.gain_db = gain_db
        self.project.effects.fade_in = fade_in
        self.project.effects.fade_out = fade_out

    def reset_effects(self) -> None:
        self.set_effects(0.0, 0.0, 0.0)

    def set_clip(self, gain_db: float | None = None, reverse: bool | None = None) -> None:
        clip = self.project.clip(self.project.selected_clip)
        if clip is None:
            return
        if gain_db is not None and not -180 <= gain_db <= 60:
            raise StudioError("Clip gain must be between -180 and 60 dB.")
        self.project.remember()
        if gain_db is not None:
            clip.gain_db = gain_db
        if reverse is not None:
            clip.reverse = reverse

    def select_clip(self, clip_id: str) -> None:
        clip = self.project.clip(clip_id)
        if clip is None:
            raise StudioError("Choose an existing clip.")
        self.project.selected_clip = clip.id
        self.set_cursor(clip.at)

    def move_clip(self, clip_id: str, at: float, track_id: str | None = None) -> None:
        """Place a clip in seconds without trimming its source or shifting other clips."""
        project = self.project
        clip = project.clip(clip_id)
        src = project.track_of(clip_id)
        dst = src if track_id is None else next((t for t in project.tracks if t.id == track_id), None)
        if clip is None or src is None or dst is None:
            raise StudioError("Choose an existing clip and destination track.")
        if (type(at) not in (int, float) or not 0 <= at <= 1_000_000
                or (at + clip.length()) * project.sample_rate * project.channels * 4 > project_io.MAX_BYTES):
            raise StudioError("Choose a nonnegative position within the timeline size limit.")
        if src is not dst or at != clip.at:
            project.remember()
            if src is not dst:
                src.clips.remove(clip)
                dst.clips.append(clip)
            clip.at = float(at)
            dst.clips.sort(key=lambda c: c.at)
            if project.selection:
                span = project.selection.normalized()
                project.selection = (Range(span.start, min(span.end, project.duration))
                                     if span.start < project.duration else None)
        self.select_clip(clip_id)

    def clip_peaks(self, clip_id: str, buckets: int = 256):
        """Clip waveform after clip fades, gain and reverse, before track processing."""
        clip = self.project.clip(clip_id)
        if clip is None or type(buckets) is not int or not 1 <= buckets <= 4096:
            raise StudioError("Choose an existing clip and 1–4096 waveform buckets.")
        return peaks(clip_samples(self.project, clip), buckets)

    def reverse_clip(self) -> None:
        clip = self.project.clip(self.project.selected_clip)
        if clip is None:
            raise StudioError("Select a clip to reverse.")
        self.project.remember()
        clip.reverse = not clip.reverse

    def current_track(self):
        track = self.project.track_of(self.project.selected_clip)
        return track or (self.project.tracks[0] if self.project.tracks else None)

    def select_track(self, track_id: str) -> None:
        """Target the clip under the cursor on a track, or its first clip."""
        track = next((item for item in self.project.tracks if item.id == track_id), None)
        if not track or not track.clips:
            raise StudioError("Choose a track with audio.")
        clip = self.project.clip_at(self.project.cursor, track.id) or track.clips[0]
        self.project.selected_clip = clip.id

    def set_track(self, *, name: str | None = None, gain_db: float | None = None,
                  pan: float | None = None) -> None:
        """Edit the active track. Pan ranges from -1 (left) to 1 (right)."""
        track = self.current_track()
        if track is None:
            raise StudioError("Choose a track first.")
        if name is not None:
            name = _label(name)
        if gain_db is not None and not -180 <= gain_db <= 60:
            raise StudioError("Track gain must be between -180 and 60 dB.")
        if pan is not None and not -1 <= pan <= 1:
            raise StudioError("Pan must be between -1 and 1.")
        self.project.remember()
        if name is not None:
            track.name = name
        if gain_db is not None:
            track.gain_db = float(gain_db)
        if pan is not None:
            track.pan = float(pan)

    def set_eq(self, low_cut: float, low: float, mid: float, high: float) -> None:
        track = self.current_track()
        if track is None:
            return
        track.eq = Eq(low_cut=low_cut, low=low, mid=mid, high=high)

    def set_eq_preset(self, name: str) -> None:
        track = self.current_track()
        preset = EQ_PRESETS.get(name)
        if track is None or preset is None:
            return
        self.project.remember()
        track.eq = Eq(preset.low_cut, preset.low, preset.mid, preset.high)

    def set_compressor_preset(self, name: str) -> None:
        track = self.current_track()
        if track is None:
            return
        self.project.remember()
        if name == "off":
            track.compressor = Compressor()
        elif name in COMPRESSOR_PRESETS:
            preset = COMPRESSOR_PRESETS[name]
            track.compressor = Compressor(
                preset.on, preset.threshold, preset.ratio, preset.attack, preset.release, preset.output
            )

    def toggle_mute(self) -> None:
        track = self.current_track()
        if track is None:
            return
        self.project.remember()
        track.mute = not track.mute

    def toggle_solo(self) -> None:
        track = self.current_track()
        if track is None:
            return
        self.project.remember()
        track.solo = not track.solo

    def selected_clip_id(self) -> str:
        clip = self.project.clip(self.project.selected_clip) or self.project.clip_at(self.project.cursor)
        if clip is None:
            raise StudioError("Select a clip first.")
        self.project.selected_clip = clip.id
        return clip.id

    def render(self):
        return render(self.project)

    def peaks(self, buckets: int = 1600):
        return peaks(self.render(), buckets)

    def trim(self) -> None:
        trim_to_selection(self.project)

    def delete_selection(self) -> None:
        delete_selection(self.project)

    def copy(self) -> None:
        copy_selection(self.project)

    def cut(self) -> None:
        cut_selection(self.project)

    def paste(self) -> None:
        paste_clipboard(self.project)

    def split(self) -> None:
        split_at_cursor(self.project)

    def clip_selection(self) -> None:
        clip_from_selection(self.project)

    def duplicate_clip(self, clip_id: str | None = None) -> None:
        duplicate_clip(self.project, clip_id or self.project.selected_clip or "")

    def delete_clip(self, clip_id: str | None = None) -> None:
        delete_clip(self.project, clip_id or self.project.selected_clip or "")

    def insert_silence(self, seconds: float) -> None:
        insert_silence(self.project, seconds)

    def add_marker(self, name: str | None = None):
        return add_marker(self.project, name)

    def rename_marker(self, marker_id: str, name: str) -> None:
        marker = self._marker(marker_id)
        name = _label(name)
        self.project.remember()
        marker.name = name

    def delete_marker(self, marker_id: str) -> None:
        marker = self._marker(marker_id)
        self.project.remember()
        self.project.markers.remove(marker)

    def _marker(self, marker_id: str) -> Marker:
        for marker in self.project.markers:
            if marker.id == marker_id:
                return marker
        raise StudioError("Choose a marker or region first.")

    def add_region(self):
        return region_from_selection(self.project)

    def add_track(self):
        return add_track(self.project)

    def remove_track(self, track_id: str | None = None) -> None:
        track = self.current_track()
        remove_track(self.project, track_id or (track.id if track else ""))

    def normalize(self) -> None:
        normalize(self.project)

    def apply_clip_effect(self, kind: str, clip_id: str | None = None, **options) -> None:
        apply_clip_effect(self.project, clip_id or self.selected_clip_id(), kind, **options)

    def export_audio(self, path: str | Path, fmt: str, **options):
        return export_audio(self.project, path, fmt, **options)

    def write_stems(self, destination, *, selection_only: bool = False, bit_depth: int = 24,
                    sample_rate: int | None = None, channels: int | None = None) -> None:
        """Archive one aligned WAV per populated track, ignoring mute and solo."""
        project = self.project
        if not project.has_audio:
            raise StudioError("Open audio first.")
        if type(bit_depth) is not int or bit_depth not in WAV_BIT_DEPTHS:
            raise StudioError("Choose 16, 24 or 32 bits for WAV output.")
        rate = project.sample_rate if sample_rate is None else sample_rate
        count = project.channels if channels is None else channels
        if type(rate) is not int or rate not in (*SAMPLE_RATES, project.sample_rate):
            raise StudioError("Use the original rate, 44100 or 48000 Hz.")
        if type(count) is not int or count not in (1, 2):
            raise StudioError("Choose mono or stereo.")
        first, last = 0, round(project.duration * project.sample_rate)
        if selection_only:
            if not project.selection or not project.selection.length:
                raise StudioError("Select an excerpt before exporting tracks.")
            span = selection_or_all(project)
            first, last = round(span.start * project.sample_rate), round(span.end * project.sample_rate)
        if last <= first:
            raise StudioError("The export range contains no samples.")
        with tempfile.TemporaryDirectory(prefix="raugen-stems-") as folder, ZipFile(
            destination, "w", compression=ZIP_DEFLATED, compresslevel=2
        ) as archive:
            for index, track in enumerate(project.tracks, 1):
                if not track.clips:
                    continue
                label = re.sub(r"[^\w .-]", "_", track.name)[:48].strip(" .") or "Track"
                data = render(project, isolated=track)[first:last]
                data = resample(as_stereo(data, count), project.sample_rate, rate)
                wav = write_wav(Path(folder) / "stem.wav", data, rate, bit_depth)
                archive.write(wav, f"{index:02d} - {label}.wav")

    def export_stems(self, path: str | Path, **options) -> Path:
        target = Path(path)
        self.write_stems(target, **options)
        return target

    def export_regions(self, folder: str | Path, fmt: str = "wav"):
        return export_regions(self.project, folder, fmt)

    @staticmethod
    def convert_file(source: str | Path, dest: str | Path, fmt: str | None = None) -> Path:
        return convert_file(source, dest, fmt)
