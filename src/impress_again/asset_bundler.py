"""Asset resolution, copying, and single-file inline/base64 bundling."""

from __future__ import annotations

import base64
import hashlib
import mimetypes
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from impress_again.resources import get_vendor_dir

mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("video/mp4", ".mp4")
mimetypes.add_type("video/webm", ".webm")
mimetypes.add_type("video/ogg", ".ogv")
mimetypes.add_type("video/quicktime", ".mov")
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("model/vnd.collada+xml", ".dae")

VIDEO_EXTENSIONS = frozenset({".mp4", ".webm", ".ogv", ".ogg", ".mov"})


def safe_inline_js(js_source: str) -> str:
    """Escape `</script` sequences so arbitrary JS bundles can be inlined safely."""
    return js_source.replace("</script", "<\\/script").replace("</Script", "<\\/Script")


@dataclass
class FeatureUsage:
    d3: bool = False
    d3_cloud: bool = False
    mermaid: bool = False
    graphviz: bool = False
    three: bool = False
    pako: bool = False
    katex: bool = False
    pygments: bool = False
    video: bool = False


@dataclass
class AssetBundler:
    """Manages media and vendored library assets for multi-file or single-file output."""

    slides_dir: Path
    output_dir: Path
    single_file: bool
    use_wasm: bool
    embed_videos: bool = False
    features: FeatureUsage = field(default_factory=FeatureUsage)
    _copied_media: dict[Path, str] = field(default_factory=dict)

    def resolve_slide_file(self, ref: str, base_file: Path | None = None) -> Path | None:
        """Resolve a relative media/data path against `base_file` or `slides_dir`."""
        cleaned = ref.strip()
        if not cleaned or cleaned.startswith(("http://", "https://", "data:", "mailto:", "#")):
            return None
        candidates: list[Path] = []
        if base_file is not None:
            candidates.append((base_file.parent / cleaned).resolve())
        candidates.append((self.slides_dir / cleaned).resolve())
        candidates.append((self.slides_dir.parent / cleaned).resolve())
        for cand in candidates:
            if cand.is_file():
                return cand
        return None

    def bundle_media_url(
        self, ref: str, base_file: Path | None = None, *, force_inline: bool | None = None
    ) -> str:
        """Return either a base64 data URI (single-file) or relative `assets/media/...` URL.

        Video files remain external in `assets/media/` even in `single_file` mode unless
        `embed_videos=True` (or `force_inline=True`), keeping single-file HTML decks light
        and portable alongside their video assets.
        """
        resolved = self.resolve_slide_file(ref, base_file)
        if resolved is None:
            return ref

        mime, _ = mimetypes.guess_type(resolved.name)
        mime = mime or "application/octet-stream"
        is_video = resolved.suffix.lower() in VIDEO_EXTENSIONS

        should_inline = self.single_file and (not is_video or self.embed_videos)
        if force_inline is not None:
            should_inline = force_inline

        if should_inline:
            encoded = base64.b64encode(resolved.read_bytes()).decode("ascii")
            return f"data:{mime};base64,{encoded}"

        if resolved not in self._copied_media:
            digest = hashlib.sha256(str(resolved).encode("utf-8")).hexdigest()[:8]
            dest_name = f"{resolved.stem}-{digest}{resolved.suffix}"
            dest_rel = f"assets/media/{dest_name}"
            dest_path = self.output_dir / dest_rel
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(resolved, dest_path)
            self._copied_media[resolved] = dest_rel
        return self._copied_media[resolved]

    def collect_vendor_assets(self) -> dict[str, object]:
        """Prepare vendored CSS, JS, and WASM payloads for template injection."""
        vendor_root = get_vendor_dir()

        css_entries: list[tuple[str, Path]] = [
            ("impress-common.css", vendor_root / "impress.js" / "css" / "impress-common.css"),
        ]
        if self.features.katex:
            css_entries.append(("katex.min.css", vendor_root / "katex" / "katex.min.css"))

        js_entries: list[tuple[str, Path]] = [
            ("impress.js", vendor_root / "impress.js" / "js" / "impress.js"),
        ]
        if self.features.d3:
            js_entries.append(("d3.min.js", vendor_root / "d3" / "d3.min.js"))
        if self.features.d3_cloud:
            js_entries.append(("d3.layout.cloud.js", vendor_root / "d3" / "d3.layout.cloud.js"))
        if self.features.mermaid:
            js_entries.append(("mermaid.min.js", vendor_root / "mermaid" / "mermaid.min.js"))
        if self.features.graphviz:
            js_entries.append(
                ("graphviz-wasm.min.js", vendor_root / "graphviz" / "graphviz-wasm.min.js")
            )
        if self.features.three:
            js_entries.append(
                ("three-collada.min.js", vendor_root / "three" / "three-collada.min.js")
            )
        if self.features.pako:
            js_entries.append(
                ("pako_deflate.min.js", vendor_root / "pako" / "pako_deflate.min.js")
            )
        if self.features.katex:
            js_entries.append(("katex.min.js", vendor_root / "katex" / "katex.min.js"))

        wasm_path = vendor_root / "wasm" / "graph_mask.wasm"

        inline_css: list[str] = []
        external_css: list[str] = []
        inline_js: list[str] = []
        external_js: list[str] = []
        wasm_graph_mask_b64: str | None = None
        wasm_graph_mask_url: str | None = None

        if self.single_file:
            for _, path in css_entries:
                inline_css.append(path.read_text(encoding="utf-8"))
            for _, path in js_entries:
                inline_js.append(safe_inline_js(path.read_text(encoding="utf-8")))
            if self.use_wasm and wasm_path.is_file():
                wasm_graph_mask_b64 = base64.b64encode(wasm_path.read_bytes()).decode("ascii")
        else:
            vendor_out = self.output_dir / "assets" / "vendor"
            vendor_out.mkdir(parents=True, exist_ok=True)
            for name, path in css_entries:
                shutil.copy2(path, vendor_out / name)
                external_css.append(f"assets/vendor/{name}")
            for name, path in js_entries:
                shutil.copy2(path, vendor_out / name)
                external_js.append(f"assets/vendor/{name}")
            if self.use_wasm and wasm_path.is_file():
                shutil.copy2(wasm_path, vendor_out / "graph_mask.wasm")
                wasm_graph_mask_url = "assets/vendor/graph_mask.wasm"
                # Also provide base64 fallback so multi-file HTML opened over file:// still uses WASM
                wasm_graph_mask_b64 = base64.b64encode(wasm_path.read_bytes()).decode("ascii")

        return {
            "inline_css": inline_css,
            "external_css": external_css,
            "inline_js": inline_js,
            "external_js": external_js,
            "wasm_graph_mask_b64": wasm_graph_mask_b64,
            "wasm_graph_mask_url": wasm_graph_mask_url,
        }
