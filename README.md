# Raugen Audio Editing

**Edit recordings on a waveform and export the full mix or individual excerpts.**

Cut an interview into excerpts, join takes or extract a soundtrack from video. Drag across the waveform to select a passage, listen to the mix and export one file or a ZIP of marked regions.

[Studio guide](docs/DESKTOP.md) · [Python API](docs/LIBRARY.md) · [Screenshots](docs/ui/README.md) · [Build a desktop package](packaging/README.md)

![An audio selection with its time range, playback controls, tracks and effects rack](docs/ui/studio.png)

## Export a passage without trimming the recording

1. Choose **Open** and select an audio file or a video with an audio track.
2. Drag across the waveform. Check the start, end and duration directly below it.
3. Choose **Convert & export**. In the right panel choose **WAV** and enable **Export selection only**.
4. Click **Export WAV** on the toolbar. Play the download and confirm it contains the intended passage. Clear the checkbox before exporting the full mix.

## Run locally

Use [Python 3.11 or later](https://www.python.org/downloads/), Git and a current browser on Windows, macOS or Linux. Decoding and conversion use FFmpeg from your PATH or the imageio-ffmpeg dependency. Recording needs a microphone and browser permission.

```bash
git clone https://github.com/raugen-ai/raugen-audio-editing.git
cd raugen-audio-editing
python3 run.py
```

On Windows, use `py -3 run.py` for the last command or double-click `run.bat`. On macOS you can also open `run.command`.

The launcher creates `.venv` and installs missing dependencies on first use. Allow network access for setup. It opens [127.0.0.1:8774](http://127.0.0.1:8774/) and serves the bundled interface from your computer. Keep the terminal open while you work. Export your files before stopping the server with **Ctrl+C**.

## Files and formats

| Source or destination | Formats |
| --- | --- |
| Audio input | MP3, WAV, OGG, OGA, M4A, AAC, FLAC, Opus, WMA, WebM, AIF, AIFF, CAF |
| Video input, audio stream only | MP4, M4V, MOV, MKV, WebM, AVI, WMV, FLV |
| Audio output | WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, ALAC in M4A |

Upload requests can contain up to 400 MB including overhead. Decoded audio can occupy much more memory than the source. Codec availability depends on the FFmpeg build. The local editor has no transcription or speech synthesis tools.

## Use the Python library

Keep the second from 0.5 to 1.5 seconds in a copy of `clip.wav`. Use an input at least two seconds long.

```python
from raugen_audio_editing import Engine

audio = Engine.from_path("clip.wav")
audio.set_selection(0.5, 1.5)
audio.trim()
audio.export_audio("excerpt.wav", "wav")
```

See the [library guide](docs/LIBRARY.md) for installation, additional examples and the API reference.

## Develop and test

From the repository root, run `make test` on macOS or Linux. With an activated Python environment on any platform, use the following commands.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

The [React interface](studio/app) runs on Next.js. To work on it, install Node.js 22.13 or later and use npm from the repository root.

```bash
npm ci --prefix studio
npm run typecheck --prefix studio
npm run build --prefix studio
```

For live editing, keep `python3 run.py --no-browser` running and start `npm run dev --prefix studio` in a second terminal. The [development server](http://127.0.0.1:3014/) forwards API calls to port 8774. The production build replaces [raugen_audio_editing/web](raugen_audio_editing/web) with the static interface. Test that build through `run.py` and commit the generated assets with the source changes.

[All documentation](docs/README.md) · [Apache 2.0 license](LICENSE) · Online studio · [Audio Editing Studio](https://raugen.com/ai-studio/audio-editing-studio)
