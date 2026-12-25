"""Start the local raugen-audio-editing studio in the browser."""

from __future__ import annotations

import argparse
import webbrowser

from raugen_audio_editing.server import DEFAULT_PORT, serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Open the raugen-audio-editing studio.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port from 1024 through 65535")
    server = serve(args.port)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"raugen-audio-editing\n{url}", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
    return 0
