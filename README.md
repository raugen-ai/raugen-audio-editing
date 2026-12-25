# raugen-audio-editing

raugen-audio-editing is a desktop audio studio for Windows, macOS, and Linux. Open audio or video, trim and join clips, fade and change volume, record from the microphone, and export WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, or ALAC.

The online audio studio is [Audio Editing Studio](https://raugen.com/ai-studio/audio-editing-studio) on raugen.com.

![raugen-audio-editing with a waveform, a selected region, and the Edit panel](docs/ui/studio.png)

## What you can do

- Open audio, or pull the audio track out of a video
- Record from the microphone
- Play the mix, or play only the selection
- Trim, cut, copy, paste, and delete a selection
- Join files at the cursor or at the end
- Split, reverse, duplicate, and arrange clips on more than one track
- Change volume, normalize, and fade in or out
- Reduce noise, shorten pauses, change speed and pitch, and set loudness
- Apply track EQ and compression
- Add markers and export regions
- Convert to WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, or ALAC

See the [user guide](docs/DESKTOP.md) for the workspace, menus, and step-by-step tasks.

Speech-to-text and text-to-speech are on the online Audio Editing Studio. Files stay on this device.

## Supported files

| Kind | Formats |
| --- | --- |
| Audio | `.mp3` `.wav` `.ogg` `.oga` `.m4a` `.aac` `.flac` `.opus` `.wma` `.webm` `.aif` `.aiff` `.caf` |
| Video | `.mp4` `.m4v` `.mov` `.mkv` `.webm` `.avi` `.wmv` `.flv` |
| Export | `.wav` `.mp3` `.flac` `.aac` `.m4a` `.ogg` `.opus` `.wma` |

ALAC is written as `.m4a`.

## Documentation

- [Documentation index](docs/README.md) — all raugen-audio-editing documents
- [User guide](docs/DESKTOP.md) — workspace, editing, effects, and export
- [Screenshots](docs/ui/README.md) — sample view of the studio
- [Packaging](packaging/README.md) — build the Windows, macOS, and Linux packages
- [Python library](docs/LIBRARY.md) — call the studio from another Python package

## Install from source

Python 3.11 or later is required.

```bash
git clone https://github.com/raugen-ai/raugen-audio-editing.git
cd raugen-audio-editing
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .
.venv/bin/python -m raugen_audio_editing
```

On Linux and macOS, `make install` and `make run` do the same from the repository root.

Other Python packages can import the installed library. See [Use raugen-audio-editing from Python](docs/LIBRARY.md).

```python
from raugen_audio_editing import convert_file

convert_file("clip.mp3", "clip.wav")
```

On Windows, use `.venv\Scripts\python.exe -m raugen_audio_editing`.

## License

Apache-2.0. See [LICENSE](LICENSE).
