# raugen-audio-editing

raugen-audio-editing is a local audio studio for Windows, macOS, and Linux. Open audio or video, trim and join clips, fade and change volume, record from the microphone, and export WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, or ALAC. The studio opens in your browser and keeps files on this device. The same package can also be imported from another Python program.

The online audio studio is [Audio Editing Studio](https://raugen.com/ai-studio/audio-editing-studio) on raugen.com.

![raugen-audio-editing with a waveform, a selected region, and the Edit panel](docs/ui/studio.png)

## Get the studio

Run raugen-audio-editing from source, or build a desktop package with the [packaging guide](packaging/README.md). A packaged build includes Python and FFmpeg, so it opens and converts files without a separate install of those tools. Running from source opens the local studio in your browser. Files stay on this device.

Speech-to-text and text-to-speech are on the online Audio Editing Studio.

## Features

- Open audio, or pull the audio track out of a video
- Record from the microphone
- Play the mix
- Trim, cut, copy, paste, and delete a selection
- Join files at the cursor or at the end
- Split, reverse, duplicate, and arrange clips on more than one track
- Change volume, normalize, and fade in or out
- Reduce noise, shorten pauses, change speed, and set loudness
- Apply track EQ and compression
- Add markers and export regions
- Convert to WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, or ALAC

See the [user guide](docs/DESKTOP.md) for the workspace and step-by-step tasks.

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
- A browser, when running the studio from source
- No separate Python or FFmpeg install for a packaged desktop build
- A microphone, when recording

## Run from source

```bash
git clone https://github.com/raugen-ai/raugen-audio-editing.git
cd raugen-audio-editing
make run
```

`make run` creates `.venv` if needed, installs the package, and opens the studio at [http://127.0.0.1:8774/](http://127.0.0.1:8774/). Use `make run ARGS=--no-browser` on a headless host, or `make run PORT=8874` for another port. `make test` runs the test suite. `make package` builds the desktop package for the current system.

On Windows without Make:

```powershell
git clone https://github.com/raugen-ai/raugen-audio-editing.git
cd raugen-audio-editing
py -3 -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\python.exe -m raugen_audio_editing
```

## Use from Python

Install the package in the environment that will import it:

```bash
pip install git+https://github.com/raugen-ai/raugen-audio-editing.git
```

The import name is `raugen_audio_editing`. Importing the library does not start the studio.

```python
from raugen_audio_editing import Engine

audio = Engine.from_path("clip.wav")
audio.set_selection(0.5, 1.5)
audio.trim()
audio.export_audio("trimmed.mp3", "mp3")
```

The [library guide](docs/LIBRARY.md) lists the engine and every public function, including trim, mix, and export.

## Build a desktop package

The [packaging guide](packaging/README.md) builds `raugen-audio-editing.exe`, `raugen-audio-editing-linux`, and the two Mac disk images. Each package includes the studio, Python, and FFmpeg.

## Documentation

- [Documentation index](docs/README.md) — all raugen-audio-editing documents
- [User guide](docs/DESKTOP.md) — workspace, editing, effects, and export
- [Python library](docs/LIBRARY.md) — install, examples, and the public API
- [Screenshots](docs/ui/README.md) — sample view of the studio
- [Packaging](packaging/README.md) — build the Windows, macOS, and Linux packages

## License

Apache-2.0. See [LICENSE](LICENSE).
