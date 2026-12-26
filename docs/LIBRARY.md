# Raugen Audio Editing for Python

Use `raugen_audio_editing` to run the same engine from a script without opening a browser. Install with Git and Python 3.11 or later in an activated virtual environment.

```bash
python -m pip install git+https://github.com/raugen-ai/raugen-audio-editing.git
```

For a checkout, use `python -m pip install -e .` in the repository root instead. Run the examples from a writable directory. Use distinct output names to preserve your originals.

## Export a selection and the full mix

Use a `clip.wav` at least two seconds long. The engine takes times in seconds. A selection limits the first export while keeping the full project available for the next one.

```python
from raugen_audio_editing import Engine

audio = Engine.from_path("clip.wav")
audio.set_selection(0.5, 1.5)
audio.export_audio("excerpt.wav", "wav", selection_only=True)
audio.export_audio("mix.wav", "wav", sample_rate=48000, bit_depth=24)
```

Use `trim()` before export if later edits should operate on just that passage. Set a nonempty range before using `selection_only=True`. Without a valid selection the exporter can write the full mix.

## Exchange editable projects

An application can store an editable project as bytes. The following example uses the same input file twice to illustrate parallel tracks. Use separate recordings for an actual mix.

```python
from raugen_audio_editing import Engine

editor = Engine.from_path("clip.wav")
editor.set_track(name="Dialogue")
editor.set_eq_preset("warm")
editor.open("clip.wav", mode="track")
editor.set_track(name="Second take", gain_db=-12, pan=0.25)
editor.set_cursor(0.25)
editor.split()
editor.add_marker("Pickup")
editor.set_selection(0.5, 1.5)
region = editor.add_region()
editor.rename_marker(region.id, "Answer")

payload = editor.to_project()
session = Engine.from_project(payload)
session.select_track(session.project.tracks[0].id)
session.set_compressor_preset("voice")
path = session.export_project("session.raugen-audio")
reopened = Engine.from_path(path)
reopened.export_regions("answers", "wav")
```

Use `editor.open(path)` to replace the active project after validation. A project cannot be appended, inserted or imported as a track. To mix two projects, export one to WAV and import that WAV with `mode="track"`. Catch `StudioError` when opening invalid projects.

The [version 1 format](../raugen_audio_editing/project_io.py) is an uncompressed ZIP containing `project.json` and interleaved little-endian float32 buffers at the project rate and channel count. Each referenced source appears once, even across multiple clips. The archive contains whole referenced recordings. See [project limits and privacy](DESKTOP.md#save-and-reopen-a-project). Reopening starts with empty undo, redo and clipboard state.

## Write aligned tracks to a ZIP

This example exports a half-second range at 48 kHz. Each track starts at the same frame. Use the original sample rate and channel count by omitting `sample_rate` and `channels`.

```python
from io import BytesIO
from zipfile import ZipFile
from raugen_audio_editing import Engine

editor = Engine.from_path("clip.wav")
editor.open("clip.wav", mode="track")
editor.set_track(name="Room", gain_db=-6)
editor.set_selection(0.25, 0.75)
buffer = BytesIO()
editor.write_stems(buffer, selection_only=True, bit_depth=24, sample_rate=48000)
with ZipFile(buffer) as archive:
    assert archive.namelist() == ["01 - Track 1.wav", "02 - Room.wav"]
```

`editor.export_stems("tracks.zip", **options)` writes to disk. The Python default is 24-bit PCM. The engine accepts 16, 24 or 32 bits, one or two channels, and the session rate, 44,100 Hz or 48,000 Hz. It applies channel processing and bypasses mute, solo, master gain and master fades. Every track with clips is included. A missing or empty selection with `selection_only=True` raises `StudioError`.

## Inspect duration and convert to FLAC

```python
from raugen_audio_editing import convert_file, decode_file

samples, rate = decode_file("clip.wav")
print(f"{len(samples) / rate:.2f} seconds at {rate} Hz")
convert_file("clip.wav", "archive.flac")
```

Use `convert_file` to transcode a source without applying the current project’s edits. Pass `fmt="alac"` for Apple Lossless because the `.m4a` extension alone is ambiguous. For scripts processing many recordings, handle `StudioError` per file and check the FFmpeg installation when decoding fails. The module functions that take a `Project` can use `audio.project`.

## API reference

The table lists public imports and selected methods. See the [engine](../raugen_audio_editing/engine.py) for implementation details and [tests](../tests) for more examples.

| Name | What it does |
| --- | --- |
| `Engine` | Central audio engine. Owns the project and exposes open, edit, mix, and export |
| `Engine.from_path(path, mode="replace")` | Open a file and return an engine |
| `Engine.from_project(data)` and `engine.to_project()` | Read and write a self-contained project in memory |
| `engine.export_project(path)` | Write a `.raugen-audio` file and return its path |
| `engine.select_track(track_id)` | Select the clip at the cursor on that track, falling back to its first clip |
| `engine.set_track(name=..., gain_db=..., pan=...)` | Change any subset of the selected track’s properties. Pan applies to stereo mixes |
| `engine.rename_marker(id, name)` and `engine.delete_marker(id)` | Edit point markers or regions using their IDs |
| `convert_file(source, dest, fmt=None)` | Convert an audio or video file and return the written path |
| `decode_file(path)` | Return `(samples, sample_rate)` for an audio or video file |
| `read_wav(path)` | Return `(samples, sample_rate)` for a WAV file |
| `write_wav(path, samples, sample_rate, bit_depth=16)` | Write a WAV file and return the path |
| `Project` | In-memory audio project with tracks, selection, and cursor |
| `Range` | A time range in seconds, with `start` and `end` |
| `open_into(project, path, mode="replace")` | Open a file into a project. `mode` is `replace`, `append`, `insert`, or `track` |
| `render(project)` | Return the mixed samples for a project |
| `trim_to_selection(project)` | Keep only the current selection |
| `normalize(project)` | Adjust project gain so the peak is near -1 dB |
| `apply_fades(samples, sample_rate, fade_in, fade_out)` | Return samples with fade-in and fade-out applied |
| `export_audio(project, path, fmt, ...)` | Export the project mix and return the written path |
| `export_regions(project, folder, fmt="wav")` | Export marked regions and return the written paths |
| `AUDIO_EXTS` | Audio file extensions the library can open |
| `VIDEO_EXTS` | Video file extensions the library can open for their audio track |
| `TARGET_FORMATS` | Export formats include `mp3`, `wav`, `flac`, `aac`, `m4a`, `ogg`, `opus`, `wma`, `alac` |
| `StudioError` | Raised when a file cannot be opened, edited, or written |

ALAC is written as `.m4a`. Pass `fmt="alac"` when the destination name alone would be read as AAC.

[Studio guide](DESKTOP.md) · [Documentation index](README.md)

## Arrange clips on the timeline

`move_clip` takes an absolute time in seconds. Omit the track identifier to move within the same track. Moving keeps source boundaries and processing intact. `clip_peaks` returns the peak magnitude per bucket, independent of where you place the clip.

```python
from raugen_audio_editing import Engine

editor = Engine.from_path('clip.wav')
clip = editor.project.tracks[0].clips[0]
editor.add_track()
editor.move_clip(clip.id, 0.25, editor.project.tracks[-1].id)
assert len(editor.clip_peaks(clip.id, 128)) == 128
editor.undo()
```
