from pathlib import Path

import numpy as np

from raugen_audio_editing import engine
from raugen_audio_editing.model import Project, Range


def _tone(path: Path, seconds: float = 1.0, rate: int = 44100, freq: float = 440.0, channels: int = 1) -> Path:
    frames = int(seconds * rate)
    time = np.arange(frames, dtype=np.float32) / rate
    wave = 0.4 * np.sin(2 * np.pi * freq * time)
    samples = wave if channels == 1 else np.stack([wave, wave * 0.5], axis=1)
    return engine.write_wav(path, samples, rate)


def test_open_trim_and_export_wav(tmp_path: Path) -> None:
    source = _tone(tmp_path / "tone.wav", seconds=2.0)
    project = Project()
    engine.open_into(project, source)
    assert project.has_audio
    assert abs(project.duration - 2.0) < 0.01
    project.selection = Range(0.5, 1.5)
    engine.trim_to_selection(project)
    assert abs(project.duration - 1.0) < 0.02
    out = engine.export_audio(project, tmp_path / "trimmed.wav", "wav")
    samples, rate = engine.read_wav(out)
    assert rate == 44100
    assert abs(len(samples) / rate - 1.0) < 0.02


def test_cut_paste_and_undo(tmp_path: Path) -> None:
    source = _tone(tmp_path / "tone.wav", seconds=1.0)
    project = Project()
    engine.open_into(project, source)
    project.selection = Range(0.2, 0.4)
    engine.cut_selection(project)
    assert abs(project.duration - 0.8) < 0.02
    project.cursor = 0.0
    engine.paste_clipboard(project)
    assert abs(project.duration - 1.0) < 0.02
    project.undo()
    assert abs(project.duration - 0.8) < 0.02
    project.redo()
    assert abs(project.duration - 1.0) < 0.02


def test_fade_and_normalize_change_the_mix(tmp_path: Path) -> None:
    source = _tone(tmp_path / "tone.wav", seconds=1.0)
    project = Project()
    engine.open_into(project, source)
    before = engine.render(project)
    project.effects.fade_in = 0.2
    project.effects.gain_db = -6
    faded = engine.render(project)
    assert float(np.max(np.abs(faded[: int(0.1 * project.sample_rate)]))) < float(
        np.max(np.abs(before[: int(0.1 * project.sample_rate)]))
    )
    engine.normalize(project)
    peaked = engine.render(project)
    assert abs(engine.peak_db(peaked) + 1.0) < 0.2


def test_convert_to_mp3_flac_and_ogg(tmp_path: Path) -> None:
    source = _tone(tmp_path / "tone.wav", seconds=0.4, channels=2)
    project = Project()
    engine.open_into(project, source)
    for fmt in ("mp3", "flac", "ogg", "m4a", "opus"):
        suffix = "m4a" if fmt == "alac" else fmt
        out = engine.export_audio(project, tmp_path / f"tone.{suffix}", fmt, bitrate=128)
        assert out.is_file() and out.stat().st_size > 0
        loaded = Project()
        engine.open_into(loaded, out)
        assert loaded.duration > 0.2


def test_extract_audio_from_video(tmp_path: Path) -> None:
    wav = _tone(tmp_path / "tone.wav", seconds=0.5)
    video = tmp_path / "clip.mp4"
    engine._run_ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=160x120:d=0.5",
            "-i",
            str(wav),
            "-shortest",
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            str(video),
        ]
    )
    project = Project()
    engine.open_into(project, video)
    assert project.has_audio
    assert project.duration > 0.3


def test_split_marker_and_silence(tmp_path: Path) -> None:
    source = _tone(tmp_path / "tone.wav", seconds=1.0)
    project = Project()
    engine.open_into(project, source)
    project.cursor = 0.4
    engine.split_at_cursor(project)
    assert len(project.tracks[0].clips) == 2
    engine.add_marker(project, "Cut")
    assert project.markers[0].name == "Cut"
    engine.insert_silence(project, 0.25)
    assert project.duration > 1.2
