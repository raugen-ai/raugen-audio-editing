# Package Raugen Audio Editing

The desktop build bundles the [studio interface](../raugen_audio_editing/web) with Python and FFmpeg. Windows and Linux use PyInstaller. The macOS app includes a private CPython runtime. End users need a browser but do not need a separate Python installation.

## Prepare the checkout

Use Python 3.11 or later. On Linux and macOS, `make test` creates the local environment and runs the regression suite. On Windows use the [Python development commands](../README.md#develop-and-test).

If you changed [studio/app](../studio/app) or the bundled files are missing, rebuild with Node.js 22.13 or later before packaging. Run these commands from the repository root.

```bash
npm ci --prefix studio
npm run typecheck --prefix studio
npm run build --prefix studio
```

Open `python3 run.py` and check that the new toolbar and status bar appear. Decoding and conversion use FFmpeg from your PATH or the imageio-ffmpeg dependency. Recording needs a microphone and browser permission.

## Build a target

| Target | Command from the repository root |
| --- | --- |
| Linux | `make package` |
| Windows in PowerShell | `.\packaging\build_windows.ps1` |
| Windows from Linux with Docker | `bash packaging/build_windows_docker.sh` |
| macOS disk images | `bash packaging/build_macos.sh` |

`make package` installs the packaging extra before invoking [build.py](build.py). Collect the finished artifacts from `dist/release/`. The two Mac images require macOS 15 or later. Each includes `raugen-audio-editing.app` and a shortcut to Applications.

| System | Package |
| --- | --- |
| Windows | `raugen-audio-editing.exe` |
| Linux | `raugen-audio-editing-linux` |
| Apple Silicon Mac | `raugen-audio-editing-macos-arm64.dmg` |
| Intel Mac | `raugen-audio-editing-macos-x86_64.dmg` |

## Verify a release

1. On Windows and Linux the build checks the unpacked artifact for the builder’s home and checkout paths. To repeat the Linux check, run `.venv/bin/python packaging/build_privacy.py dist/release/raugen-audio-editing-linux`.
2. Launch the artifact on its target system. On Linux run `chmod +x dist/release/raugen-audio-editing-linux` followed by `./dist/release/raugen-audio-editing-linux`.
3. Follow [Export a passage without trimming the recording](../docs/DESKTOP.md) with a disposable input. Check that the downloaded file opens correctly. Switch themes and restore the side panels from **View**.
4. Import a second track and change the EQ. Save a project, restart the packaged studio and reopen the download. Confirm both tracks, the selected EQ and the cursor, then play the mix.
5. Verify that the [screenshots](../docs/ui/README.md) match the packaged interface. Building locally does not publish a release.
