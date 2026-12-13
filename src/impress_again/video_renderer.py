"""Autonomous HTML5 video rendering helpers for Markdown and dedicated video slides."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from impress_again.asset_bundler import AssetBundler

_VALID_LAYOUTS = {"center", "left", "right", "full", "cover"}
_VALID_FITS = {"contain", "cover", "fill"}
_SIZE_TOKEN_RE = re.compile(r"^\d+(?:\.\d+)?(?:px|%|vw|vh|em|rem)?$")
_ASPECT_RE = re.compile(r"^\d+(?:\.\d+)?\s*/\s*\d+(?:\.\d+)?$")


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in {"1", "true", "yes", "on", ""}:
        return True if s != "" else default
    if s in {"0", "false", "no", "off"}:
        return False
    return default


def _as_float(value: Any) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def _normalize_css_size(value: Any) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if not _SIZE_TOKEN_RE.match(raw):
        return None
    if raw[-1].isdigit():
        return f"{raw}px"
    return raw


def parse_inline_attr_string(attr_str: str) -> dict[str, str]:
    """Parse `{width=80% layout=left autoplay loop start=5}` attribute lists."""
    result: dict[str, str] = {}
    if not attr_str:
        return result
    token_re = re.compile(
        r"""([A-Za-z_][A-Za-z0-9_-]*)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s}]+)))?"""
    )
    for match in token_re.finditer(attr_str):
        key = match.group(1).strip().lower().replace("-", "_")
        val = match.group(2)
        if val is None:
            val = match.group(3)
        if val is None:
            val = match.group(4)
        result[key] = "true" if val is None else val.strip()
    return result


def render_video_figure(
    src: str,
    *,
    bundler: AssetBundler,
    source_file: Path | None,
    options: dict[str, Any] | None = None,
    alt: str = "",
    widget_id: str | None = None,
    is_dedicated_slide: bool = False,
) -> str:
    """Render an autonomous HTML5 video player figure with layout, sizing, and playback options."""
    opts = {str(k).strip().lower().replace("-", "_"): v for k, v in (options or {}).items()}
    bundler.features.video = True

    force_inline: bool | None = None
    if "embed" in opts:
        force_inline = _as_bool(opts["embed"], False)

    video_url = bundler.bundle_media_url(src, source_file, force_inline=force_inline)

    poster_url = ""
    if opts.get("poster"):
        poster_url = bundler.bundle_media_url(str(opts["poster"]), source_file)

    layout = str(opts.get("layout", "full" if is_dedicated_slide else "center")).strip().lower()
    if layout not in _VALID_LAYOUTS:
        layout = "center"

    fit = str(opts.get("fit", "cover" if layout == "cover" else "contain")).strip().lower()
    if fit not in _VALID_FITS:
        fit = "contain"

    autoplay = _as_bool(opts.get("autoplay"), False)
    loop = _as_bool(opts.get("loop"), False)
    muted = _as_bool(opts.get("muted"), False)
    controls = _as_bool(opts.get("controls"), True)
    native_controls = _as_bool(opts.get("native_controls"), False)
    start_sec = _as_float(opts.get("start"))
    end_sec = _as_float(opts.get("end"))
    playback_rate = _as_float(opts.get("playback_rate", opts.get("speed")))

    width = _normalize_css_size(opts.get("width"))
    height = _normalize_css_size(opts.get("height"))
    max_width = _normalize_css_size(opts.get("max_width"))
    max_height = _normalize_css_size(opts.get("max_height"))
    aspect = str(opts.get("aspect", "")).strip()
    if aspect and not _ASPECT_RE.match(aspect):
        aspect = ""

    caption_text = str(opts.get("caption", alt or "")).strip()

    fig_classes = ["ia-media", "ia-video", f"ia-video-layout-{layout}"]
    if is_dedicated_slide:
        fig_classes.append("ia-video-slide-figure")

    shell_styles: list[str] = []
    if width:
        shell_styles.append(f"width: {width}")
    if max_width:
        shell_styles.append(f"max-width: {max_width}")

    video_styles: list[str] = [f"object-fit: {fit}"]
    if height:
        video_styles.append(f"height: {height}")
    if max_height:
        video_styles.append(f"max-height: {max_height}")
    if aspect:
        video_styles.append(f"aspect-ratio: {aspect}")

    video_attrs: list[str] = [
        'preload="metadata"',
        'playsinline',
        'data-ia-lazy-video="1"',
        f'src="{html.escape(video_url)}"',
    ]
    if poster_url:
        video_attrs.append(f'poster="{html.escape(poster_url)}"')
    if controls and native_controls:
        video_attrs.append("controls")
    if loop:
        video_attrs.append("loop")
    if muted:
        video_attrs.append("muted")
    if autoplay:
        video_attrs.append('data-ia-autoplay="true"')
    if start_sec is not None:
        video_attrs.append(f'data-ia-start="{start_sec:g}"')
    if end_sec is not None:
        video_attrs.append(f'data-ia-end="{end_sec:g}"')
    if playback_rate is not None and playback_rate > 0:
        video_attrs.append(f'data-ia-rate="{playback_rate:g}"')
    if video_styles:
        video_attrs.append(f'style="{html.escape("; ".join(video_styles))}"')

    id_attr = f' id="{html.escape(widget_id)}"' if widget_id else ""
    shell_style_attr = f' style="{html.escape("; ".join(shell_styles))}"' if shell_styles else ""
    custom_player_attr = (
        ' data-ia-custom-player="true"' if (controls and not native_controls) else ""
    )

    caption_html = f"<figcaption>{html.escape(caption_text)}</figcaption>" if caption_text else ""

    return (
        f'<figure class="{" ".join(fig_classes)}"{id_attr}>'
        f'<div class="ia-video-player"{custom_player_attr}{shell_style_attr}>'
        f'<video {" ".join(video_attrs)}></video>'
        f"</div>"
        f"{caption_html}"
        f"</figure>"
    )
