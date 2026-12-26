# Raugen Audio Editing

**A local multitrack waveform editor with a Python engine and a Next.js studio.**

Mix dialogue with a second recording, mark the passages you want to share and return to the edit later. The browser studio and Python scripts open the same `.raugen-audio` projects. The engine runs on your computer and handles decoding, effects and export.

[Studio guide](docs/DESKTOP.md) · [Python API](docs/LIBRARY.md) · [Screenshots](docs/ui/README.md) · [Build a desktop package](packaging/README.md)

![An audio selection with its time range, playback controls, tracks and effects rack](docs/ui/studio.png)

## Make an editable mix

1. **Open** a recording. Choose **Import track** to layer another file from time zero, or **Append** to play the files in sequence.
2. Select a track on the left. Name it in the **Effects rack**, adjust gain and stereo pan, then audition EQ and compression. Use **Solo** to check one track.
3. Click the waveform and choose **Split**. Drag across an excerpt and choose **Markers & regions → Selection to region**. Give it a name in the inspector.
4. Choose **Save project** (Ctrl+S or ⌘S). Open the downloaded `.raugen-audio` file on another machine running the studio to resume the edit.

**Before sharing** a project, remember that it includes entire referenced recordings, even parts outside the audible clips. To share only a passage, export that selection as audio.

## Export a passage without trimming the recording

1. Choose **Open** and select an audio file or a video with an audio track.
2. Drag across the waveform. Check the start, end and duration directly below it.
3. Choose **Convert & export**. In the right panel choose **WAV** and enable **Export selection only**.
4. Click **Export WAV** on the toolbar. Play the download and confirm it contains the intended passage. Clear the checkbox before exporting the full mix.

## Send tracks to another editor

In **Convert & export**, select **WAV** and choose a sample rate, channel layout and bit depth. Enable **Export selection only** to limit every track to the same excerpt. **Export tracks · ZIP** includes all tracks with clips, even muted ones. Unpack the WAVs and place them at the same starting position.

## Arrange clips on the timeline

Each track has its own waveform lane below the master mix. Drag a clip in time or onto another track. Use the arrow keys for precise timing and Undo to compare the edit.

## Run locally

Use [Python 3.11 or later](https://www.python.org/downloads/), Git and a current browser on Windows, macOS or Linux. Decoding and conversion use FFmpeg from your PATH or the imageio-ffmpeg dependency. Recording needs a microphone and browser permission.

```bash
git clone https://github.com/raugen-ai/raugen-audio-editing.git
cd raugen-audio-editing
python3 run.py
```

On Windows, use `py -3 run.py` for the last command or double-click `run.bat`. On macOS you can also open `run.command`.

The launcher creates `.venv` and installs missing dependencies on first use. Allow network access for setup. It opens [127.0.0.1:8774](http://127.0.0.1:8774/) and serves the bundled interface from your computer. Keep the terminal open while you work. Save a project or export your audio before stopping the server with **Ctrl+C**.

## Files and formats

| Source or destination | Formats |
| --- | --- |
| Editable project | `.raugen-audio` with embedded 32-bit float audio |
| Audio input | MP3, WAV, OGG, OGA, M4A, AAC, FLAC, Opus, WMA, WebM, AIF, AIFF, CAF |
| Video input, audio stream only | MP4, M4V, MOV, MKV, WebM, AVI, WMV, FLV |
| Audio output | WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, ALAC in M4A |

Upload requests can contain up to 400 MB including overhead. Decoded audio can occupy much more memory than the source. Codec availability depends on the FFmpeg build. Projects have a 399 MB limit. See [project contents and limits](docs/DESKTOP.md#save-and-reopen-a-project) before editing long recordings.

## Use the Python library

Install the [Python library](docs/LIBRARY.md) and start with a `clip.wav` at least two seconds long. This script writes an editable project and a one-second listening copy.

```python
from raugen_audio_editing import Engine

audio = Engine.from_path("clip.wav")
audio.set_selection(0.5, 1.5)
region = audio.add_region()
audio.rename_marker(region.id, "Opening")
path = audio.export_project("interview.raugen-audio")

restored = Engine.from_path(path)
restored.export_audio("excerpt.wav", "wav", selection_only=True)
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

To verify the bundled interface, activate the Python environment, then run `npm exec --prefix studio -- playwright install chromium` and `npm run test:browser --prefix studio`. The [browser test](studio/scripts/browser.cjs) creates temporary audio, edits two tracks, saves and reopens a session, and checks the mix and downloads. Set `CHROMIUM_PATH` to use a local Chromium executable.

For live editing, keep `python3 run.py --no-browser` running and start `npm run dev --prefix studio` in a second terminal. The [development server](http://127.0.0.1:3014/) forwards API calls to port 8774. The production build replaces [raugen_audio_editing/web](raugen_audio_editing/web) with the static interface. Test that build through `run.py` and commit the generated assets with the source changes.

[All documentation](docs/README.md) · [Apache 2.0 license](LICENSE) · Online studio · [Audio Editing Studio](https://raugen.com/ai-studio/audio-editing-studio)
