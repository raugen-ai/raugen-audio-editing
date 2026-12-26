# Using Raugen Audio Editing

[Install and launch](../README.md#run-locally) · [Screenshot gallery](ui/README.md) · [Python API](LIBRARY.md)

## Export a passage without trimming the recording

1. Choose **Open** and select an audio file or a video with an audio track.
2. Drag across the waveform. Check the start, end and duration directly below it.
3. Choose **Convert & export**. In the right panel choose **WAV** and enable **Export selection only**.
4. Click **Export WAV** on the toolbar. Play the download and confirm it contains the intended passage. Clear the checkbox before exporting the full mix.

![An audio selection with its time range, playback controls, tracks and effects rack](ui/studio.png)

## Save and reopen a project

Use **Save project** in the header or **File** menu. Ctrl+S on Windows and Linux or ⌘S on macOS downloads a new `.raugen-audio` file. Each save creates a browser download. Check your download history for the latest copy before closing the session. There is no autosave.

Choose **Open** (Ctrl+O or ⌘O) or drop the project on the viewer. Open one project at a time. Confirm replacement if you already have audio open. A failed project validation leaves the current edit intact.

| Saved in the project | Stays in the current session |
| --- | --- |
| Referenced audio, clip positions, splits, reversals, gains and fades | Unused takes and the clipboard |
| Tracks, pan, mute, solo, EQ and compressor settings | Undo and redo history |
| Markers, regions, selected clip, edit cursor and range | Export options and in-progress playback |

The project contains the full decoded audio of each referenced source, including muted tracks and audio outside a split clip. For private recordings, share the rendered excerpt. Keep the original media separately if you need its metadata, video or original encoding.

The archive and the mix as uncompressed 32-bit float samples each have a 399 MB limit. Stereo at 44.1 kHz takes about 21 MB per minute per source. Splitting or duplicating a clip reuses its audio. Importing a second recording adds its own samples. The project format supports up to 256 tracks and a 4 MB timeline description.

## Navigate the workspace

Use **File** for opening and exporting work, **Edit** for changes and **View** for panel visibility and full screen. **Help** opens the studio information. Press **Escape** to dismiss an open menu.

The tabs above the toolbar group commands by task. Use **View → Hide side panels** for more space and **View → Show side panels** to restore them. The studio starts in dark mode. The theme button in the header switches between light and dark and remembers your choice when browser storage is available.

The left panel shows tracks, clip counts and session information. The transport below the waveform controls playback and recording. The status bar shows the session file, duration, sample rate and channel count. Check the export settings separately when delivering a different rate or channel layout.

## Record and assemble takes

**Import track** or **File → Open as new track** layers a recording from the beginning of the session. The first file determines the sample rate and channel count. Start with stereo if you plan to pan. Later imports are converted to that layout.

**Open** replaces the session. **Append** joins a file to the end. To insert a take between existing passages, click the waveform to position the cursor, then choose **Insert**.

Use the microphone button below the waveform, allow access and speak. Click it again to stop. A recording starts a new session when empty and appends to existing audio otherwise. If recording fails, check the site’s microphone permission and the input selected by your operating system.

## Balance the tracks

Select a row in **Tracks** or choose **Active track** in the inspector on small screens. The waveform shows the combined mix. When clips overlap, click within the selected track’s clip to target it.

Enter a track name and gain in dB. Press **Enter** or leave the field to apply, or press **Escape** to cancel. In a stereo session, −1 pans fully left, 0 centers the track and 1 pans fully right. Try **warm** EQ and **voice** compression on dialogue. Switch to **flat** and **off** to hear the original settings. **Mute** skips a track and **Solo** plays just the soloed tracks. Muted tracks remain silent even while soloed.

## Edit a passage

Click to move the playhead or drag to create a range. **Play** and **Pause** audition the mix. On **Edit & effects**, use **Trim** to keep only the selection, **Delete** to remove it, or **Cut**, **Copy** and **Paste** to move material. Use **Split** at a clip boundary you want to create.

**Save before combining edits.** Trim, Delete, Cut and Paste render the mix into a single track and clear markers. Use **Undo** immediately to recover the previous arrangement. Use selection export when you want to keep the tracks editable.

In the **Effects rack**, adjust gain and fades or choose **Normalize**. Select a clip for clip volume, duplication or reversal. Listen before and after using **Reduce noise**, **Shorten pauses**, **Speed 1.1x**, EQ or compression. Use **Undo** if a change clips a word or alters a pause you wanted to keep.

## Deliver separate regions

1. Set the output format under **Convert & export**.
2. Drag across the first passage. Under **Markers & regions**, click **Selection to region**. The inspector also offers **Region from selection**.
3. Rename each region in the inspector. Press **Enter** to apply. Click its time range to jump to the start or use the trash icon to remove the region. **Undo** restores it.
4. Click **Export regions** and unpack the ZIP. A marker created with **Add marker** has only a start time and is excluded from the archive.

![Named marker and region beside the selection](ui/markers.png)

## Deliver aligned tracks

1. In **Convert & export**, set the format to **WAV**. Pick the sample rate, channels and bit depth. Choose 24 bits for a handoff to another editor.
2. To export a passage, drag across the waveform and enable **Export selection only**. Clear the checkbox to use the full timeline.
3. Choose **Export tracks · ZIP**. Unpack the numbered files and line them up at the same time in the destination project.

Each WAV includes the clip edits, track gain, pan, EQ and compression. The editor leaves out master gain and master fades. The files share the same duration, including silence before or after clips. Empty tracks are skipped.

**Muted and soloed tracks** are exported independently, regardless of what you heard during playback. Review the contents before sharing. Choose **Export WAV** to share just the audible mix.

## Choose encoding settings

Use the header for quick WAV, MP3 or FLAC downloads. The **Convert & export** panel includes sample rate, channel layout, bitrate for supported encoders and bit depth for WAV. WAV or FLAC works well as a master. MP3 is useful for a smaller listening copy.

**Convert file** asks for a source and transcodes that file. Use the toolbar’s **Export** command for your edits. The downloaded mix contains rendered audio. Save a separate project to preserve the current edit.

## Files and limits

| Source or destination | Formats |
| --- | --- |
| Audio input | MP3, WAV, OGG, OGA, M4A, AAC, FLAC, Opus, WMA, WebM, AIF, AIFF, CAF |
| Video input, audio stream only | MP4, M4V, MOV, MKV, WebM, AVI, WMV, FLV |
| Audio output | WAV, MP3, FLAC, AAC, M4A, OGG, Opus, WMA, ALAC in M4A |

Upload requests can contain up to 400 MB including overhead. Decoded audio can occupy much more memory than the source. Codec availability depends on the FFmpeg build. The local editor has no transcription or speech synthesis tools.

## Running a local session

Start `python3 run.py` from the checkout and leave the terminal open. If the browser does not appear, open [127.0.0.1:8774](http://127.0.0.1:8774/). To avoid a port conflict, start `python3 run.py --no-browser --port 8874` and visit [the alternate address](http://127.0.0.1:8874/). On Windows use `py -3` in place of `python3`.

Tabs connected to one server share its working session. Use separate processes on different ports for independent projects. The server can write temporary copies to disk. Do not rely on closing a tab to remove them. Look in your browser’s download history for exports. Save your work before stopping the server with **Ctrl+C**.

## Arrange clips on the timeline

1. Open a recording and add another track. The master waveform shows the mix. Each clip shows its own gain, fades and playback direction before track effects.
2. Click a clip to select it and seek to its start. Drag left or right to change its start time, or onto another lane to switch tracks. A clip can extend the timeline. Overlapping clips play together and appear in separate rows.
3. With a clip focused, use Left or Right to nudge it by 10 ms. Hold Shift for 100 ms. Undo restores the previous placement. Save the project to preserve the editable layout.

![Arrange clips on the timeline](ui/timeline.png)
