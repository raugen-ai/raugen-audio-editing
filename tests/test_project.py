import json
from io import BytesIO
from zipfile import ZipFile

import numpy as np
import pytest

from raugen_audio_editing import Engine, StudioError, write_wav
from raugen_audio_editing.server import StudioApp


@pytest.fixture
def audio(tmp_path):
    samples = np.linspace(-0.25, 0.25, 44100, dtype=np.float32)
    return write_wav(tmp_path / "voice.wav", np.column_stack((samples, samples[::-1])), 44100)


def test_portable_multitrack_edit(audio, tmp_path):
    engine = Engine.from_path(audio)
    engine.set_cursor(0.25)
    engine.split()
    engine.set_clip(-4, True)
    engine.set_eq_preset("warm")
    engine.set_compressor_preset("voice")
    engine.add_marker("Intro")
    engine.open(audio, "track")
    engine.toggle_mute()
    engine.current_track().pan = -0.4
    engine.set_selection(0.3, 0.7)
    engine.copy()
    engine.add_region()
    engine.set_effects(-2, 0.01, 0.02)
    before = engine.render()
    path = engine.export_project(tmp_path / "saved" / "session.raugen-audio")
    audio.unlink()
    for restored in (Engine.from_path(path), Engine.from_project(path.read_bytes())):
        assert restored.project.clipboard is None
        assert not restored.project.can_undo and not restored.project.can_redo
        for key, value in engine.project.snapshot().items():
            if key != "sources":
                assert restored.project.snapshot()[key] == value
        for key, source in engine.project.sources.items():
            np.testing.assert_array_equal(restored.project.sources[key].samples, source.samples)
        np.testing.assert_array_equal(restored.render(), before)
        restored.duplicate_clip()
        restored.undo()
        np.testing.assert_array_equal(restored.render(), before)


def test_only_referenced_audio_is_saved_once(audio):
    engine = Engine.from_path(audio)
    engine.duplicate_clip()
    engine.open(audio, "track")
    engine.remove_track()
    assert len(engine.project.sources) == 2
    data = engine.to_project()
    assert len(engine.project.sources) == 2
    with ZipFile(BytesIO(data)) as archive:
        assert archive.namelist() == ["project.json", "audio/0.f32"]
    restored = Engine.from_project(data)
    assert len(restored.project.sources) == 1
    np.testing.assert_array_equal(restored.render(), engine.render())


@pytest.mark.parametrize("change", [
    lambda data: data.update(version=2),
    lambda data: data.update(file_name="../escape"),
    lambda data: data.update(cursor=float("nan")),
    lambda data: data.update(selected_clip="missing"),
    lambda data: data["tracks"][0]["clips"][0].update(at=999999),
    lambda data: data["tracks"][0]["clips"][0].update(source="unknown"),
    lambda data: data["tracks"][0]["clips"][0].update(end=50),
    lambda data: data["tracks"][0]["eq"].update(low="invalid"),
    lambda data: data["tracks"][0]["compressor"].update(ratio=0),
    lambda data: data["tracks"].append(data["tracks"][0]),
])
def test_bad_manifest_never_replaces_session(audio, change):
    app = StudioApp()
    state = app.open_files([(audio.name, audio.read_bytes())])
    data = BytesIO()
    with ZipFile(BytesIO(app.engine.to_project())) as source, ZipFile(data, "w") as modified:
        manifest = json.loads(source.read("project.json"))
        change(manifest)
        modified.writestr("project.json", json.dumps(manifest))
        modified.writestr("audio/0.f32", source.read("audio/0.f32"))
    with pytest.raises(StudioError):
        app.open_files([("bad.raugen-audio", data.getvalue())])
    assert app.state() == state


def test_project_is_a_single_replace_operation(audio):
    app = StudioApp()
    with pytest.raises(StudioError):
        app.engine.to_project()
    app.open_files([(audio.name, audio.read_bytes())])
    saved = ("copy.raugen-audio", app.engine.to_project())
    state = app.state()
    for files, mode in [([saved], "append"), ([saved, saved], "replace"),
                        ([("bad.raugen-audio", b"bad")], "replace")]:
        with pytest.raises(StudioError):
            app.open_files(files, mode)
        assert app.state() == state
    mix = app.mix_wav()
    app.action({"op": "close"})
    assert app.open_files([saved])["has_audio"]
    assert app.mix_wav() == mix
