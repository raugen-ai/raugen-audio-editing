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


def test_track_and_region_controls(audio):
    app = StudioApp()
    original = app.open_files([(audio.name, audio.read_bytes())])
    app.open_files([("second.wav", audio.read_bytes())], "track")
    app.action({"op": "track", "name": "Room", "gain_db": -6, "pan": -1})
    app.action({"op": "solo"})
    mix = app.engine.render()
    assert np.max(abs(mix[:, 1])) < 1e-7
    assert 0.12 < np.max(abs(mix[:, 0])) < 0.13
    app.action({"op": "select_at", "time": 0.5})
    assert app.engine.current_track().name == "Room"
    app.action({"op": "select_track", "id": original["tracks"][0]["id"]})
    app.action({"op": "eq_preset", "name": "warm"})
    assert app.state()["tracks"][0]["eq_preset"] == "warm"
    app.action({"op": "undo"})
    assert app.state()["tracks"][0]["eq_preset"] == "flat"
    app.action({"op": "selection", "start": 0, "end": 0.1})
    key = app.action({"op": "region"})["markers"][0]["id"]
    app.action({"op": "rename_marker", "id": key, "name": "Intro"})
    app.action({"op": "delete_marker", "id": key})
    assert not app.state()["markers"]
    app.action({"op": "undo"})
    assert app.state()["markers"][0]["name"] == "Intro"
    with pytest.raises(StudioError):
        app.engine.set_track(name="Changed", pan=2)
    assert app.engine.current_track().name == "Track 1"


def test_stems_align_and_ignore_master_solo_and_mute(audio, tmp_path):
    import wave

    editor = Engine.from_path(audio)
    editor.set_track(name="Take")
    editor.toggle_solo()
    editor.open(audio, "track")
    editor.set_track(name="Take", gain_db=-6)
    editor.toggle_mute()
    editor.project.tracks[1].clips[0].at = 0.5
    editor.set_effects(-90, 1, 1)
    editor.add_track()
    editor.set_selection(0.25, 0.75)
    original = editor.project.snapshot()
    output = editor.export_stems(tmp_path / "tracks.zip", channels=2, bit_depth=24, selection_only=True)
    with ZipFile(output) as archive:
        assert archive.namelist() == ["01 - Take.wav", "02 - Take.wav"]
        with wave.open(BytesIO(archive.read("02 - Take.wav"))) as stem:
            assert (stem.getnframes(), stem.getsampwidth(), stem.getnchannels()) == (22050, 3, 2)
            assert not any(stem.readframes(11025))
            assert any(stem.readframes(11025))
    assert editor.project.snapshot() == original
    editor.clear_selection()
    with pytest.raises(StudioError):
        editor.write_stems(BytesIO(), selection_only=True)
    with pytest.raises(StudioError):
        editor.write_stems(BytesIO(), bit_depth=8)


def test_32_bit_pcm_positive_peak_keeps_sign(tmp_path):
    from raugen_audio_editing import read_wav

    peak = np.array([1, -1], dtype=np.float32)
    data, _ = read_wav(write_wav(tmp_path / "peak.wav", peak, 44100, 32))
    np.testing.assert_allclose(data, peak)


def test_move_clip_with_waveform(audio):
    engine = Engine.from_path(audio)
    original = engine.project.tracks[0]
    clip = original.clips[0]
    engine.add_track()
    other = engine.project.tracks[-1]
    before = engine.clip_peaks(clip.id, 40)
    engine.move_clip(clip.id, 0.25, other.id)
    assert engine.current_track() is other and engine.project.cursor == 0.25
    assert clip.start == 0 and clip.end == 1 and clip.at == 0.25
    np.testing.assert_array_equal(before, engine.clip_peaks(clip.id, 40))
    assert np.all(engine.render()[:11025] == 0)
    engine.to_project()
    for value in (-1, float("inf"), float("nan"), 1000000, None):
        with pytest.raises(StudioError):
            engine.move_clip(clip.id, value)
    with pytest.raises(StudioError):
        engine.move_clip(clip.id, 0, "missing")
    engine.undo()
    assert engine.project.track_of(clip.id).id == original.id
    assert engine.project.clip(clip.id).at == 0
