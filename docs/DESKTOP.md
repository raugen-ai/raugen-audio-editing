# Using Raugen Audio Editing

[Install and launch](../README.md#run-locally) · [Screenshot gallery](ui/README.md) · [Python API](LIBRARY.md)

## Export a passage without trimming the recording

1. Choose **Open** and select an audio file or a video with an audio track.
2. Drag across the waveform. Check the start, end and duration directly below it.
3. Choose **Convert & export**. In the right panel choose **WAV** and enable **Export selection only**.
4. Click **Export WAV** on the toolbar. Play the download and confirm it contains the intended passage. Clear the checkbox before exporting the full mix.

![An audio selection with its time range, playback controls, tracks and effects rack](ui/studio.png)

## Navigate the workspace

Use **File** for opening and exporting work, **Edit** for changes and **View** for panel visibility and full screen. **Help** opens the studio information. Press **Escape** to dismiss an open menu.

The tabs above the toolbar group commands by task. Use **View → Hide side panels** for more space and **View → Show side panels** to restore them. The studio starts in dark mode. The theme button in the header switches between light and dark and remembers your choice when browser storage is available.

The left panel shows tracks, clip counts and session information. The transport below the waveform controls playback and recording. The status bar shows the session file, duration, sample rate and channel count. Check the export settings separately when delivering a different rate or channel layout.

## Record and assemble takes

**Open** replaces the session. **Append** joins a file to the end. To insert a take between existing passages, click the waveform to position the cursor, then choose **Insert**.

Use the microphone button below the waveform, allow access and speak. Click it again to stop. A recording starts a new session when empty and appends to existing audio otherwise. If recording fails, check the site’s microphone permission and the input selected by your operating system.

## Edit a passage

Click to move the playhead or drag to create a range. **Play** and **Pause** audition the mix. On **Edit & effects**, use **Trim** to keep only the selection, **Delete** to remove it, or **Cut**, **Copy** and **Paste** to move material. Use **Split** at a clip boundary you want to create.

In the **Effects rack**, adjust gain and fades or choose **Normalize**. Select a clip for clip volume, duplication or reversal. Listen before and after using **Reduce noise**, **Shorten pauses**, **Speed 1.1x**, EQ or compression. Use **Undo** if a change clips a word or alters a pause you wanted to keep.

## Deliver separate regions

1. Set the output format under **Convert & export**.
2. Drag across the first passage. Under **Markers & regions**, click **Selection to region**. The inspector also offers **Region from selection**.
3. Repeat for each excerpt. Click an entry to jump to its start.
4. Click **Export regions** and unpack the ZIP. A marker created with **Add marker** has only a start time and is excluded from the archive.

## Choose encoding settings

Use the header for quick WAV, MP3 or FLAC downloads. The **Convert & export** panel includes sample rate, channel layout, bitrate for supported encoders and bit depth for WAV. WAV or FLAC works well as a master. MP3 is useful for a smaller listening copy.

**Convert file** asks for a source and transcodes that file. Use the toolbar’s **Export** command for your edits. The downloaded mix contains rendered audio. Keep the original takes if you may need to reconstruct the project.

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
