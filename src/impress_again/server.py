"""Simple local HTTP preview server for built presentations."""

from __future__ import annotations

import functools
import http.server
import socketserver
from pathlib import Path


class _WasmHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".wasm": "application/wasm",
        ".svg": "image/svg+xml",
        ".dae": "model/vnd.collada+xml",
        ".js": "application/javascript",
    }


def serve_directory(directory: Path, host: str = "127.0.0.1", port: int = 8080) -> None:
    """Serve `directory` over HTTP until interrupted."""
    target = directory.resolve()
    if not target.is_dir():
        raise FileNotFoundError(f"Directory does not exist: {target}")

    handler = functools.partial(_WasmHTTPRequestHandler, directory=str(target))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((host, port), handler) as httpd:
        print(f"Serving {target} at http://{host}:{port}/ (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")
