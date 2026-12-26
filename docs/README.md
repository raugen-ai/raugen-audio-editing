# Raugen Audio Editing documentation

Cut an interview into excerpts, join takes or extract a soundtrack from video. Drag across the waveform to select a passage, listen to the mix and export one file or a ZIP of marked regions.

| Goal | Where to start |
| --- | --- |
| Launch from a checkout | [Installation and development](../README.md#run-locally) |
| Move a project between computers | [Save and reopen a project](DESKTOP.md#save-and-reopen-a-project) |
| Layer recordings and set gain or pan | [Balance the tracks](DESKTOP.md#balance-the-tracks) |
| Integrate project bytes into another application | [Python project example](LIBRARY.md#exchange-editable-projects) |
| Export a passage without trimming the recording | [Studio guide](DESKTOP.md) |
| Find a control in the dark workspace | [Screenshot gallery](ui/README.md) |
| Export a selection and the full mix | [Python examples and API](LIBRARY.md) |
| Distribute a build | [Packaging and local release checks](../packaging/README.md) |

## Before you start

Decoding and conversion use FFmpeg from your PATH or the imageio-ffmpeg dependency. Recording needs a microphone and browser permission. The default local address is [127.0.0.1:8774](http://127.0.0.1:8774/). The packaged interface is included in this repository.

Upload requests can contain up to 400 MB including overhead. Decoded audio can occupy much more memory than the source. Codec availability depends on the FFmpeg build. The local editor has no transcription or speech synthesis tools.

## Where the code lives

[Studio components](../studio/app) render the workspace. The [local server](../raugen_audio_editing/server.py) handles browser requests and calls the [Python engine](../raugen_audio_editing/engine.py). See [tests](../tests) for executable examples of supported behavior.
