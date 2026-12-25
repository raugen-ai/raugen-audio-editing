# raugen-audio-editing user guide

This guide describes the raugen-audio-editing workspace and the tasks you can complete in the studio.

![raugen-audio-editing with a waveform, a selected region, and the Edit panel](ui/studio.png)

## Workspace

The window has four areas:

| Area | Purpose |
| --- | --- |
| Menu bar | File, Edit, Clip, Markers, Track, Effects, Convert, View, and Help |
| Toolbar | Open, record, play, trim, cut, zoom, and export |
| Waveform | The mix, the cursor, the selection, and markers |
| Properties | Edit, Export, and Markers |

The status bar shows the file name, length, sample rate, channels, and the selection length.

## Open a file

1. Choose **File → Open audio or video…**, click **Open**, or drop a file on the window.
2. A video file opens as its audio track.
3. **File → Insert audio at cursor…** places another file at the cursor.
4. **File → Add audio at end…** joins a file after the current mix.
5. **Track → Add audio as a new track…** puts the file on a new track.

**File → Record from microphone** starts a recording. Choose Record again to stop. The recording is added to the project.

## Select and edit

Drag on the waveform to select a part. Click to move the cursor.

- **Trim** keeps only the selection.
- **Delete** removes the selection and closes the gap.
- **Cut**, **Copy**, and **Paste** move a selection. Paste inserts at the cursor.
- **T** trims to the selection. **Delete** removes it.

Undo and redo are on the toolbar and in **Edit**.

## Clips and tracks

Click a clip on the waveform to select it.

- **Split** cuts the clip at the cursor.
- **Clip → Clip from selection** makes the selected part its own clip.
- **Clip → Duplicate clip** places a copy after the clip.
- **Clip → Reverse clip** plays the clip backwards.
- The Edit panel can change clip volume, reverse the clip, and insert silence at the cursor.

**Track → Add empty track** adds a track. Mute, solo, and remove are on the Track menu. Overlapping clips on different tracks play together.

## Volume, fades, and cleanup

On the Edit panel:

- Volume, Fade in, and Fade out change the whole mix.
- **Normalize** sets the loudest peak to −1 dB.
- **Reset** restores volume and fades.
- **Reduce noise**, **Shorten pauses**, **Apply speed and pitch**, and **Set loudness** change the selected clip.
- Track EQ presets include Flat, Voice, Warm, Bass, Bright, Rumble, and Telephone.
- The compressor presets are Gentle, Voice, Music, and Heavy.

## Markers

- **M** adds a marker at the cursor.
- **R** makes a region from the selection.
- The Markers tab lists markers. Click one to move the cursor there.
- **Export regions** writes each region as its own file.

## Export and convert

1. Open the **Export** tab, or choose a format in **Convert**.
2. Choose WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, or ALAC.
3. Set bitrate, sample rate, and channels when the format uses them. WAV can be 16-bit, 24-bit, or 32-bit.
4. Check **Export selection only** to write just the selected part.
5. Click **Export WAV**, or **File → Export**.

Opus is always 48 kHz. ALAC is saved as `.m4a`. Conversion runs on this device.

## Shortcuts

| Keys | Action |
| --- | --- |
| Ctrl+O | Open audio or video |
| Ctrl+S | Export |
| Space | Play or pause |
| Ctrl+Z | Undo |
| Ctrl+Shift+Z | Redo |
| Ctrl+X | Cut |
| Ctrl+C | Copy |
| Ctrl+V | Paste |
| T | Trim to selection |
| Delete | Delete selection |
| S | Split at cursor |
| M | Add marker |
| R | Region from selection |
| Ctrl+0 | Fit to window |
| Ctrl+= | Zoom in |
| Ctrl+- | Zoom out |

## Speech tools

Speech-to-text and text-to-speech are on the online [Audio Editing Studio](https://raugen.com/ai-studio/audio-editing-studio). **Help → Online Audio Editing Studio** opens that page.

## Related documents

- [Product overview](../README.md)
- [Screenshots](ui/README.md)
- [Packaging](../packaging/README.md)
- [Python library](LIBRARY.md)
