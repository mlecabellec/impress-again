"""Build-time Python snippet executor for dynamic HTML generation."""

from __future__ import annotations

import ast
import contextlib
import csv
import html
import inspect
import io
import json
import re
from pathlib import Path
from typing import Any

import yaml

from impress_again.asset_bundler import AssetBundler
from impress_again.models import PresentationConfig

_ATTR_SRC_RE = re.compile(r'(\b(?:src|poster)\s*=\s*["\'])([^"\']+)(["\'])', re.IGNORECASE)


def check_python_syntax(code: str, source_label: str) -> str | None:
    """Syntax-check a Python snippet without executing it. Returns error string or None."""
    try:
        ast.parse(code, filename=source_label)
    except SyntaxError as exc:
        line_info = f" (line {exc.lineno})" if exc.lineno else ""
        return f"Python syntax error in {source_label}{line_info}: {exc.msg}"
    return None


def _rewrite_generated_html_assets(
    html_text: str, bundler: AssetBundler, source_file: Path
) -> str:
    def _sub(match: re.Match[str]) -> str:
        prefix, url, suffix = match.group(1), match.group(2), match.group(3)
        new_url = bundler.bundle_media_url(url, source_file)
        return f"{prefix}{new_url}{suffix}"

    return _ATTR_SRC_RE.sub(_sub, html_text)


def execute_python_html(
    code: str,
    *,
    slide_id: str,
    slide_title: str,
    source_file: Path,
    slides_dir: Path,
    presentation_dir: Path,
    config: PresentationConfig,
    bundler: AssetBundler,
) -> str:
    """Execute a Python snippet at build time and return the generated HTML fragment.

    Supported output conventions (checked in order):
    1. Define `render(ctx)` (or `render()`) returning an HTML string.
    2. Assign an HTML string to `html` or `result`.
    3. Write HTML to stdout via `print(...)`.
    """
    if not config.rendering.allow_python_snippets:
        raise PermissionError(
            f"Python HTML snippets are disabled (rendering.allow_python_snippets=false) "
            f"while rendering slide '{slide_id}' ({source_file})."
        )

    def _resolve(ref: str) -> Path:
        resolved = bundler.resolve_slide_file(ref, source_file)
        if resolved is None:
            raise FileNotFoundError(
                f"File '{ref}' referenced by Python snippet in '{slide_id}' ({source_file}) was not found."
            )
        return resolved

    def read_file(ref: str, encoding: str = "utf-8") -> str:
        return _resolve(ref).read_text(encoding=encoding)

    def read_csv(ref: str, delimiter: str = ",") -> list[dict[str, str]]:
        text = read_file(ref)
        return list(csv.DictReader(io.StringIO(text), delimiter=delimiter))

    def read_yaml(ref: str) -> Any:
        return yaml.safe_load(read_file(ref))

    def read_json(ref: str) -> Any:
        return json.loads(read_file(ref))

    def bundle_media(ref: str) -> str:
        return bundler.bundle_media_url(ref, source_file)

    ctx: dict[str, Any] = {
        "slide_id": slide_id,
        "slide_title": slide_title,
        "source_file": source_file,
        "slides_dir": slides_dir,
        "presentation_dir": presentation_dir,
        "config": config,
        "read_file": read_file,
        "read_csv": read_csv,
        "read_yaml": read_yaml,
        "read_json": read_json,
        "bundle_media": bundle_media,
        "escape_html": html.escape,
    }

    namespace: dict[str, Any] = {
        "__name__": "__impress_again_snippet__",
        "__file__": str(source_file),
        "ctx": ctx,
        **ctx,
    }

    stdout_buf = io.StringIO()
    try:
        compiled = compile(code, str(source_file), "exec")
        with contextlib.redirect_stdout(stdout_buf):
            exec(compiled, namespace)
            rendered: Any = None
            render_fn = namespace.get("render")
            if callable(render_fn):
                sig = inspect.signature(render_fn)
                if len(sig.parameters) == 0:
                    rendered = render_fn()
                else:
                    rendered = render_fn(ctx)
            elif isinstance(namespace.get("html"), str):
                rendered = namespace["html"]
            elif isinstance(namespace.get("result"), str):
                rendered = namespace["result"]
    except Exception as exc:
        raise RuntimeError(
            f"Error executing Python HTML snippet in slide '{slide_id}' ({source_file}): {exc}"
        ) from exc

    output_html = str(rendered) if rendered is not None else stdout_buf.getvalue()
    return _rewrite_generated_html_assets(output_html.strip(), bundler, source_file)
