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
