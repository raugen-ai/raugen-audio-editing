import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

from raugen_audio_editing import engine
from raugen_audio_editing.model import Range
from raugen_audio_editing.studio import STYLE, StudioWindow


def _tone(path: Path) -> Path:
    rate = 44100
    time = np.arange(rate, dtype=np.float32) / rate
    samples = 0.35 * np.sin(2 * np.pi * 330 * time)
    return engine.write_wav(path, samples, rate)


def test_studio_window_layout() -> None:
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    assert window.windowTitle() == "raugen-audio-editing"
    menus = [action.text() for action in window.menuBar().actions()]
    assert menus == ["File", "Edit", "Clip", "Markers", "Track", "Effects", "Convert", "View", "Help"]
    brand = window.menuBar().cornerWidget(Qt.Corner.TopLeftCorner)
    assert brand is window.brand
    brand_label = next(label for label in brand.findChildren(QLabel) if label.text() == "raugen-audio-editing")
    assert brand.width() >= brand_label.sizeHint().width()
    assert window.tabs.count() == 3
    window.close()


def test_open_trim_and_export(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    window.resize(1280, 820)
    window.show()
    window.open_path(str(_tone(tmp_path / "tone.wav")))
    app.processEvents()
    assert window.project.has_audio
    assert "tone" in window.info.text()
    window.project.selection = Range(0.2, 0.8)
    window.trim()
    app.processEvents()
    assert abs(window.project.duration - 0.6) < 0.03
    out = engine.export_audio(window.project, tmp_path / "out.wav", "wav")
    assert out.is_file()
    window.choose_format("mp3")
    assert window.export_format == "mp3"
    window.close()
