"""Markdown slide renderer with embedded diagrams, dynamic CSV tables, D3 charts, media, and slide links."""

from __future__ import annotations

import base64
import csv
import html
import io
import json
import re
from pathlib import Path
from typing import Any

import markdown
import yaml

from impress_again.asset_bundler import AssetBundler

_CUSTOM_FENCES = {
    "plantuml",
    "puml",
    "mermaid",
    "dot",
    "graphviz",
    "csv-table",
    "d3",
    "d3-bar",
    "d3-line",
    "d3-wordcloud",
}

_VIDEO_EXTENSIONS = {".mp4", ".webm", ".ogv", ".ogg", ".mov"}

_FENCE_RE = re.compile(
    r"(?m)^(?P<fence>`{3,}|~{3,})[ \t]*(?P<lang>[A-Za-z0-9_-]+)(?P<meta>[^\n]*)\n"
    r"(?P<body>.*?)\n^(?P=fence)[ \t]*$",
    re.DOTALL,
)

_MD_IMAGE_RE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HTML_LINK_RE = re.compile(r'<a\s+href="#([^"]+)"([^>]*)>', re.IGNORECASE)


def _b64_text(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _b64_json(payload: Any) -> str:
    return _b64_text(json.dumps(payload, ensure_ascii=False))


def _parse_kv_and_body(body: str) -> tuple[dict[str, str], str]:
    """Split optional YAML-style header options from inline CSV/data body.

    Supports either:
    1) Explicit `---` separator between key: value header and inline data
    2) Pure key: value block (e.g. `file: data/metrics.csv`)
    3) Pure raw CSV body
    """
    lines = body.strip("\n").splitlines()
    if not lines:
        return {}, ""

    # Case 1: explicit `---` separator
    for idx, line in enumerate(lines):
        if line.strip() == "---":
            header_text = "\n".join(lines[:idx]).strip()
            rest_text = "\n".join(lines[idx + 1 :]).strip()
            opts: dict[str, str] = {}
            if header_text:
                parsed = yaml.safe_load(header_text)
                if isinstance(parsed, dict):
                    opts = {str(k): str(v) for k, v in parsed.items()}
            return opts, rest_text

    # Case 2: check if all non-empty lines look like `key: value` options (no commas before colon)
    kv_re = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*\s*:\s*.*$")
    non_empty = [ln for ln in lines if ln.strip()]
    if non_empty and all(kv_re.match(ln.strip()) for ln in non_empty):
        parsed = yaml.safe_load("\n".join(non_empty))
        if isinstance(parsed, dict):
            return {str(k): str(v) for k, v in parsed.items()}, ""

    # Case 3: raw inline payload
    return {}, body.strip()


def _load_csv_payload(
    options: dict[str, str],
    inline_data: str,
    bundler: AssetBundler,
    source_file: Path,
) -> tuple[list[str], list[list[str]]]:
    csv_text = inline_data
    if "file" in options and options["file"]:
        resolved = bundler.resolve_slide_file(options["file"], source_file)
        if resolved is None:
            raise FileNotFoundError(
                f"CSV file '{options['file']}' referenced in {source_file} was not found."
            )
        csv_text = resolved.read_text(encoding="utf-8")

    delimiter = options.get("delimiter", ",")
    reader = csv.reader(io.StringIO(csv_text.strip()), delimiter=delimiter)
    rows = [r for r in reader if any(cell.strip() for cell in r)]
    if not rows:
        return [], []
    headers = [h.strip() for h in rows[0]]
    data_rows = [[c.strip() for c in r] for r in rows[1:]]
    return headers, data_rows


def _load_wordcloud_words(
    body: str, bundler: AssetBundler, source_file: Path
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw_yaml = yaml.safe_load(body)
    meta: dict[str, Any] = {}
    words_raw: Any = raw_yaml

    if isinstance(raw_yaml, dict) and "file" in raw_yaml:
        resolved = bundler.resolve_slide_file(str(raw_yaml["file"]), source_file)
        if resolved is None:
            raise FileNotFoundError(
                f"Wordcloud YAML file '{raw_yaml['file']}' referenced in {source_file} was not found."
            )
        meta = {k: v for k, v in raw_yaml.items() if k != "file"}
        words_raw = yaml.safe_load(resolved.read_text(encoding="utf-8"))
    elif isinstance(raw_yaml, dict) and "words" in raw_yaml:
        meta = {k: v for k, v in raw_yaml.items() if k != "words"}
        words_raw = raw_yaml["words"]

    words: list[dict[str, Any]] = []
    if isinstance(words_raw, list):
        for item in words_raw:
            if isinstance(item, dict):
                text = str(item.get("text", item.get("word", ""))).strip()
                weight = float(item.get("size", item.get("weight", item.get("value", 20))))
                if text:
                    words.append({"text": text, "size": weight})
            elif isinstance(item, str):
                words.append({"text": item, "size": 24.0})
    elif isinstance(words_raw, dict):
        for k, v in words_raw.items():
            if str(k) in {"title", "width", "height", "palette"}:
                meta[str(k)] = v
            else:
                words.append({"text": str(k), "size": float(v)})

    return meta, words


def _render_custom_fence(
    lang: str,
    body: str,
    bundler: AssetBundler,
    source_file: Path,
    widget_id: str,
) -> str:
    norm = lang.lower()

    if norm in {"plantuml", "puml"}:
        bundler.features.pako = True
        src = body.strip()
        return (
            f'<div class="ia-diagram ia-plantuml" id="{widget_id}" '
            f'data-source-b64="{_b64_text(src)}">'
            f'<div class="ia-diagram-status">Rendering PlantUML diagram…</div>'
            f'<noscript><pre>{html.escape(src)}</pre></noscript>'
            f"</div>"
        )

    if norm == "mermaid":
        bundler.features.mermaid = True
        src = body.strip()
        return (
            f'<div class="ia-diagram ia-mermaid" id="{widget_id}" '
            f'data-source-b64="{_b64_text(src)}">'
            f'<pre class="mermaid">{html.escape(src)}</pre>'
            f"</div>"
        )

    if norm in {"dot", "graphviz"}:
        bundler.features.graphviz = True
        src = body.strip()
        return (
            f'<div class="ia-diagram ia-graphviz" id="{widget_id}" '
            f'data-source-b64="{_b64_text(src)}">'
            f'<div class="ia-diagram-status">Rendering Graphviz diagram…</div>'
            f'<noscript><pre>{html.escape(src)}</pre></noscript>'
            f"</div>"
        )

    if norm == "csv-table":
        options, inline_data = _parse_kv_and_body(body)
        headers, rows = _load_csv_payload(options, inline_data, bundler, source_file)
        payload = {
            "title": options.get("title", ""),
            "pageSize": int(options.get("pageSize", options.get("page_size", "5"))),
            "filterable": options.get("filterable", "true").lower() != "false",
            "sortable": options.get("sortable", "true").lower() != "false",
            "headers": headers,
            "rows": rows,
        }
        return (
            f'<div class="ia-widget ia-csv-table" id="{widget_id}" '
            f'data-config-b64="{_b64_json(payload)}"></div>'
        )

    if norm == "d3":
        bundler.features.d3 = True
        script = body.strip()
        return (
            f'<div class="ia-widget ia-d3-custom" id="{widget_id}" '
            f'data-script-b64="{_b64_text(script)}"></div>'
        )

    if norm in {"d3-bar", "d3-line"}:
        bundler.features.d3 = True
        options, inline_data = _parse_kv_and_body(body)
        headers, rows = _load_csv_payload(options, inline_data, bundler, source_file)
        x_col = options.get("x", headers[0] if headers else "")
        y_col = options.get("y", headers[1] if len(headers) > 1 else "")
        x_idx = headers.index(x_col) if x_col in headers else 0
        y_idx = headers.index(y_col) if y_col in headers else (1 if len(headers) > 1 else 0)
        points = []
        for row in rows:
            if len(row) > max(x_idx, y_idx):
                try:
                    val = float(row[y_idx])
                except ValueError:
                    val = 0.0
                points.append({"label": row[x_idx], "value": val})
        chart_type = "bar" if norm == "d3-bar" else "line"
        payload = {
            "chartType": chart_type,
            "title": options.get("title", ""),
            "xLabel": x_col,
            "yLabel": y_col,
            "color": options.get("color", "#38bdf8"),
            "height": int(options.get("height", "340")),
            "data": points,
        }
        return (
            f'<div class="ia-widget ia-d3-chart ia-{norm}" id="{widget_id}" '
            f'data-config-b64="{_b64_json(payload)}"></div>'
        )

    if norm == "d3-wordcloud":
        bundler.features.d3 = True
        bundler.features.d3_cloud = True
        meta, words = _load_wordcloud_words(body, bundler, source_file)
        payload = {
            "title": str(meta.get("title", "")),
            "width": int(meta.get("width", 680)),
            "height": int(meta.get("height", 360)),
            "words": words,
        }
        return (
            f'<div class="ia-widget ia-d3-wordcloud" id="{widget_id}" '
            f'data-config-b64="{_b64_json(payload)}"></div>'
        )

    return ""


def _strip_xml_header(svg_text: str) -> str:
    svg_text = re.sub(r"<\?xml[^>]*\?>", "", svg_text, flags=re.IGNORECASE)
    svg_text = re.sub(r"<!DOCTYPE[^>]*>", "", svg_text, flags=re.IGNORECASE)
    return svg_text.strip()


def extract_internal_slide_links(md_text: str) -> list[str]:
    """Return all `#target-id` Markdown link targets outside fenced code blocks."""
    cleaned = _FENCE_RE.sub("", md_text)
    return re.findall(r"(?<!!)\[[^\]]+\]\(#([A-Za-z0-9_.:-]+)\)", cleaned)


def render_markdown_slide(
    md_text: str,
    source_file: Path,
    slide_id: str,
    known_slide_ids: set[str],
    bundler: AssetBundler,
) -> str:
    """Render a Markdown slide source to HTML with all impress-again embedded extensions."""
    placeholders: dict[str, str] = {}
    counter = 0

    def _replace_fence(match: re.Match[str]) -> str:
        nonlocal counter
        lang = match.group("lang").lower()
        if lang not in _CUSTOM_FENCES:
            return match.group(0)
        widget_id = f"ia-{slide_id}-w{counter}"
        rendered = _render_custom_fence(lang, match.group("body"), bundler, source_file, widget_id)
        token = f"IABLOCKPLACEHOLDER{counter}END"
        placeholders[token] = rendered
        counter += 1
        return f"\n\n{token}\n\n"

    processed_md = _FENCE_RE.sub(_replace_fence, md_text)

    # Upgrade Markdown media syntax ![alt](src) for video, inline SVG, and bundled raster images
    def _replace_media(match: re.Match[str]) -> str:
        nonlocal counter
        alt = match.group("alt").strip()
        src = match.group("src").strip()
        suffix = Path(src.split("?")[0]).suffix.lower()

        if suffix in _VIDEO_EXTENSIONS:
            url = bundler.bundle_media_url(src, source_file)
            caption = f"<figcaption>{html.escape(alt)}</figcaption>" if alt else ""
            snippet = (
                f'<figure class="ia-media ia-video">'
                f'<video controls preload="metadata" data-ia-lazy-video src="{html.escape(url)}"></video>'
                f"{caption}</figure>"
            )
            token = f"IABLOCKPLACEHOLDER{counter}END"
            placeholders[token] = snippet
            counter += 1
            return f"\n\n{token}\n\n"

        if suffix == ".svg":
            resolved = bundler.resolve_slide_file(src, source_file)
            if resolved is not None:
                svg_content = _strip_xml_header(resolved.read_text(encoding="utf-8"))
                caption = f"<figcaption>{html.escape(alt)}</figcaption>" if alt else ""
                snippet = f'<figure class="ia-media ia-svg">{svg_content}{caption}</figure>'
                token = f"IABLOCKPLACEHOLDER{counter}END"
                placeholders[token] = snippet
                counter += 1
                return f"\n\n{token}\n\n"

        url = bundler.bundle_media_url(src, source_file)
        return f"![{alt}]({url})"

    processed_md = _MD_IMAGE_RE.sub(_replace_media, processed_md)

    html_body = markdown.markdown(
        processed_md,
        extensions=[
            "tables",
            "fenced_code",
            "attr_list",
            "def_list",
            "admonition",
            "sane_lists",
        ],
    )

    # Restore custom widget placeholders
    for token, snippet in placeholders.items():
        html_body = html_body.replace(f"<p>{token}</p>", snippet).replace(token, snippet)

    # Enhance internal slide links `[label](#slide-id)`
    def _enhance_link(match: re.Match[str]) -> str:
        target = match.group(1)
        rest = match.group(2)
        if target in known_slide_ids:
            return (
                f'<a href="#{html.escape(target)}" class="ia-slide-link" '
                f'data-slide-target="{html.escape(target)}"{rest}>'
            )
        return match.group(0)

    html_body = _HTML_LINK_RE.sub(_enhance_link, html_body)
    return html_body
