# Use raugen-audio-editing from Python

Install the package, then import `raugen_audio_editing`. The distribution name is `raugen-audio-editing`. The import name uses an underscore because a hyphen is not valid in a Python module name.

```bash
pip install git+https://github.com/raugen-ai/raugen-audio-editing.git
```

From a local checkout:

```bash
make setup
```

Then import the package with `.venv/bin/python`.

Importing the package does not start the studio.

The local studio and other packages use the same `Engine`. Create one engine, open audio into it, trim a selection, and export.

```python
from raugen_audio_editing import Engine

audio = Engine.from_path("clip.wav")
audio.set_selection(0.5, 1.5)
audio.trim()
audio.export_audio("trimmed.mp3", "mp3")
```

Convert or decode a file without keeping a project:

```python
from raugen_audio_editing import convert_file, decode_file

samples, sample_rate = decode_file("clip.mp3")
print(sample_rate, samples.shape)
convert_file("clip.mp3", "clip.wav")
```

The earlier function API still works. Project functions take a `Project`.

`convert_file` accepts the same audio and video files as the studio. Failures raise `StudioError`.

## API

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
| `TARGET_FORMATS` | Export format names: `mp3`, `wav`, `flac`, `aac`, `m4a`, `ogg`, `opus`, `wma`, `alac` |
| `StudioError` | Raised when a file cannot be opened, edited, or written |

ALAC is written as `.m4a`. Pass `fmt="alac"` when the destination name alone would be read as AAC.
