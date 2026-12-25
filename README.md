# raugen-audio-editing

raugen-audio-editing is a desktop audio studio for Windows, macOS, and Linux. Open audio or video, trim and join clips, fade and change volume, record from the microphone, and export WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, or ALAC. The same package can also be imported from another Python program.

The online audio studio is [Audio Editing Studio](https://raugen.com/ai-studio/audio-editing-studio) on raugen.com.

![raugen-audio-editing with a waveform, a selected region, and the Edit panel](docs/ui/studio.png)

## Get the studio

Run raugen-audio-editing from source, or build a desktop package with the [packaging guide](packaging/README.md). A packaged build includes Python, Qt, and FFmpeg, so it opens and converts files without a separate install of those tools. Files stay on this device.

Speech-to-text and text-to-speech are on the online Audio Editing Studio.

## Features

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

## Supported files

| Kind | Formats |
| --- | --- |
| Audio | `.mp3` `.wav` `.ogg` `.oga` `.m4a` `.aac` `.flac` `.opus` `.wma` `.webm` `.aif` `.aiff` `.caf` |
| Video | `.mp4` `.m4v` `.mov` `.mkv` `.webm` `.avi` `.wmv` `.flv` |
| Export | `.wav` `.mp3` `.flac` `.aac` `.m4a` `.ogg` `.opus` `.wma` |

ALAC is written as `.m4a`.

## Requirements

- Windows, macOS, or Linux
- Python 3.11 or later, when running from source or using the library
- No separate Python or FFmpeg install for a packaged desktop build
- A microphone, when recording

## Install from source

Linux and macOS:

```bash
git clone https://github.com/raugen-ai/raugen-audio-editing.git
cd raugen-audio-editing
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m raugen_audio_editing
```

Windows:

```powershell
git clone https://github.com/raugen-ai/raugen-audio-editing.git
cd raugen-audio-editing
py -3 -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\python.exe -m raugen_audio_editing
```

On Linux and macOS, the Makefile runs the same steps from the repository root:

```bash
make install
make run
```

`make test` runs the test suite. `make package` builds the desktop package for the current system.

## Use from Python

Install the package in the environment that will import it:

```bash
pip install git+https://github.com/raugen-ai/raugen-audio-editing.git
```

The import name is `raugen_audio_editing`. Importing the library does not open the desktop window.

```python
from raugen_audio_editing import convert_file, decode_file

samples, sample_rate = decode_file("clip.mp3")
print(sample_rate, samples.shape)
convert_file("clip.mp3", "clip.wav")
```

The [library guide](docs/LIBRARY.md) lists every public function, including trim, mix, and export.

## Build a desktop package

The [packaging guide](packaging/README.md) builds `raugen-audio-editing.exe`, `raugen-audio-editing-linux`, and the two Mac disk images. Each package includes the studio, Python, Qt, and FFmpeg.

## Documentation

- [Documentation index](docs/README.md) — all raugen-audio-editing documents
- [User guide](docs/DESKTOP.md) — workspace, editing, effects, and export
- [Python library](docs/LIBRARY.md) — install, examples, and the public API
- [Screenshots](docs/ui/README.md) — sample view of the studio
- [Packaging](packaging/README.md) — build the Windows, macOS, and Linux packages

## License

Apache-2.0. See [LICENSE](LICENSE).
