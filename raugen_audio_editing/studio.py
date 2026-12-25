"""Qt desktop audio editing studio."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QAction, QColor, QDragEnterEvent, QDropEvent, QKeySequence, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from raugen_audio_editing import engine
from raugen_audio_editing.model import (
    COMPRESSOR_PRESETS,
    EQ_PRESETS,
    Compressor,
    Eq,
    Project,
    Range,
    StudioError,
)

try:
    from PySide6.QtMultimedia import QAudioFormat, QAudioOutput, QAudioSource, QMediaDevices, QMediaPlayer

    MULTIMEDIA = True
except ImportError:
    MULTIMEDIA = False

STYLE = """
QMainWindow, QWidget { background: #09090b; color: #e4e4e7; font-size: 12px; }
QMenuBar { background: #09090b; border-bottom: 1px solid #27272a; padding: 2px 6px; }
QMenuBar::item { padding: 4px 10px; color: #d4d4d8; }
QMenuBar::item:selected { background: #27272a; color: white; }
QMenu { background: #18181b; border: 1px solid #3f3f46; padding: 4px 0; }
QMenu::item { padding: 5px 18px; }
QMenu::item:selected { background: #4f46e5; color: white; }
QToolBar { background: #18181b; border-bottom: 1px solid #27272a; spacing: 4px; padding: 4px 8px; }
QToolButton { background: transparent; color: #d4d4d8; border: 0; padding: 5px 6px; border-radius: 4px; }
QToolButton:hover { background: #27272a; color: white; }
QPushButton { background: #09090b; color: #d4d4d8; border: 1px solid #27272a; border-radius: 4px; padding: 5px 8px; }
QPushButton:hover { border-color: #3f3f46; color: white; }
QPushButton#primary { background: #4f46e5; color: white; border: 0; font-weight: 600; padding: 6px 12px; }
QPushButton#primary:hover { background: #6366f1; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox { background: #09090b; color: #e4e4e7; border: 1px solid #27272a; border-radius: 4px; padding: 3px 6px; }
QListWidget { background: #18181b; border: 0; }
QListWidget::item { padding: 6px; }
QListWidget::item:selected { background: #1e1b4b; color: #e0e7ff; border: 1px solid #6366f1; }
QStatusBar { background: #09090b; color: #71717a; border-top: 1px solid #27272a; }
QSplitter::handle { background: #27272a; }
QLabel#muted { color: #71717a; }
QLabel#title { color: white; font-weight: 700; }
QTabWidget::pane { border: 0; }
QTabBar::tab { background: #18181b; color: #a1a1aa; padding: 6px 10px; }
QTabBar::tab:selected { color: white; border-bottom: 2px solid #6366f1; }
QSlider::groove:horizontal { height: 4px; background: #27272a; }
QSlider::handle:horizontal { width: 12px; margin: -5px 0; background: #6366f1; border-radius: 6px; }
QCheckBox { color: #d4d4d8; }
"""


class Waveform(QWidget):
    changed = Signal()

    def __init__(self, window: "StudioWindow") -> None:
        super().__init__()
        self.window = window
        self.setMinimumHeight(280)
        self.setMouseTracking(True)
        self._drag_start: float | None = None
        self._peaks = None

    def set_peaks(self, peaks) -> None:
        self._peaks = peaks
        self.update()

    def time_at(self, x: float) -> float:
        project = self.window.project
        if project.duration <= 0 or self.width() <= 1:
            return 0.0
        start, span = self.window.visible_range()
        return max(0.0, min(project.duration, start + (x / self.width()) * span))

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#111113"))
        project = self.window.project
        if not project.has_audio or self._peaks is None:
            painter.setPen(QColor("#71717a"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Open audio or video, or drop a file here")
            return
        start, span = self.window.visible_range()
        mid = self.height() / 2
        painter.setPen(QPen(QColor("#818cf8"), 1))
        count = len(self._peaks)
        for x in range(self.width()):
            time = start + (x / max(1, self.width() - 1)) * span
            index = 0 if project.duration <= 0 else int((time / project.duration) * (count - 1))
            index = max(0, min(count - 1, index))
            height = float(self._peaks[index]) * (self.height() * 0.42)
            painter.drawLine(x, int(mid - height), x, int(mid + height))
        if project.selection and project.selection.length > 0:
            span_sel = project.selection.normalized()
            left = self._x_at(span_sel.start, start, span)
            right = self._x_at(span_sel.end, start, span)
            painter.fillRect(int(left), 0, max(1, int(right - left)), self.height(), QColor(79, 70, 229, 55))
        for marker in project.markers:
            x = self._x_at(marker.time, start, span)
            painter.setPen(QPen(QColor("#fbbf24"), 1))
            painter.drawLine(int(x), 0, int(x), self.height())
            if marker.end is not None:
                end_x = self._x_at(marker.end, start, span)
                painter.fillRect(int(x), 0, max(1, int(end_x - x)), 8, QColor(251, 191, 36, 90))
        cursor_x = self._x_at(project.cursor, start, span)
        painter.setPen(QPen(QColor("#f4f4f5"), 1))
        painter.drawLine(int(cursor_x), 0, int(cursor_x), self.height())

    def _x_at(self, time: float, start: float, span: float) -> float:
        if span <= 0:
            return 0.0
        return ((time - start) / span) * self.width()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or not self.window.project.has_audio:
            return
        self._drag_start = self.time_at(event.position().x())
        self.window.project.cursor = self._drag_start
        self.window.project.selection = None
        clip = self.window.project.clip_at(self._drag_start)
        self.window.project.selected_clip = clip.id if clip else None
        self.changed.emit()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_start is None:
            return
        current = self.time_at(event.position().x())
        if abs(current - self._drag_start) >= 0.01:
            self.window.project.selection = Range(self._drag_start, current)
            self.window.project.cursor = current
            self.changed.emit()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._drag_start = None
        self.changed.emit()


class StudioWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.project = Project()
        self.export_format = "wav"
        self.bitrate: int | None = None
        self.export_rate: int | None = None
        self.export_channels: int | None = None
        self.wav_bit_depth = 16
        self.zoom = 1.0
        self.view_start = 0.0
        self._mix = None
        self._play_path: Path | None = None
        self._recording = False
        self._record_chunks: list[bytes] = []
        self._record_source = None
        self._record_io = None
        self.player = None
        self.audio_output = None
        self.setWindowTitle("raugen-audio-editing")
        self.resize(1360, 860)
        self.setMinimumSize(1100, 700)
        self.setAcceptDrops(True)
        self._build_menu()
        self._build_toolbar()
        self._build_body()
        self.setStatusBar(QStatusBar())
        self.clock = QTimer(self)
        self.clock.setInterval(40)
        self.clock.timeout.connect(self._tick)
        if MULTIMEDIA:
            self.player = QMediaPlayer(self)
            self.audio_output = QAudioOutput(self)
            self.player.setAudioOutput(self.audio_output)
            self.player.playbackStateChanged.connect(self._playback_changed)
        self.refresh()

    def visible_range(self) -> tuple[float, float]:
        duration = max(self.project.duration, 0.001)
        span = duration / max(1.0, self.zoom)
        start = min(max(0.0, self.view_start), max(0.0, duration - span))
        return start, span

    def _build_menu(self) -> None:
        brand = QWidget()
        layout = QHBoxLayout(brand)
        layout.setContentsMargins(8, 0, 10, 0)
        mark = QLabel()
        mark.setFixedSize(12, 12)
        mark.setStyleSheet("background:#6366f1;border-radius:3px;")
        title = QLabel("raugen-audio-editing")
        title.setObjectName("title")
        layout.addWidget(mark)
        layout.addWidget(title)
        self.brand = brand
        self.menuBar().setCornerWidget(brand, Qt.Corner.TopLeftCorner)

        file_menu = self.menuBar().addMenu("File")
        self._add(file_menu, "Open audio or video…", self.open_replace, QKeySequence.StandardKey.Open)
        self._add(file_menu, "Insert audio at cursor…", self.open_insert)
        self._add(file_menu, "Add audio at end…", self.open_append)
        self._add(file_menu, "Record from microphone", self.toggle_record)
        file_menu.addSeparator()
        self._add(file_menu, "Export", self.export_current, QKeySequence.StandardKey.Save)
        self._add(file_menu, "Export settings…", lambda: self.tabs.setCurrentIndex(1))
        file_menu.addSeparator()
        self._add(file_menu, "Close", self.close_audio)

        edit = self.menuBar().addMenu("Edit")
        self._add(edit, "Undo", self.undo, QKeySequence.StandardKey.Undo)
        self._add(edit, "Redo", self.redo, QKeySequence.StandardKey.Redo)
        edit.addSeparator()
        self._add(edit, "Cut", self.cut, QKeySequence.StandardKey.Cut)
        self._add(edit, "Copy", self.copy, QKeySequence.StandardKey.Copy)
        self._add(edit, "Paste", self.paste, QKeySequence.StandardKey.Paste)
        self._add(edit, "Delete selection", self.delete_selection, QKeySequence.StandardKey.Delete)
        self._add(edit, "Trim to selection", self.trim, QKeySequence("T"))
        edit.addSeparator()
        self._add(edit, "Select all", self.select_all, QKeySequence.StandardKey.SelectAll)
        self._add(edit, "Deselect", self.deselect, QKeySequence("Esc"))

        clip = self.menuBar().addMenu("Clip")
        self._add(clip, "Split at cursor", self.split, QKeySequence("S"))
        self._add(clip, "Clip from selection", self.clip_selection)
        self._add(clip, "Duplicate clip", self.duplicate, QKeySequence("Ctrl+D"))
        self._add(clip, "Reverse clip", self.reverse_clip)
        self._add(clip, "Remove clip", self.remove_clip)
        clip.addSeparator()
        self._add(clip, "Insert silence…", lambda: self.tabs.setCurrentIndex(0))

        markers = self.menuBar().addMenu("Markers")
        self._add(markers, "Add marker at cursor", self.add_marker, QKeySequence("M"))
        self._add(markers, "Region from selection", self.add_region, QKeySequence("R"))
        self._add(markers, "Export regions…", self.export_regions)
        self._add(markers, "Markers list", lambda: self.tabs.setCurrentIndex(2))

        track = self.menuBar().addMenu("Track")
        self._add(track, "Add audio as a new track…", self.open_track)
        self._add(track, "Add empty track", self.add_track)
        self._add(track, "Mute selected track", self.toggle_mute)
        self._add(track, "Solo selected track", self.toggle_solo)
        self._add(track, "Remove selected track", self.remove_track)

        effects = self.menuBar().addMenu("Effects")
        self._add(effects, "Volume…", lambda: self.tabs.setCurrentIndex(0))
        self._add(effects, "Normalize", self.normalize)
        self._add(effects, "Fade in…", lambda: self.tabs.setCurrentIndex(0))
        self._add(effects, "Fade out…", lambda: self.tabs.setCurrentIndex(0))
        effects.addSeparator()
        self._add(effects, "Reset effects", self.reset_effects)

        convert = self.menuBar().addMenu("Convert")
        for fmt in engine.TARGET_FORMATS:
            self._add(convert, f"To {engine.FORMAT_LABELS[fmt]}", lambda checked=False, value=fmt: self.choose_format(value))

        view = self.menuBar().addMenu("View")
        self._add(view, "Zoom in", lambda: self.zoom_by(2), QKeySequence.StandardKey.ZoomIn)
        self._add(view, "Zoom out", lambda: self.zoom_by(0.5), QKeySequence.StandardKey.ZoomOut)
        self._add(view, "Fit to window", self.fit, QKeySequence("Ctrl+0"))
        self._add(view, "Zoom to selection", self.zoom_selection)

        help_menu = self.menuBar().addMenu("Help")
        self._add(help_menu, "Keyboard shortcuts", self.show_shortcuts, QKeySequence("?"))
        self._add(help_menu, "Online Audio Editing Studio", self.open_online)

    def _add(self, menu, label, slot, shortcut=None) -> QAction:
        action = QAction(label, self)
        if shortcut is not None:
            action.setShortcut(shortcut)
        action.triggered.connect(slot)
        menu.addAction(action)
        return action

    def _build_toolbar(self) -> None:
        bar = QToolBar()
        bar.setMovable(False)
        self.addToolBar(bar)
        for label, slot in (
            ("Open", self.open_replace),
            ("Record", self.toggle_record),
            ("Play", self.toggle_play),
            ("Start", self.go_start),
            ("Undo", self.undo),
            ("Redo", self.redo),
            ("Trim", self.trim),
            ("Delete", self.delete_selection),
            ("Cut", self.cut),
            ("Copy", self.copy),
            ("Paste", self.paste),
            ("Split", self.split),
            ("Marker", self.add_marker),
            ("Zoom −", lambda: self.zoom_by(0.5)),
            ("Zoom +", lambda: self.zoom_by(2)),
            ("Fit", self.fit),
        ):
            action = QAction(label, self)
            action.triggered.connect(slot)
            bar.addAction(action)
            if label == "Play":
                self.play_action = action
        spacer = QWidget()
        spacer.setSizePolicy(spacer.sizePolicy().horizontalPolicy(), spacer.sizePolicy().verticalPolicy())
        bar.addWidget(spacer)
        export = QPushButton("Export")
        export.setObjectName("primary")
        export.clicked.connect(self.export_current)
        bar.addWidget(export)
        self.export_button = export

    def _build_body(self) -> None:
        splitter = QSplitter()
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self.waveform = Waveform(self)
        self.waveform.changed.connect(self._selection_changed)
        left_layout.addWidget(self.waveform, 1)
        self.info = QLabel("No audio open")
        self.info.setObjectName("muted")
        self.info.setContentsMargins(12, 6, 12, 8)
        left_layout.addWidget(self.info)
        splitter.addWidget(left)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._edit_tab(), "Edit")
        self.tabs.addTab(self._export_tab(), "Export")
        self.tabs.addTab(self._markers_tab(), "Markers")
        self.tabs.setMinimumWidth(360)
        splitter.addWidget(self.tabs)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        self.setCentralWidget(splitter)

    def _edit_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        form = QFormLayout()
        self.sel_start = QDoubleSpinBox()
        self.sel_end = QDoubleSpinBox()
        for box in (self.sel_start, self.sel_end):
            box.setDecimals(3)
            box.setRange(0, 24 * 3600)
            box.setSingleStep(0.01)
        self.sel_start.valueChanged.connect(self._selection_fields)
        self.sel_end.valueChanged.connect(self._selection_fields)
        form.addRow("Start", self.sel_start)
        form.addRow("End", self.sel_end)
        layout.addLayout(form)
        row = QHBoxLayout()
        trim = QPushButton("Trim to it")
        trim.clicked.connect(self.trim)
        delete = QPushButton("Delete")
        delete.clicked.connect(self.delete_selection)
        row.addWidget(trim)
        row.addWidget(delete)
        layout.addLayout(row)

        layout.addWidget(QLabel("Whole mix"))
        mix = QFormLayout()
        self.gain = QSlider(Qt.Orientation.Horizontal)
        self.gain.setRange(-48, 24)
        self.fade_in = QSlider(Qt.Orientation.Horizontal)
        self.fade_out = QSlider(Qt.Orientation.Horizontal)
        self.fade_in.setRange(0, 100)
        self.fade_out.setRange(0, 100)
        self.gain.valueChanged.connect(self._mix_changed)
        self.fade_in.valueChanged.connect(self._mix_changed)
        self.fade_out.valueChanged.connect(self._mix_changed)
        mix.addRow("Volume", self.gain)
        mix.addRow("Fade in", self.fade_in)
        mix.addRow("Fade out", self.fade_out)
        layout.addLayout(mix)
        buttons = QHBoxLayout()
        normalize = QPushButton("Normalize")
        normalize.clicked.connect(self.normalize)
        reset = QPushButton("Reset")
        reset.clicked.connect(self.reset_effects)
        buttons.addWidget(normalize)
        buttons.addWidget(reset)
        layout.addLayout(buttons)

        layout.addWidget(QLabel("Clip"))
        clip_form = QFormLayout()
        self.clip_gain = QSlider(Qt.Orientation.Horizontal)
        self.clip_gain.setRange(-48, 24)
        self.clip_gain.valueChanged.connect(self._clip_changed)
        self.reverse_box = QCheckBox("Reverse")
        self.reverse_box.toggled.connect(self._clip_changed)
        clip_form.addRow("Volume", self.clip_gain)
        clip_form.addRow(self.reverse_box)
        layout.addLayout(clip_form)
        silence_row = QHBoxLayout()
        self.silence = QDoubleSpinBox()
        self.silence.setRange(0.1, 600)
        self.silence.setValue(1.0)
        insert = QPushButton("Insert silence")
        insert.clicked.connect(self.insert_silence)
        silence_row.addWidget(self.silence)
        silence_row.addWidget(insert)
        layout.addLayout(silence_row)

        layout.addWidget(QLabel("Clean up selected clip"))
        clean = QFormLayout()
        self.denoise = QComboBox()
        self.denoise.addItems(["light", "medium", "strong"])
        self.denoise.setCurrentText("medium")
        denoise_btn = QPushButton("Reduce noise")
        denoise_btn.clicked.connect(self.apply_denoise)
        clean.addRow("Noise", self.denoise)
        clean.addRow(denoise_btn)
        self.pause_db = QSlider(Qt.Orientation.Horizontal)
        self.pause_db.setRange(-70, -20)
        self.pause_db.setValue(-45)
        self.pause_len = QDoubleSpinBox()
        self.pause_len.setRange(0.3, 10)
        self.pause_len.setValue(1.0)
        pause_btn = QPushButton("Shorten pauses")
        pause_btn.clicked.connect(self.apply_silence)
        clean.addRow("Quieter than", self.pause_db)
        clean.addRow("Longer than", self.pause_len)
        clean.addRow(pause_btn)
        self.tempo = QDoubleSpinBox()
        self.tempo.setRange(0.5, 2.0)
        self.tempo.setSingleStep(0.05)
        self.tempo.setValue(1.0)
        self.pitch = QDoubleSpinBox()
        self.pitch.setRange(-12, 12)
        speed_btn = QPushButton("Apply speed and pitch")
        speed_btn.clicked.connect(self.apply_speed)
        clean.addRow("Speed", self.tempo)
        clean.addRow("Pitch", self.pitch)
        clean.addRow(speed_btn)
        self.loudness = QComboBox()
        self.loudness.addItem("−14 LUFS · streaming", -14)
        self.loudness.addItem("−16 LUFS · podcasts", -16)
        self.loudness.addItem("−23 LUFS · broadcast", -23)
        self.loudness.setCurrentIndex(1)
        loud_btn = QPushButton("Set loudness")
        loud_btn.clicked.connect(self.apply_loudness)
        clean.addRow("Loudness", self.loudness)
        clean.addRow(loud_btn)
        layout.addLayout(clean)

        layout.addWidget(QLabel("Track EQ"))
        eq = QFormLayout()
        self.eq_preset = QComboBox()
        self.eq_preset.addItems(["flat", "voice", "warm", "bass", "bright", "rumble", "telephone"])
        self.eq_preset.currentTextChanged.connect(self._eq_preset)
        self.low_cut = QSlider(Qt.Orientation.Horizontal)
        self.low_cut.setRange(0, 400)
        self.eq_low = QSlider(Qt.Orientation.Horizontal)
        self.eq_mid = QSlider(Qt.Orientation.Horizontal)
        self.eq_high = QSlider(Qt.Orientation.Horizontal)
        for slider in (self.eq_low, self.eq_mid, self.eq_high):
            slider.setRange(-24, 24)
        for slider in (self.low_cut, self.eq_low, self.eq_mid, self.eq_high):
            slider.valueChanged.connect(self._eq_changed)
        eq.addRow("Preset", self.eq_preset)
        eq.addRow("Low cut", self.low_cut)
        eq.addRow("Low", self.eq_low)
        eq.addRow("Mid", self.eq_mid)
        eq.addRow("High", self.eq_high)
        layout.addLayout(eq)

        layout.addWidget(QLabel("Track compressor"))
        self.comp_preset = QComboBox()
        self.comp_preset.addItems(["off", "gentle", "voice", "music", "heavy"])
        self.comp_preset.currentTextChanged.connect(self._comp_preset)
        layout.addWidget(self.comp_preset)
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        return scroll

    def _export_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.format_box = QComboBox()
        for fmt in engine.TARGET_FORMATS:
            self.format_box.addItem(f"{engine.FORMAT_LABELS[fmt]} — {engine.FORMAT_HINTS[fmt]}", fmt)
        self.format_box.currentIndexChanged.connect(self._format_changed)
        layout.addWidget(self.format_box)
        form = QFormLayout()
        self.bitrate_box = QComboBox()
        self.rate_box = QComboBox()
        self.rate_box.addItem("Original", None)
        self.rate_box.addItem("44.1 kHz", 44100)
        self.rate_box.addItem("48 kHz", 48000)
        self.channel_box = QComboBox()
        self.channel_box.addItem("Original", None)
        self.channel_box.addItem("Mono", 1)
        self.channel_box.addItem("Stereo", 2)
        self.depth_box = QComboBox()
        for depth in engine.WAV_BIT_DEPTHS:
            self.depth_box.addItem("32-bit" if depth == 32 else f"{depth}-bit", depth)
        self.selection_only = QCheckBox("Export selection only")
        form.addRow("Bitrate", self.bitrate_box)
        form.addRow("Sample rate", self.rate_box)
        form.addRow("Channels", self.channel_box)
        form.addRow("WAV depth", self.depth_box)
        form.addRow(self.selection_only)
        layout.addLayout(form)
        export = QPushButton("Export")
        export.setObjectName("primary")
        export.clicked.connect(self.export_current)
        layout.addWidget(export)
        self.export_note = QLabel("WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, and ALAC are converted on this device.")
        self.export_note.setWordWrap(True)
        self.export_note.setObjectName("muted")
        layout.addWidget(self.export_note)
        layout.addStretch(1)
        wav_index = self.format_box.findData("wav")
        if wav_index >= 0:
            self.format_box.setCurrentIndex(wav_index)
        self._format_changed()
        return page

    def _markers_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.marker_list = QListWidget()
        self.marker_list.itemClicked.connect(self._jump_marker)
        layout.addWidget(self.marker_list)
        add = QPushButton("Add marker at cursor")
        add.clicked.connect(self.add_marker)
        region = QPushButton("Region from selection")
        region.clicked.connect(self.add_region)
        export = QPushButton("Export regions")
        export.clicked.connect(self.export_regions)
        layout.addWidget(add)
        layout.addWidget(region)
        layout.addWidget(export)
        return page

    def invalidate(self) -> None:
        self._mix = None

    def mix(self):
        if self._mix is None and self.project.has_audio:
            self._mix = engine.render(self.project)
        return self._mix

    def refresh(self) -> None:
        self._sync_controls()
        if self.project.has_audio:
            samples = self.mix()
            self.waveform.set_peaks(engine.peaks(samples, 1600))
            channels = "Mono" if self.project.channels == 1 else "Stereo"
            selection = ""
            if self.project.selection and self.project.selection.length:
                span = self.project.selection.normalized()
                selection = f" · selection {engine.format_time(span.length)}"
            self.info.setText(
                f"{self.project.file_name} · {engine.format_time(self.project.duration)} · "
                f"{self.project.sample_rate} Hz · {channels}{selection}"
            )
            self.export_button.setText(f"Export {engine.FORMAT_LABELS[self.export_format]}")
        else:
            self.waveform.set_peaks(None)
            self.info.setText("No audio open")
            self.export_button.setText("Export")
        self.marker_list.clear()
        for marker in self.project.markers:
            label = f"{engine.format_time(marker.time)}  {marker.name}"
            if marker.end is not None:
                label += f" → {engine.format_time(marker.end)}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, marker.time)
            self.marker_list.addItem(item)
        self.statusBar().showMessage(self.info.text())
        self.waveform.update()

    def _sync_controls(self) -> None:
        self.gain.blockSignals(True)
        self.fade_in.blockSignals(True)
        self.fade_out.blockSignals(True)
        self.gain.setValue(int(round(self.project.effects.gain_db * 2)))
        max_fade = max(0.1, min(10.0, self.project.duration or 0.1))
        self.fade_in.setValue(int(round((self.project.effects.fade_in / max_fade) * 100)))
        self.fade_out.setValue(int(round((self.project.effects.fade_out / max_fade) * 100)))
        self.gain.blockSignals(False)
        self.fade_in.blockSignals(False)
        self.fade_out.blockSignals(False)
        if self.project.selection:
            span = self.project.selection.normalized()
            self.sel_start.blockSignals(True)
            self.sel_end.blockSignals(True)
            self.sel_start.setValue(span.start)
            self.sel_end.setValue(span.end)
            self.sel_start.blockSignals(False)
            self.sel_end.blockSignals(False)
        clip = self.project.clip(self.project.selected_clip)
        self.clip_gain.blockSignals(True)
        self.reverse_box.blockSignals(True)
        self.clip_gain.setValue(int(round((clip.gain_db if clip else 0) * 2)))
        self.reverse_box.setChecked(bool(clip and clip.reverse))
        self.clip_gain.blockSignals(False)
        self.reverse_box.blockSignals(False)

    def _selection_changed(self) -> None:
        self.refresh()

    def _selection_fields(self) -> None:
        if not self.project.has_audio:
            return
        start = min(self.sel_start.value(), self.sel_end.value())
        end = max(self.sel_start.value(), self.sel_end.value())
        if end > start:
            self.project.selection = Range(start, end)
            self.waveform.update()

    def _mix_changed(self) -> None:
        if not self.project.has_audio:
            return
        max_fade = max(0.1, min(10.0, self.project.duration or 0.1))
        self.project.effects.gain_db = self.gain.value() / 2.0
        self.project.effects.fade_in = (self.fade_in.value() / 100.0) * max_fade
        self.project.effects.fade_out = (self.fade_out.value() / 100.0) * max_fade
        self.invalidate()
        self.refresh()

    def _clip_changed(self) -> None:
        clip = self.project.clip(self.project.selected_clip)
        if clip is None:
            return
        clip.gain_db = self.clip_gain.value() / 2.0
        clip.reverse = self.reverse_box.isChecked()
        self.invalidate()
        self.refresh()

    def _current_track(self):
        track = self.project.track_of(self.project.selected_clip)
        return track or (self.project.tracks[0] if self.project.tracks else None)

    def _eq_preset(self, name: str) -> None:
        track = self._current_track()
        preset = EQ_PRESETS.get(name)
        if track is None or preset is None:
            return
        track.eq = Eq(preset.low_cut, preset.low, preset.mid, preset.high)
        self.low_cut.blockSignals(True)
        self.eq_low.blockSignals(True)
        self.eq_mid.blockSignals(True)
        self.eq_high.blockSignals(True)
        self.low_cut.setValue(int(preset.low_cut))
        self.eq_low.setValue(int(preset.low * 2))
        self.eq_mid.setValue(int(preset.mid * 2))
        self.eq_high.setValue(int(preset.high * 2))
        self.low_cut.blockSignals(False)
        self.eq_low.blockSignals(False)
        self.eq_mid.blockSignals(False)
        self.eq_high.blockSignals(False)
        self.invalidate()
        self.refresh()

    def _eq_changed(self) -> None:
        track = self._current_track()
        if track is None:
            return
        track.eq = Eq(
            low_cut=float(self.low_cut.value()),
            low=self.eq_low.value() / 2.0,
            mid=self.eq_mid.value() / 2.0,
            high=self.eq_high.value() / 2.0,
        )
        self.invalidate()
        self.refresh()

    def _comp_preset(self, name: str) -> None:
        track = self._current_track()
        if track is None:
            return
        if name == "off":
            track.compressor = Compressor()
        elif name in COMPRESSOR_PRESETS:
            preset = COMPRESSOR_PRESETS[name]
            track.compressor = Compressor(
                preset.on, preset.threshold, preset.ratio, preset.attack, preset.release, preset.output
            )
        self.invalidate()
        self.refresh()

    def _format_changed(self) -> None:
        self.export_format = self.format_box.currentData() or "wav"
        self.bitrate_box.blockSignals(True)
        self.bitrate_box.clear()
        rates = engine.BITRATES.get(self.export_format)
        self.bitrate_box.setEnabled(bool(rates))
        if rates:
            if self.export_format == "mp3":
                self.bitrate_box.addItem("VBR", None)
            for rate in rates:
                self.bitrate_box.addItem(f"{rate} kb/s", rate)
            if self.export_format != "mp3":
                self.bitrate_box.setCurrentIndex(1 if 192 in rates else 0)
        self.bitrate_box.blockSignals(False)
        self.depth_box.setEnabled(self.export_format == "wav")
        self.rate_box.setEnabled(self.export_format != "opus")
        self.export_button.setText(f"Export {engine.FORMAT_LABELS[self.export_format]}")

    def choose_format(self, fmt: str) -> None:
        index = self.format_box.findData(fmt)
        if index >= 0:
            self.format_box.setCurrentIndex(index)
        self.tabs.setCurrentIndex(1)

    def _error(self, message: str) -> None:
        QMessageBox.warning(self, "raugen-audio-editing", message)

    def _run(self, action) -> None:
        try:
            action()
        except StudioError as exc:
            self._error(str(exc))
            return
        self.invalidate()
        self.refresh()

    def _pick_open(self) -> str:
        path, _ = QFileDialog.getOpenFileName(self, "Open audio or video", "", engine.OPEN_FILTER)
        return path

    def open_path(self, path: str, mode: str = "replace") -> None:
        self.stop()
        self._run(lambda: engine.open_into(self.project, path, mode))
        self.fit()

    def open_replace(self) -> None:
        path = self._pick_open()
        if path:
            self.open_path(path, "replace")

    def open_insert(self) -> None:
        path = self._pick_open()
        if path:
            self.open_path(path, "insert")

    def open_append(self) -> None:
        path = self._pick_open()
        if path:
            self.open_path(path, "append")

    def open_track(self) -> None:
        path = self._pick_open()
        if path:
            self.open_path(path, "track")

    def close_audio(self) -> None:
        if self.project.has_audio:
            answer = QMessageBox.question(self, "raugen-audio-editing", "Close this audio? Unsaved edits will be lost.")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.stop()
        engine.close_project(self.project)
        self.invalidate()
        self.refresh()

    def undo(self) -> None:
        self.project.undo()
        self.invalidate()
        self.refresh()

    def redo(self) -> None:
        self.project.redo()
        self.invalidate()
        self.refresh()

    def cut(self) -> None:
        self._run(lambda: engine.cut_selection(self.project))

    def copy(self) -> None:
        self._run(lambda: engine.copy_selection(self.project))

    def paste(self) -> None:
        self._run(lambda: engine.paste_clipboard(self.project))

    def delete_selection(self) -> None:
        self._run(lambda: engine.delete_selection(self.project))

    def trim(self) -> None:
        self._run(lambda: engine.trim_to_selection(self.project))

    def select_all(self) -> None:
        if self.project.has_audio:
            self.project.selection = Range(0.0, self.project.duration)
            self.refresh()

    def deselect(self) -> None:
        self.project.selection = None
        self.refresh()

    def split(self) -> None:
        self._run(lambda: engine.split_at_cursor(self.project))

    def clip_selection(self) -> None:
        self._run(lambda: engine.clip_from_selection(self.project))

    def duplicate(self) -> None:
        clip_id = self.project.selected_clip
        self._run(lambda: engine.duplicate_clip(self.project, clip_id or ""))

    def reverse_clip(self) -> None:
        clip = self.project.clip(self.project.selected_clip)
        if clip is None:
            self._error("Select a clip to reverse.")
            return
        clip.reverse = not clip.reverse
        self.invalidate()
        self.refresh()

    def remove_clip(self) -> None:
        clip_id = self.project.selected_clip
        self._run(lambda: engine.delete_clip(self.project, clip_id or ""))

    def insert_silence(self) -> None:
        self._run(lambda: engine.insert_silence(self.project, self.silence.value()))

    def add_marker(self) -> None:
        self._run(lambda: engine.add_marker(self.project))

    def add_region(self) -> None:
        self._run(lambda: engine.region_from_selection(self.project))

    def add_track(self) -> None:
        self._run(lambda: engine.add_track(self.project))

    def toggle_mute(self) -> None:
        track = self._current_track()
        if track is None:
            return
        track.mute = not track.mute
        self.invalidate()
        self.refresh()

    def toggle_solo(self) -> None:
        track = self._current_track()
        if track is None:
            return
        track.solo = not track.solo
        self.invalidate()
        self.refresh()

    def remove_track(self) -> None:
        track = self._current_track()
        if track is None:
            return
        self._run(lambda: engine.remove_track(self.project, track.id))

    def normalize(self) -> None:
        self._run(lambda: engine.normalize(self.project))

    def reset_effects(self) -> None:
        self.project.effects.gain_db = 0
        self.project.effects.fade_in = 0
        self.project.effects.fade_out = 0
        self.invalidate()
        self.refresh()

    def _selected_clip_id(self) -> str:
        clip = self.project.clip(self.project.selected_clip) or self.project.clip_at(self.project.cursor)
        if clip is None:
            raise StudioError("Select a clip first.")
        self.project.selected_clip = clip.id
        return clip.id

    def apply_denoise(self) -> None:
        self._run(lambda: engine.apply_clip_effect(self.project, self._selected_clip_id(), "denoise", strength=self.denoise.currentText()))

    def apply_silence(self) -> None:
        self._run(
            lambda: engine.apply_clip_effect(
                self.project,
                self._selected_clip_id(),
                "silence",
                threshold=self.pause_db.value(),
                min_silence=self.pause_len.value(),
            )
        )

    def apply_speed(self) -> None:
        self._run(
            lambda: engine.apply_clip_effect(
                self.project,
                self._selected_clip_id(),
                "speed",
                tempo=self.tempo.value(),
                semitones=self.pitch.value(),
            )
        )

    def apply_loudness(self) -> None:
        self._run(
            lambda: engine.apply_clip_effect(
                self.project,
                self._selected_clip_id(),
                "loudness",
                target=self.loudness.currentData(),
            )
        )

    def zoom_by(self, factor: float) -> None:
        if not self.project.has_audio:
            return
        center = self.project.cursor
        self.zoom = max(1.0, min(64.0, self.zoom * factor))
        _, span = self.visible_range()
        self.view_start = max(0.0, center - span / 2)
        self.waveform.update()

    def fit(self) -> None:
        self.zoom = 1.0
        self.view_start = 0.0
        self.waveform.update()

    def zoom_selection(self) -> None:
        if not self.project.selection or self.project.selection.length <= 0:
            return
        span = self.project.selection.normalized()
        self.zoom = max(1.0, self.project.duration / max(span.length, 0.001))
        self.view_start = span.start
        self.waveform.update()

    def go_start(self) -> None:
        self.project.cursor = 0.0
        self.waveform.update()

    def toggle_play(self) -> None:
        if not self.project.has_audio:
            return
        if not MULTIMEDIA or self.player is None:
            self._error("Audio playback needs Qt Multimedia on this device.")
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.clock.stop()
            self.play_action.setText("Play")
            return
        samples = self.mix()
        rate = self.project.sample_rate
        if self.project.selection and self.project.selection.length:
            span = self.project.selection.normalized()
            start = int(round(span.start * rate))
            end = int(round(span.end * rate))
            samples = samples[start:end]
            offset = span.start
        else:
            start = int(round(self.project.cursor * rate))
            samples = samples[start:]
            offset = self.project.cursor
        folder = Path(tempfile.mkdtemp(prefix="raugen-audio-play-"))
        path = engine.write_wav(folder / "play.wav", samples, rate)
        self._play_path = path
        self._play_offset = offset
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.player.play()
        self.clock.start()
        self.play_action.setText("Pause")

    def stop(self) -> None:
        if self.player is not None:
            self.player.stop()
        self.clock.stop()
        if hasattr(self, "play_action"):
            self.play_action.setText("Play")

    def _tick(self) -> None:
        if self.player is None:
            return
        self.project.cursor = self._play_offset + self.player.position() / 1000.0
        self.waveform.update()

    def _playback_changed(self, state) -> None:
        if self.player is None:
            return
        if state == QMediaPlayer.PlaybackState.StoppedState:
            self.clock.stop()
            self.play_action.setText("Play")

    def toggle_record(self) -> None:
        if self._recording:
            self._stop_record()
            return
        if not MULTIMEDIA:
            self._error("Microphone recording needs Qt Multimedia on this device.")
            return
        device = QMediaDevices.defaultAudioInput()
        if device.isNull():
            self._error("No microphone is available.")
            return
        fmt = QAudioFormat()
        fmt.setSampleRate(44100)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not device.isFormatSupported(fmt):
            fmt = device.preferredFormat()
        self._record_format = fmt
        self._record_chunks = []
        self._record_source = QAudioSource(device, fmt, self)
        self._record_io = self._record_source.start()
        self._record_io.readyRead.connect(self._read_record)
        self._recording = True
        self.statusBar().showMessage("Recording… choose Record again to stop")

    def _read_record(self) -> None:
        if self._record_io is not None:
            self._record_chunks.append(bytes(self._record_io.readAll()))

    def _stop_record(self) -> None:
        if self._record_source is not None:
            self._record_source.stop()
        self._recording = False
        raw = b"".join(self._record_chunks)
        if not raw:
            self._error("The recording was empty.")
            return
        import numpy as np

        fmt = self._record_format
        if fmt.sampleFormat() == QAudioFormat.SampleFormat.Int16:
            samples = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
        else:
            samples = np.frombuffer(raw, dtype="<f4").astype("float32")
        channels = max(1, fmt.channelCount())
        if channels > 1:
            samples = samples.reshape(-1, channels)
        folder = Path(tempfile.mkdtemp(prefix="raugen-audio-rec-"))
        path = engine.write_wav(folder / "recording.wav", samples, fmt.sampleRate())
        mode = "append" if self.project.has_audio else "replace"
        self.open_path(str(path), mode)

    def export_current(self) -> None:
        if not self.project.has_audio:
            self._error("Open audio first.")
            return
        fmt = self.export_format
        suffix = "m4a" if fmt == "alac" else fmt
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export audio",
            f"{self.project.file_name}.{suffix}",
            f"{engine.FORMAT_LABELS[fmt]} (*.{suffix})",
        )
        if not path:
            return
        try:
            engine.export_audio(
                self.project,
                path,
                fmt,
                bitrate=self.bitrate_box.currentData(),
                sample_rate=self.rate_box.currentData(),
                channels=self.channel_box.currentData(),
                bit_depth=self.depth_box.currentData() or 16,
                selection_only=self.selection_only.isChecked(),
            )
        except StudioError as exc:
            self._error(str(exc))
            return
        self.statusBar().showMessage(f"Exported {path}")

    def export_regions(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Export regions")
        if not folder:
            return
        try:
            written = engine.export_regions(self.project, folder, self.export_format)
        except StudioError as exc:
            self._error(str(exc))
            return
        self.statusBar().showMessage(f"Exported {len(written)} regions")

    def _jump_marker(self, item: QListWidgetItem) -> None:
        self.project.cursor = float(item.data(Qt.ItemDataRole.UserRole))
        self.waveform.update()

    def show_shortcuts(self) -> None:
        QMessageBox.information(
            self,
            "Keyboard shortcuts",
            "Space  Play or pause\n"
            "Ctrl+O  Open\n"
            "Ctrl+S  Export\n"
            "Ctrl+Z  Undo\n"
            "T  Trim to selection\n"
            "S  Split at cursor\n"
            "M  Add marker\n"
            "R  Region from selection\n"
            "Delete  Delete selection\n"
            "Ctrl+0  Fit to window",
        )

    def open_online(self) -> None:
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl("https://raugen.com/ai-studio/audio-editing-studio"))

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Space:
            self.toggle_play()
            return
        super().keyPressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        urls = event.mimeData().urls()
        if not urls:
            return
        path = urls[0].toLocalFile()
        if path:
            self.open_path(path, "replace" if not self.project.has_audio else "append")

    def closeEvent(self, event) -> None:  # noqa: N802
        self.stop()
        if self._recording:
            self._stop_record()
        super().closeEvent(event)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("raugen-audio-editing")
    app.setApplicationDisplayName("raugen-audio-editing")
    app.setStyleSheet(STYLE)
    window = StudioWindow()
    window.show()
    return app.exec()
