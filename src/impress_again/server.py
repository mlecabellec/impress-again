"""Local HTTP preview server with optional live-reload watch mode."""

from __future__ import annotations

import functools
import http.server
import json
import socketserver
import threading
import time
from pathlib import Path
from typing import Callable

_LIVE_RELOAD_SNIPPET = """
<script>
(function () {
  var lastVer = null;
  function poll() {
    fetch("/__ia_live_reload_version", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (lastVer !== null && data.version !== lastVer) {
          window.location.reload();
          return;
        }
        lastVer = data.version;
      })
      .catch(function () {});
  }
  setInterval(poll, 800);
  poll();
})();
</script>
"""


class _WasmHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".wasm": "application/wasm",
        ".svg": "image/svg+xml",
        ".dae": "model/vnd.collada+xml",
        ".js": "application/javascript",
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".ogv": "video/ogg",
    }


def _snapshot_tree(presentation_dir: Path) -> dict[str, tuple[int, int]]:
    """Capture (mtime_ns, size) for watched files under presentation_dir."""
    snap: dict[str, tuple[int, int]] = {}
    watch_paths: list[Path] = [presentation_dir / "presentation.yaml"]
    for sub in ("dots", "slides", "templates"):
        sub_dir = presentation_dir / sub
        if sub_dir.is_dir():
            watch_paths.extend(p for p in sub_dir.rglob("*") if p.is_file())
    for p in watch_paths:
        try:
            st = p.stat()
            snap[str(p)] = (st.st_mtime_ns, st.st_size)
        except OSError:
            continue
    return snap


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


def serve_with_watch(
    presentation_dir: Path,
    output_dir: Path,
    build_fn: Callable[[], None],
    *,
    host: str = "127.0.0.1",
    port: int = 8080,
    poll_interval: float = 0.6,
) -> None:
    """Build, watch `presentation_dir` for changes, auto-rebuild, and live-reload browsers."""
    presentation_dir = presentation_dir.resolve()
    output_dir = output_dir.resolve()

    state = {"version": 1}
    stop_event = threading.Event()

    build_fn()

    def _watcher() -> None:
        last_snap = _snapshot_tree(presentation_dir)
        while not stop_event.is_set():
            time.sleep(poll_interval)
            cur_snap = _snapshot_tree(presentation_dir)
            if cur_snap != last_snap:
                last_snap = cur_snap
                print(f"[watch] Change detected in {presentation_dir.name} — rebuilding…")
                try:
                    build_fn()
                    state["version"] += 1
                    print(f"[watch] Rebuild complete (v{state['version']}).")
                except Exception as exc:
                    print(f"[watch] Rebuild failed: {exc}")

    class _LiveReloadHandler(_WasmHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.split("?")[0] == "/__ia_live_reload_version":
                payload = json.dumps({"version": state["version"]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            if self.path.split("?")[0] in {"/", "/index.html"}:
                index_path = output_dir / "index.html"
                if index_path.is_file():
                    html_text = index_path.read_text(encoding="utf-8")
                    if "</body>" in html_text:
                        html_text = html_text.replace("</body>", _LIVE_RELOAD_SNIPPET + "</body>", 1)
                    else:
                        html_text += _LIVE_RELOAD_SNIPPET
                    data = html_text.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

            super().do_GET()

    watch_thread = threading.Thread(target=_watcher, daemon=True)
    watch_thread.start()

    handler = functools.partial(_LiveReloadHandler, directory=str(output_dir))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((host, port), handler) as httpd:
        print(
            f"Watching {presentation_dir} -> serving {output_dir} "
            f"at http://{host}:{port}/ (Ctrl+C to stop)"
        )
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            stop_event.set()
            print("\nWatch server stopped.")
