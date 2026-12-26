# raugen-audio-editing user guide

This guide describes the raugen-audio-editing workspace and the tasks you can complete in the studio.

![raugen-audio-editing with a waveform, a selected region, and the Edit panel](ui/studio.png)

## Workspace

Start the studio from the repository root. On Windows, double-click `run.bat` or run `py -3 run.py`. On macOS, double-click `run.command` or run `python3 run.py`. On Linux, run `make run` or `python3 run.py`. It opens at [http://127.0.0.1:8774/](http://127.0.0.1:8774/).

The workspace has three areas:

| Area | Purpose |
| --- | --- |
| Toolbar | Open, insert, add at end, record, play, undo, redo, trim, cut, copy, paste, delete, split, marker, convert, and export |
| Waveform | The mix, the cursor, the selection, and markers |
| Inspector | Edit, Export, and Markers |

The studio opens in dark mode. Use **Light** or **Dark** in the header to switch, and the choice stays on this device.

The status bar shows the file name, length, sample rate, channels, and the selection length.

## Open a file

1. Click **Open**, or drop a file on the waveform.
2. A video file opens as its audio track.
3. **Insert** places another file at the cursor.
4. **Add at end** joins a file after the current mix.

**Record** starts a recording from the microphone. Choose **Stop** to finish. The recording is added to the project.

## Select and edit

Drag on the waveform to select a part. Click to move the cursor.

- **Trim** keeps only the selection.
- **Delete** removes the selection and closes the gap.
- **Cut**, **Copy**, and **Paste** move a selection. Paste inserts at the cursor.

**Undo** and **Redo** are on the toolbar.

## Clips and tracks

- **Split** cuts the clip at the cursor.
- **Clip selection** makes the selected part its own clip.
- **Duplicate clip** places a copy after the clip.
- **Reverse clip** plays the clip backwards.
- The Edit panel can change clip volume and insert silence at the cursor.

**Add track** adds a track. Mute, solo, and remove are on the Edit panel. Overlapping clips on different tracks play together.

## Volume, fades, and cleanup

On the Edit panel:

- Volume, Fade in, and Fade out change the whole mix.
- **Normalize** sets the loudest peak to −1 dB.
- **Reset** restores volume and fades.
- **Reduce noise**, **Shorten pauses**, **Speed 1.1x**, and **Set loudness** change the selected clip.
- Track EQ presets include Flat, Voice, Warm, Bass, Bright, Rumble, and Telephone.
- The compressor presets are Gentle, Voice, Music, and Heavy.

## Markers

- **Marker** adds a marker at the cursor.
- **Region from selection** makes a region from the selection.
- The Markers tab lists markers. Click one to move the cursor there.
- **Export regions** writes each region as its own file.

## Export and convert

1. Open the **Export** tab.
2. Choose WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, or ALAC.
3. Set bitrate, sample rate, and channels when the format uses them. WAV can be 16-bit, 24-bit, or 32-bit.
4. Check **Export selection only** to write just the selected part.
5. Click **Export**.

**Convert file** writes one file in the chosen format and leaves the original unchanged.

Opus is always 48 kHz. ALAC is saved as `.m4a`. Conversion runs on this device.

## Speech tools

Speech-to-text and text-to-speech are on the online [Audio Editing Studio](https://raugen.com/ai-studio/audio-editing-studio).

## Related documents

- [Product overview](../README.md)
- [Screenshots](ui/README.md)
- [Packaging](../packaging/README.md)
- [Python library](LIBRARY.md)
