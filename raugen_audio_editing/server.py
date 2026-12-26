"""Local HTTP server for the raugen-audio-editing Next.js studio."""

from __future__ import annotations

import json
import mimetypes
import re
import shutil
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from raugen_audio_editing.project_io import SUFFIX
from raugen_audio_editing.engine import (
    BITRATES,
    FORMAT_LABELS,
    SAMPLE_RATES,
    TARGET_FORMATS,
    WAV_BIT_DEPTHS,
    Engine,
    convert_file,
    format_time,
    write_wav,
)
from raugen_audio_editing.model import COMPRESSOR_PRESETS, EQ_PRESETS, StudioError

PRODUCT = "raugen-audio-editing"
DEFAULT_PORT = 8774


def web_directory() -> Path:
    packaged = Path(__file__).resolve().parent / "web"
    if (packaged / "index.html").is_file():
        return packaged
    built = Path(__file__).resolve().parents[1] / "studio" / "out"
    if (built / "index.html").is_file():
        return built
    raise StudioError("The studio UI is missing. Build it with npm run build --prefix studio.")


def _json(data) -> bytes:
    return json.dumps(data).encode("utf-8")


def _parse_multipart(handler: BaseHTTPRequestHandler) -> tuple[dict[str, str], list[tuple[str, bytes]]]:
    content_type = handler.headers.get("Content-Type", "")
    if "boundary=" not in content_type:
        raise StudioError("Expected a file upload.")
    boundary = content_type.split("boundary=", 1)[1].strip().encode("utf-8")
    length = int(handler.headers.get("Content-Length", "0"))
    if length <= 0 or length > 400_000_000:
        raise StudioError("The upload is empty or too large.")
    body = handler.rfile.read(length)
    fields: dict[str, str] = {}
    files: list[tuple[str, bytes]] = []
    for part in body.split(b"--" + boundary):
        if not part or part.startswith(b"--"):
            continue
        header, sep, data = part.partition(b"\r\n\r\n")
        if not sep:
            continue
        data = data.removesuffix(b"\r\n")
        disposition = ""
        for line in header.decode("utf-8", "replace").split("\r\n"):
            if line.lower().startswith("content-disposition:"):
                disposition = line
        name = ""
        filename = ""
        for item in disposition.split(";"):
            item = item.strip()
            if item.startswith("name="):
                name = item.split("=", 1)[1].strip('"')
            elif item.startswith("filename="):
                filename = item.split("=", 1)[1].strip('"')
        if filename:
            files.append((Path(filename).name, data))
        elif name:
            fields[name] = data.decode("utf-8", "replace")
    return fields, files


class StudioApp:
    def __init__(self) -> None:
        self.engine = Engine()
        self.lock = threading.Lock()
        self.folder = Path(tempfile.mkdtemp(prefix="raugen-audio-"))
        self.revision = 0

    def save_upload(self, name: str, data: bytes) -> Path:
        safe = Path(name).name or "audio.bin"
        path = self.folder / safe
        stem, suffix = path.stem, path.suffix
        index = 1
        while path.exists():
            path = self.folder / f"{stem}-{index}{suffix}"
            index += 1
        path.write_bytes(data)
        return path

    def state(self) -> dict:
        project = self.engine.project
        tracks = []
        for track in project.tracks:
            tracks.append(
                {
                    "id": track.id,
                    "name": track.name,
                    "mute": track.mute,
                    "gain_db": track.gain_db,
                    "pan": track.pan,
                    "eq_preset": next((k for k, v in EQ_PRESETS.items() if v == track.eq), "custom"),
                    "compressor_preset": next(
                        (k for k, v in COMPRESSOR_PRESETS.items() if v == track.compressor),
                        "custom" if track.compressor.on else "off",
                    ),
                    "solo": track.solo,
                    "eq": {
                        "low_cut": track.eq.low_cut,
                        "low": track.eq.low,
                        "mid": track.eq.mid,
                        "high": track.eq.high,
                    },
                    "compressor": track.compressor.on,
                    "clips": [
                        {
                            "id": clip.id,
                            "start": clip.start,
                            "end": clip.end,
                            "at": clip.at,
                            "gain_db": clip.gain_db,
                            "reverse": clip.reverse,
                        }
                        for clip in track.clips
                    ],
                }
            )
        selection = None
        if project.selection is not None:
            span = project.selection.normalized()
            selection = {"start": span.start, "end": span.end, "length": span.length}
        clip = project.clip(project.selected_clip)
        return {
            "file_name": project.file_name,
            "has_audio": project.has_audio,
            "duration": project.duration,
            "duration_label": format_time(project.duration),
            "sample_rate": project.sample_rate,
            "channels": project.channels,
            "cursor": project.cursor,
            "selection": selection,
            "selected_clip": project.selected_clip,
            "clip": None
            if clip is None
            else {"id": clip.id, "gain_db": clip.gain_db, "reverse": clip.reverse},
            "can_undo": project.can_undo,
            "can_redo": project.can_redo,
            "effects": {
                "gain_db": project.effects.gain_db,
                "fade_in": project.effects.fade_in,
                "fade_out": project.effects.fade_out,
            },
            "tracks": tracks,
            "markers": [
                {"id": marker.id, "time": marker.time, "name": marker.name, "end": marker.end}
                for marker in project.markers
            ],
            "formats": list(TARGET_FORMATS),
            "format_labels": FORMAT_LABELS,
            "bitrates": {key: list(value) for key, value in BITRATES.items()},
            "sample_rates": list(SAMPLE_RATES),
            "wav_bit_depths": list(WAV_BIT_DEPTHS),
            "eq_presets": list(EQ_PRESETS),
            "compressor_presets": ["off", *COMPRESSOR_PRESETS],
            "revision": self.revision,
        }

    def open_files(self, files: list[tuple[str, bytes]], mode: str = "replace") -> dict:
        if not files:
            raise StudioError("Choose an audio or video file to open.")
        if any(Path(name).suffix.lower() == SUFFIX for name, _ in files):
            if len(files) != 1 or mode != "replace":
                raise StudioError("Open a project on its own in replace mode.")
            self.engine = Engine.from_project(files[0][1])
            self.revision += 1
            return self.state()
        for name, data in files:
            self.engine.open(self.save_upload(name, data), mode if self.engine.project.has_audio else "replace")
            mode = "append" if mode == "replace" else mode
        self.revision += 1
        return self.state()

    def action(self, payload: dict) -> dict:
        op = payload.get("op")
        engine = self.engine
        if op == "close":
            engine.close()
        elif op == "undo":
            engine.undo()
        elif op == "redo":
            engine.redo()
        elif op == "cursor":
            engine.set_cursor(float(payload.get("time") or 0))
        elif op == "selection":
            engine.set_selection(float(payload.get("start") or 0), float(payload.get("end") or 0))
        elif op == "clear_selection":
            engine.clear_selection()
        elif op == "select_all":
            engine.select_all()
        elif op == "select_clip":
            engine.select_clip(payload.get("id"))
        elif op == "move_clip":
            engine.move_clip(payload.get("id"), payload.get("at"), payload.get("track"))
        elif op == "select_at":
            engine.select_at(float(payload.get("time") or 0))
        elif op == "effects":
            engine.set_effects(
                float(payload.get("gain_db") or 0),
                float(payload.get("fade_in") or 0),
                float(payload.get("fade_out") or 0),
            )
        elif op == "reset_effects":
            engine.reset_effects()
        elif op == "clip":
            engine.set_clip(
                None if payload.get("gain_db") is None else float(payload.get("gain_db")),
                None if payload.get("reverse") is None else bool(payload.get("reverse")),
            )
        elif op == "reverse":
            engine.reverse_clip()
        elif op == "eq_preset":
            engine.set_eq_preset(str(payload.get("name") or "flat"))
        elif op == "compressor":
            engine.set_compressor_preset(str(payload.get("name") or "off"))
        elif op == "mute":
            engine.toggle_mute()
        elif op == "solo":
            engine.toggle_solo()
        elif op == "trim":
            engine.trim()
        elif op == "delete":
            engine.delete_selection()
        elif op == "copy":
            engine.copy()
        elif op == "cut":
            engine.cut()
        elif op == "paste":
            engine.paste()
        elif op == "split":
            engine.split()
        elif op == "clip_selection":
            engine.clip_selection()
        elif op == "duplicate_clip":
            engine.duplicate_clip()
        elif op == "delete_clip":
            engine.delete_clip()
        elif op == "silence":
            engine.insert_silence(float(payload.get("seconds") or 1))
        elif op == "select_track":
            engine.select_track(payload.get("id"))
        elif op == "track":
            engine.set_track(name=payload.get("name"), gain_db=payload.get("gain_db"), pan=payload.get("pan"))
        elif op == "rename_marker":
            engine.rename_marker(payload.get("id"), payload.get("name"))
        elif op == "delete_marker":
            engine.delete_marker(payload.get("id"))
        elif op == "marker":
            engine.add_marker(payload.get("name"))
        elif op == "region":
            engine.add_region()
        elif op == "add_track":
            engine.add_track()
        elif op == "remove_track":
            engine.remove_track()
        elif op == "normalize":
            engine.normalize()
        elif op == "effect":
            options = {key: payload[key] for key in payload if key not in {"op", "kind"}}
            engine.apply_clip_effect(str(payload.get("kind") or ""), **options)
        else:
            raise StudioError("Unknown studio action.")
        self.revision += 1
        return self.state()

    def peaks(self, buckets: int) -> list[float]:
        if not self.engine.project.has_audio:
            return [0.0] * max(1, buckets)
        return [float(item) for item in self.engine.peaks(buckets)]

    def mix_wav(self) -> bytes:
        if not self.engine.project.has_audio:
            raise StudioError("Open audio first.")
        path = self.folder / "mix.wav"
        write_wav(path, self.engine.render(), self.engine.project.sample_rate, 16)
        return path.read_bytes()

    def export_file(self, fmt: str, options: dict) -> tuple[Path, str]:
        name = self.engine.project.file_name or "audio"
        suffix = ".m4a" if fmt == "alac" else f".{fmt}"
        path = self.folder / f"{name}{suffix}"
        written = self.engine.export_audio(
            path,
            fmt,
            bitrate=options.get("bitrate"),
            sample_rate=options.get("sample_rate"),
            channels=options.get("channels"),
            bit_depth=int(options.get("bit_depth") or 16),
            selection_only=bool(options.get("selection_only")),
        )
        mime = "audio/wav" if written.suffix == ".wav" else "application/octet-stream"
        return written, mime

    def convert(self, name: str, data: bytes, fmt: str) -> tuple[Path, str]:
        source = self.save_upload(name, data)
        suffix = ".m4a" if fmt == "alac" else f".{fmt}"
        dest = self.folder / f"{source.stem}{suffix}"
        written = convert_file(source, dest, fmt)
        mime = "audio/wav" if written.suffix == ".wav" else "application/octet-stream"
        return written, mime

    def export_regions(self, fmt: str) -> tuple[Path, str]:
        import zipfile

        folder = self.folder / "regions"
        written = self.engine.export_regions(folder, fmt)
        archive = self.folder / "regions.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            for item in written:
                zipped.write(item, item.name)
        return archive, "application/zip"


def make_handler(app: StudioApp, port: int, web: Path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _host_ok(self) -> bool:
            bound = port or self.server.server_port
            addresses = {f"127.0.0.1:{bound}", f"localhost:{bound}"}
            hosts = self.headers.get_all("Host", [])
            return len(hosts) == 1 and hosts[0].lower() in addresses

        def _send(self, status: int, body: bytes, mime: str, filename: str | None = None) -> None:
            # Browsers use byte ranges to seek within the waveform preview.
            preview = mime == "audio/wav" and not filename
            size = len(body)
            match = re.fullmatch(r"bytes=(\d{0,18})-(\d{0,18})", self.headers.get("Range", ""))
            if preview and match and any(match.groups()):
                first, last = match.groups()
                start = int(first) if first else max(0, size - int(last))
                end = min(size - 1, int(last)) if last and first else size - 1
                status = 206 if start <= end else 416
                body = body[start:end + 1]
            self.send_response(status)
            if preview:
                self.send_header("Accept-Ranges", "bytes")
                if status == 206:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                elif status == 416:
                    self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if filename:
                filename = re.sub(r'[^a-zA-Z0-9._ ()-]', '_', filename)
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _error(self, status: int, message: str) -> None:
            self._send(status, _json({"error": message}), "application/json; charset=utf-8")

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            if not self._host_ok():
                return self._error(404, "Not found")
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            query = parse_qs(parsed.query)
            try:
                if path == "/api/app":
                    return self._send(200, _json({"product": PRODUCT, "port": port or self.server.server_port}), "application/json; charset=utf-8")
                if path == "/api/state":
                    with app.lock:
                        return self._send(200, _json(app.state()), "application/json; charset=utf-8")
                if path == "/api/clip-peaks":
                    with app.lock:
                        body = _json({c.id: app.engine.clip_peaks(c.id).round(4).tolist()
                                      for track in app.engine.project.tracks for c in track.clips})
                    return self._send(200, body, "application/json; charset=utf-8")
                if path == "/api/peaks":
                    buckets = int((query.get("buckets") or ["1200"])[0])
                    with app.lock:
                        body = _json({"peaks": app.peaks(buckets)})
                    return self._send(200, body, "application/json; charset=utf-8")
                if path == "/api/project":
                    with app.lock:
                        body = app.engine.to_project()
                        name = app.engine.project.file_name + SUFFIX
                    return self._send(200, body, "application/zip", name)
                if path == "/api/mix.wav":
                    with app.lock:
                        body = app.mix_wav()
                    return self._send(200, body, "audio/wav")
                if path == "/api/export":
                    fmt = (query.get("fmt") or ["wav"])[0]
                    options = {
                        "bitrate": int(query["bitrate"][0]) if query.get("bitrate") else None,
                        "sample_rate": int(query["sample_rate"][0]) if query.get("sample_rate") else None,
                        "channels": int(query["channels"][0]) if query.get("channels") else None,
                        "bit_depth": int((query.get("bit_depth") or ["16"])[0]),
                        "selection_only": (query.get("selection") or ["0"])[0] == "1",
                    }
                    with app.lock:
                        file_path, mime = app.export_file(fmt, options)
                        body = file_path.read_bytes()
                    return self._send(200, body, mime, file_path.name)
                if path == "/api/stems":
                    try:
                        options = {
                            "bit_depth": int(query.get("bit_depth", ["24"])[0]),
                            "selection_only": query.get("selection") == ["1"],
                            "sample_rate": int(query["sample_rate"][0]) if "sample_rate" in query else None,
                            "channels": int(query["channels"][0]) if "channels" in query else None,
                        }
                    except ValueError as exc:
                        raise StudioError("Invalid WAV settings.") from exc
                    with tempfile.SpooledTemporaryFile(max_size=8_000_000) as archive:
                        with app.lock:
                            app.engine.write_stems(archive, **options)
                        self.send_response(200)
                        self.send_header("Content-Type", "application/zip")
                        self.send_header("Content-Length", str(archive.tell()))
                        self.send_header("Content-Disposition", 'attachment; filename="tracks.zip"')
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        if self.command != "HEAD":
                            archive.seek(0)
                            shutil.copyfileobj(archive, self.wfile)
                    return
                if path == "/api/regions":
                    fmt = (query.get("fmt") or ["wav"])[0]
                    with app.lock:
                        file_path, mime = app.export_regions(fmt)
                        body = file_path.read_bytes()
                    return self._send(200, body, mime, file_path.name)
                return self._static(path)
            except (BrokenPipeError, ConnectionResetError):
                # Browsers cancel in-flight playback when the user edits the mix.
                return
            except StudioError as exc:
                return self._error(400, str(exc))
            except Exception as exc:
                return self._error(500, str(exc))

        def do_POST(self):
            if not self._host_ok():
                return self._error(404, "Not found")
            path = unquote(urlparse(self.path).path)
            try:
                if path == "/api/open":
                    fields, files = _parse_multipart(self)
                    with app.lock:
                        state = app.open_files(files, fields.get("mode") or "replace")
                    return self._send(200, _json(state), "application/json; charset=utf-8")
                if path == "/api/action":
                    length = int(self.headers.get("Content-Length", "0"))
                    payload = json.loads(self.rfile.read(length) or b"{}")
                    with app.lock:
                        state = app.action(payload)
                    return self._send(200, _json(state), "application/json; charset=utf-8")
                if path == "/api/convert":
                    fields, files = _parse_multipart(self)
                    if not files:
                        raise StudioError("Choose a file to convert.")
                    with app.lock:
                        file_path, mime = app.convert(files[0][0], files[0][1], fields.get("fmt") or "wav")
                        body = file_path.read_bytes()
                    return self._send(200, body, mime, file_path.name)
                return self._error(404, "Not found")
            except StudioError as exc:
                return self._error(400, str(exc))
            except Exception as exc:
                return self._error(500, str(exc))

        def _static(self, path: str) -> None:
            relative = "index.html" if path in {"", "/"} else path.lstrip("/")
            target = (web / relative).resolve()
            if not str(target).startswith(str(web.resolve())):
                return self._error(404, "Not found")
            if target.is_dir():
                target = target / "index.html"
            if not target.is_file():
                fallback = web / "index.html"
                if fallback.is_file() and not path.startswith("/api/"):
                    target = fallback
                else:
                    return self._error(404, "Not found")
            mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if target.suffix == ".js":
                mime = "text/javascript"
            self._send(200, target.read_bytes(), mime)

    return Handler


def serve(port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    web = web_directory().resolve()
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(StudioApp(), port, web))
