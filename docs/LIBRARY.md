# Use raugen-audio-editing from Python

Install the package, then import `raugen_audio_editing`. The distribution name is `raugen-audio-editing`. The import name uses an underscore because a hyphen is not valid in a Python module name.

```bash
pip install git+https://github.com/raugen-ai/raugen-audio-editing.git
```

From a local checkout:

```bash
pip install -e .
```

Importing the package does not open the desktop window.

```python
from raugen_audio_editing import convert_file, decode_file

samples, sample_rate = decode_file("clip.mp3")
print(sample_rate, samples.shape)
convert_file("clip.mp3", "clip.wav")
```

Open a project, trim a selection, and export:

```python
from raugen_audio_editing import Project, Range, export_audio, open_into, trim_to_selection

project = Project()
open_into(project, "clip.wav")
project.selection = Range(0.5, 1.5)
trim_to_selection(project)
export_audio(project, "trimmed.mp3", "mp3")
```

`convert_file` accepts the same audio and video files as the studio and can write WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, or ALAC. Failures raise `StudioError`.
