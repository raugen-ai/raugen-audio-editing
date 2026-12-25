import subprocess
import sys
from pathlib import Path

import numpy as np

from raugen_audio_editing import Engine, convert_file, decode_file, write_wav


def test_import_does_not_load_the_desktop_window() -> None:
    script = (
        "import sys, raugen_audio_editing; "
        "assert 'raugen_audio_editing.studio' not in sys.modules; "
        "assert 'raugen_audio_editing.server' not in sys.modules; "
        "from raugen_audio_editing import Engine, convert_file, decode_file"
    )
    subprocess.check_call([sys.executable, "-c", script])


def test_decode_and_convert(tmp_path: Path) -> None:
    source = tmp_path / "tone.wav"
    frames = 4410
    time = np.arange(frames, dtype=np.float32) / 44100
    write_wav(source, 0.3 * np.sin(2 * np.pi * 440 * time), 44100)
    samples, rate = decode_file(source)
    assert rate == 44100
    assert len(samples) == frames
    converted = convert_file(source, tmp_path / "tone-copy.wav")
    assert converted.exists() and converted.stat().st_size > 0


def test_engine_opens_trims_and_exports(tmp_path: Path) -> None:
    source = tmp_path / "engine.wav"
    frames = 44100
    time = np.arange(frames, dtype=np.float32) / 44100
    write_wav(source, 0.3 * np.sin(2 * np.pi * 440 * time), 44100)
    audio = Engine.from_path(source)
    assert audio.project.has_audio
    audio.set_selection(0.2, 0.8)
    audio.trim()
    assert abs(audio.project.duration - 0.6) < 0.03
    out = audio.export_audio(tmp_path / "engine-out.wav", "wav")
    assert out.is_file() and out.stat().st_size > 0
