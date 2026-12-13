"""Markdown slide renderer with diagrams, CSV tables, D3 charts, video, Python HTML,
speaker notes, fragments, multi-column layouts, offline KaTeX math, and Pygments highlighting."""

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
from pygments import highlight as pygments_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

from impress_again.asset_bundler import VIDEO_EXTENSIONS, AssetBundler
from impress_again.models import PresentationConfig
from impress_again.plantuml_offline import render_plantuml_offline_svg
from impress_again.python_runner import execute_python_html
from impress_again.video_renderer import parse_inline_attr_string, render_video_figure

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
    "video",
    "python-html",
    "py-html",
    "timeline",
}

_FENCE_RE = re.compile(
    r"(?m)^(?P<fence>`{3,}|~{3,})[ \t]*(?P<lang>[A-Za-z0-9_-]*)(?P<meta>[^\n]*)\n"
    r"(?P<body>.*?)\n^(?P=fence)[ \t]*$",
    re.DOTALL,
)

_MD_IMAGE_RE = re.compile(
    r'!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)(?:\s+"[^"]*")?\)(?:\{(?P<attrs>[^}]+)\})?'
)
_HTML_LINK_RE = re.compile(r'<a\s+href="#([^"]+)"([^>]*)>', re.IGNORECASE)

_NOTES_BLOCK_RE = re.compile(
    r"(?m)^:::[ \t]*notes[ \t]*\n(?P<body>.*?)\n:::[ \t]*$", re.DOTALL | re.IGNORECASE
)
_NOTES_COMMENT_RE = re.compile(r"<!--\s*notes:\s*(.*?)\s*-->", re.DOTALL | re.IGNORECASE)

_COLUMNS_BLOCK_RE = re.compile(
    r"(?m)^:::[ \t]*columns(?:[ \t]+(?P<ratio>[0-9:]+))?[ \t]*\n(?P<body>.*?)\n:::[ \t]*$",
    re.DOTALL | re.IGNORECASE,
)
_COL_SUBBLOCK_RE = re.compile(
    r"(?m)^:::[ \t]*col[ \t]*\n(?P<body>.*?)\n:::[ \t]*$", re.DOTALL | re.IGNORECASE
)
_FRAGMENT_BLOCK_RE = re.compile(
    r"(?m)^:::[ \t]*fragment(?:[ \t]+(?P<args>[^\n]+))?[ \t]*\n(?P<body>.*?)\n:::[ \t]*$",
    re.DOTALL | re.IGNORECASE,
)
_INCREMENTAL_BLOCK_RE = re.compile(
    r"(?m)^:::[ \t]*incremental(?:[ \t]+(?P<effect>[A-Za-z0-9_-]+))?[ \t]*\n(?P<body>.*?)\n:::[ \t]*$",
    re.DOTALL | re.IGNORECASE,
)
_ANIMATE_BLOCK_RE = re.compile(
    r"(?m)^:::[ \t]*animate(?:[ \t]+(?P<args>[^\n]+))?[ \t]*\n(?P<body>.*?)\n:::[ \t]*$",
    re.DOTALL | re.IGNORECASE,
)
_SVG_STEPS_BLOCK_RE = re.compile(
    r"(?m)^:::[ \t]*svg-steps[ \t]+(?P<steps>[^\n]+)\n(?P<body>.*?)\n:::[ \t]*$",
    re.DOTALL | re.IGNORECASE,
)

_DISPLAY_MATH_RE = re.compile(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$", re.DOTALL)
_INLINE_MATH_RE = re.compile(r"(?<!\\)(?<!\$)\$(?!\$)(?!\s)([^\n$]+?)(?<!\s)(?<!\\)\$(?!\$)")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def _b64_text(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _b64_json(payload: Any) -> str:
    return _b64_text(json.dumps(payload, ensure_ascii=False))


def _parse_kv_and_body(body: str) -> tuple[dict[str, str], str]:
    """Split optional YAML-style header options from inline CSV/data body."""
    lines = body.strip("\n").splitlines()
    if not lines:
        return {}, ""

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

    kv_re = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*\s*:\s*.*$")
    non_empty = [ln for ln in lines if ln.strip()]
    if non_empty and all(kv_re.match(ln.strip()) for ln in non_empty):
        parsed = yaml.safe_load("\n".join(non_empty))
        if isinstance(parsed, dict):
            return {str(k): str(v) for k, v in parsed.items()}, ""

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
        if isinstance(words_raw, dict) and "words" in words_raw:
            for k, v in words_raw.items():
                if k != "words" and k not in meta:
                    meta[k] = v
            words_raw = words_raw["words"]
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


def _parse_line_spec(spec: str) -> list[int]:
    lines: list[int] = []
    cleaned = spec.strip().lower()
    if not cleaned or cleaned in {"all", "none", "*"}:
        return []
    for part in cleaned.split(","):
        part = part.strip()
        if "-" in part:
            pieces = part.split("-", 1)
            if pieces[0].strip().isdigit() and pieces[1].strip().isdigit():
                start, end = int(pieces[0].strip()), int(pieces[1].strip())
                if start <= end:
                    lines.extend(range(start, end + 1))
        elif part.isdigit():
            lines.append(int(part))
    return sorted(set(lines))


def _parse_highlight_lines(meta: str) -> tuple[list[int], list[list[int]], bool]:
    """Parse `{2-4,7}` or stepped `{1-2 | 4-6 | all}` line specs and `linenos` flag."""
    hl_lines: list[int] = []
    step_groups: list[list[int]] = []
    linenos = "linenos" in meta.lower()
    brace_match = re.search(r"\{([^}]+)\}", meta)
    if brace_match:
        raw = brace_match.group(1)
        if "|" in raw:
            step_groups = [_parse_line_spec(group) for group in raw.split("|")]
            hl_lines = step_groups[0] if step_groups else []
        else:
            hl_lines = _parse_line_spec(raw)
    return hl_lines, step_groups, linenos


def _highlight_code_block(lang: str, meta: str, body: str, bundler: AssetBundler) -> str:
    """Render a build-time Pygments highlighted code block with optional line focus or stepping."""
    bundler.features.pygments = True
    hl_lines, step_groups, linenos = _parse_highlight_lines(meta)
    try:
        lexer = get_lexer_by_name(lang) if lang else TextLexer()
    except ClassNotFound:
        lexer = TextLexer()

    formatter = HtmlFormatter(
        cssclass="ia-codehilite",
        hl_lines=hl_lines,
        linenos="table" if linenos else False,
        linespans="ia-cl" if step_groups else "",
        noclasses=False,
    )
    rendered = pygments_highlight(body, lexer, formatter)
    focus_class = " ia-code-focused" if (hl_lines or step_groups) else ""
    steps_attr = ""
    if step_groups:
        steps_attr = f' data-ia-code-steps="{html.escape(json.dumps(step_groups))}"'
    lang_badge = f'<span class="ia-code-lang">{html.escape(lang)}</span>' if lang else ""
    return f'<div class="ia-code-block{focus_class}"{steps_attr}>{lang_badge}{rendered}</div>'


def _render_custom_fence(
    lang: str,
    body: str,
    bundler: AssetBundler,
    source_file: Path,
    widget_id: str,
    *,
    slide_id: str,
    slide_title: str,
    config: PresentationConfig | None,
) -> str:
    norm = lang.lower()

    if norm in {"plantuml", "puml"}:
        src = body.strip()
        if config is not None:
            offline_svg = render_plantuml_offline_svg(src, config.rendering)
            if offline_svg is not None:
                return (
                    f'<div class="ia-diagram ia-plantuml ia-plantuml-offline" id="{widget_id}">'
                    f"{offline_svg}</div>"
                )
        bundler.features.pako = True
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

    if norm == "video":
        parsed = yaml.safe_load(body)
        if not isinstance(parsed, dict) or not (parsed.get("src") or parsed.get("file")):
            raise ValueError(
                f"```video block in {source_file} must define 'src' (or 'file')."
            )
        src = str(parsed.get("src") or parsed.get("file")).strip()
        return render_video_figure(
            src,
            bundler=bundler,
            source_file=source_file,
            options=parsed,
            widget_id=widget_id,
        )

    if norm in {"python-html", "py-html"}:
        effective_config = config or PresentationConfig(first_slide=slide_id)
        generated = execute_python_html(
            body,
            slide_id=slide_id,
            slide_title=slide_title,
            source_file=source_file,
            slides_dir=bundler.slides_dir,
            presentation_dir=bundler.slides_dir.parent,
            config=effective_config,
            bundler=bundler,
        )
        return f'<div class="ia-widget ia-python-html" id="{widget_id}">{generated}</div>'

    if norm == "timeline":
        parsed = yaml.safe_load(body)
        if not isinstance(parsed, list):
            raise ValueError(
                f"```timeline block in {source_file} must be a YAML list of animation steps."
            )
        return (
            f'<div class="ia-timeline" id="{widget_id}" '
            f'data-timeline-b64="{_b64_json(parsed)}" hidden></div>'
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


def extract_python_snippets(md_text: str) -> list[str]:
    """Return all `python-html` / `py-html` fenced code block bodies from a Markdown file."""
    snippets: list[str] = []
    for match in _FENCE_RE.finditer(md_text):
        lang = match.group("lang").strip().lower()
        if lang in {"python-html", "py-html"}:
            snippets.append(match.group("body"))
    return snippets


def _md_to_html(md_fragment: str) -> str:
    return markdown.markdown(
        md_fragment,
        extensions=[
            "tables",
            "fenced_code",
            "attr_list",
            "def_list",
            "admonition",
            "sane_lists",
        ],
    )


def render_markdown_slide(
    md_text: str,
    source_file: Path,
    slide_id: str,
    known_slide_ids: set[str],
    bundler: AssetBundler,
    *,
    config: PresentationConfig | None = None,
    slide_title: str = "",
) -> str:
    """Render a Markdown slide source to HTML with all impress-again embedded extensions."""
    placeholders: dict[str, str] = {}
    counter = 0
    enable_highlight = config.rendering.code_highlight if config is not None else True
    enable_math = config.rendering.math if config is not None else True

    def _stash(snippet: str) -> str:
        nonlocal counter
        token = f"IABLOCKPLACEHOLDER{counter}END"
        placeholders[token] = snippet
        counter += 1
        return token

    # 1. Replace custom fenced blocks & build-time highlighted code blocks
    def _replace_fence(match: re.Match[str]) -> str:
        lang = match.group("lang").strip().lower()
        meta = match.group("meta") or ""
        body = match.group("body")
        if lang in _CUSTOM_FENCES:
            widget_id = f"ia-{slide_id}-w{counter}"
            rendered = _render_custom_fence(
                lang,
                body,
                bundler,
                source_file,
                widget_id,
                slide_id=slide_id,
                slide_title=slide_title or slide_id,
                config=config,
            )
            return f"\n\n{_stash(rendered)}\n\n"
        if enable_highlight and lang:
            rendered = _highlight_code_block(lang, meta, body, bundler)
            return f"\n\n{_stash(rendered)}\n\n"
        return match.group(0)

    processed_md = _FENCE_RE.sub(_replace_fence, md_text)

    # 2. Extract speaker notes (`::: notes ... :::` and `<!-- notes: ... -->`)
    collected_notes: list[str] = []

    def _collect_note_block(match: re.Match[str]) -> str:
        note_body = match.group("body").strip()
        if note_body:
            collected_notes.append(_md_to_html(note_body))
        return ""

    def _collect_note_comment(match: re.Match[str]) -> str:
        note_body = match.group(1).strip()
        if note_body:
            collected_notes.append(_md_to_html(note_body))
        return ""

    processed_md = _NOTES_BLOCK_RE.sub(_collect_note_block, processed_md)
    processed_md = _NOTES_COMMENT_RE.sub(_collect_note_comment, processed_md)

    # 3. Upgrade Markdown media syntax ![alt](src){attrs} for video, inline SVG, and raster images
    def _replace_media(match: re.Match[str]) -> str:
        alt = match.group("alt").strip()
        src = match.group("src").strip()
        attrs_raw = (match.group("attrs") or "").strip()
        suffix = Path(src.split("?")[0]).suffix.lower()

        if suffix in VIDEO_EXTENSIONS:
            opts = parse_inline_attr_string(attrs_raw)
            widget_id = f"ia-{slide_id}-v{counter}"
            snippet = render_video_figure(
                src,
                bundler=bundler,
                source_file=source_file,
                options=opts,
                alt=alt,
                widget_id=widget_id,
            )
            return f"\n\n{_stash(snippet)}\n\n"

        if suffix == ".svg":
            resolved = bundler.resolve_slide_file(src, source_file)
            if resolved is not None:
                svg_content = _strip_xml_header(resolved.read_text(encoding="utf-8"))
                caption = f"<figcaption>{html.escape(alt)}</figcaption>" if alt else ""
                snippet = f'<figure class="ia-media ia-svg">{svg_content}{caption}</figure>'
                return f"\n\n{_stash(snippet)}\n\n"

        url = bundler.bundle_media_url(src, source_file)
        attr_suffix = f"{{{attrs_raw}}}" if attrs_raw else ""
        return f"![{alt}]({url}){attr_suffix}"

    processed_md = _MD_IMAGE_RE.sub(_replace_media, processed_md)

    # 4. Offline KaTeX math (`$$...$$` and `$...$`), skipping inline code spans
    if enable_math:
        inline_code_tokens: dict[str, str] = {}

        def _stash_inline_code(m: re.Match[str]) -> str:
            tok = f"IAINLINECODE{len(inline_code_tokens)}END"
            inline_code_tokens[tok] = m.group(0)
            return tok

        processed_md = _INLINE_CODE_RE.sub(_stash_inline_code, processed_md)

        def _replace_display_math(m: re.Match[str]) -> str:
            expr = m.group(1).strip()
            if not expr:
                return m.group(0)
            bundler.features.katex = True
            snippet = (
                f'<div class="ia-math ia-math-display" '
                f'data-math-b64="{_b64_text(expr)}">{html.escape(expr)}</div>'
            )
            return f"\n\n{_stash(snippet)}\n\n"

        def _replace_inline_math(m: re.Match[str]) -> str:
            expr = m.group(1).strip()
            if not expr:
                return m.group(0)
            bundler.features.katex = True
            snippet = (
                f'<span class="ia-math ia-math-inline" '
                f'data-math-b64="{_b64_text(expr)}">{html.escape(expr)}</span>'
            )
            return _stash(snippet)

        processed_md = _DISPLAY_MATH_RE.sub(_replace_display_math, processed_md)
        processed_md = _INLINE_MATH_RE.sub(_replace_inline_math, processed_md)

        for tok, orig in inline_code_tokens.items():
            processed_md = processed_md.replace(tok, orig)

    # 5. Incremental list blocks (`::: incremental [effect] ... :::`)
    def _replace_incremental_block(match: re.Match[str]) -> str:
        effect = (match.group("effect") or "fade-up").strip()
        inner_html = _md_to_html(match.group("body").strip())
        frag_cls = f"fragment ia-frag-{html.escape(effect)}"
        # Tag every <li> as an incremental fragment
        inner_html = re.sub(
            r"<li(\s+[^>]*)?>",
            lambda m: (
                f'<li class="{frag_cls}"{m.group(1) or ""}>'
                if not (m.group(1) and "class=" in m.group(1))
                else re.sub(
                    r'class="([^"]*)"',
                    rf'class="\1 {frag_cls}"',
                    m.group(0),
                    count=1,
                )
            ),
            inner_html,
        )
        return f"\n\n{_stash(f'<div class=\"ia-incremental\">{inner_html}</div>')}\n\n"

    processed_md = _INCREMENTAL_BLOCK_RE.sub(_replace_incremental_block, processed_md)

    # 6. Entrance animation blocks (`::: animate <effect> [delay=200ms] [duration=500ms] ... :::`)
    def _replace_animate_block(match: re.Match[str]) -> str:
        args_raw = (match.group("args") or "fade-up").strip()
        tokens = args_raw.split()
        effect = "fade-up"
        styles: list[str] = []
        for tok in tokens:
            if "=" in tok:
                k, v = tok.split("=", 1)
                k = k.strip().lower()
                v = v.strip()
                if k in {"delay", "duration"} and re.match(r"^\d+(?:\.\d+)?(?:ms|s)$", v):
                    styles.append(f"--ia-{k}: {v}")
            else:
                effect = tok.strip().lower()
        style_attr = f' style="{html.escape("; ".join(styles))}"' if styles else ""
        inner_html = _md_to_html(match.group("body").strip())
        snippet = f'<div class="ia-anim ia-anim-{html.escape(effect)}"{style_attr}>{inner_html}</div>'
        return f"\n\n{_stash(snippet)}\n\n"

    processed_md = _ANIMATE_BLOCK_RE.sub(_replace_animate_block, processed_md)

    # 7. Stepped SVG / Diagram focus blocks (`::: svg-steps #a | #b,#c ... :::`)
    def _replace_svg_steps_block(match: re.Match[str]) -> str:
        raw_steps = match.group("steps").strip()
        step_list = [s.strip() for s in raw_steps.split("|") if s.strip()]
        inner_html = _md_to_html(match.group("body").strip())
        steps_attr = html.escape(json.dumps(step_list))
        snippet = f'<div class="ia-svg-steps" data-ia-svg-steps="{steps_attr}">{inner_html}</div>'
        return f"\n\n{_stash(snippet)}\n\n"

    processed_md = _SVG_STEPS_BLOCK_RE.sub(_replace_svg_steps_block, processed_md)

    # 8. Fragment blocks (`::: fragment [step] [effect] ... :::`)
    def _replace_fragment_block(match: re.Match[str]) -> str:
        args_raw = (match.group("args") or "").strip()
        step_attr = ""
        effect = ""
        for tok in args_raw.split():
            if tok.isdigit():
                step_attr = f' data-fragment-index="{tok}"'
            elif tok.startswith("step=") and tok[5:].isdigit():
                step_attr = f' data-fragment-index="{tok[5:]}"'
            else:
                effect = tok.strip().lower()
        extra_cls = f" ia-frag-{html.escape(effect)}" if effect else ""
        inner_html = _md_to_html(match.group("body").strip())
        snippet = f'<div class="fragment{extra_cls}"{step_attr}>{inner_html}</div>'
        return f"\n\n{_stash(snippet)}\n\n"

    processed_md = _FRAGMENT_BLOCK_RE.sub(_replace_fragment_block, processed_md)

    # 9. Multi-column layout blocks (`::: columns [ratio] ... ||| ... :::`)
    # Runs AFTER inner leaf directives so nested incremental/fragment/animate/svg-steps work inside columns.
    def _replace_columns(match: re.Match[str]) -> str:
        ratio = (match.group("ratio") or "").strip()
        body = match.group("body").strip()
        sub_cols = [m.group("body").strip() for m in _COL_SUBBLOCK_RE.finditer(body)]
        if not sub_cols:
            sub_cols = [part.strip() for part in re.split(r"(?m)^\|\|\|[ \t]*$", body)]

        col_htmls = [f'<div class="ia-col">{_md_to_html(col)}</div>' for col in sub_cols if col]
        style_attr = ""
        if ratio and all(p.isdigit() and int(p) > 0 for p in ratio.split(":")):
            cols_tpl = " ".join(f"{int(p)}fr" for p in ratio.split(":"))
            style_attr = f' style="grid-template-columns: {cols_tpl}"'
        snippet = f'<div class="ia-columns"{style_attr}>{"".join(col_htmls)}</div>'
        return f"\n\n{_stash(snippet)}\n\n"

    processed_md = _COLUMNS_BLOCK_RE.sub(_replace_columns, processed_md)

    # 10. Render remaining Markdown
    html_body = _md_to_html(processed_md)

    # Restore custom placeholders (loop twice in case a column/fragment contained nested placeholders)
    for _ in range(3):
        changed = False
        for token, snippet in placeholders.items():
            if token in html_body:
                html_body = html_body.replace(f"<p>{token}</p>", snippet).replace(token, snippet)
                changed = True
        if not changed:
            break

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

    if collected_notes:
        notes_joined = "\n".join(collected_notes)
        html_body += f'\n<aside class="ia-speaker-notes" hidden>{notes_joined}</aside>'

    return html_body
