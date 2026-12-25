from pathlib import Path

import numpy as np

from raugen_audio_editing import engine
from raugen_audio_editing.server import StudioApp


def _tone(path: Path) -> Path:
    rate = 44100
    time = np.arange(rate, dtype=np.float32) / rate
    samples = 0.35 * np.sin(2 * np.pi * 330 * time)
    return engine.write_wav(path, samples, rate)


def test_studio_opens_trims_and_exports(tmp_path: Path) -> None:
    source = _tone(tmp_path / "tone.wav")
    app = StudioApp()
    state = app.open_files([(source.name, source.read_bytes())])
    assert state["has_audio"]
    assert "tone" in state["file_name"]
    trimmed = app.action({"op": "selection", "start": 0.2, "end": 0.8})
    trimmed = app.action({"op": "trim"})
    assert abs(trimmed["duration"] - 0.6) < 0.03
    peaks = app.peaks(32)
    assert len(peaks) == 32
    mix = app.mix_wav()
    assert mix[:4] == b"RIFF"
    exported, mime = app.export_file("wav", {})
    assert mime == "audio/wav"
    assert exported.is_file() and exported.stat().st_size > 0
    converted, _mime = app.convert(source.name, source.read_bytes(), "wav")
    assert converted.is_file()
