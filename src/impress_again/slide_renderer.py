"""Slide dispatcher rendering every supported slideType through Jinja2 templates."""

from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Any

from jinja2 import ChoiceLoader, Environment, FileSystemLoader, select_autoescape

from impress_again.asset_bundler import AssetBundler
from impress_again.markdown_renderer import render_markdown_slide
from impress_again.models import PresentationConfig, PresentationGraph, SlideNode
from impress_again.plantuml_offline import render_plantuml_offline_svg
from impress_again.python_runner import execute_python_html
from impress_again.resources import get_builtin_templates_dir
from impress_again.video_renderer import render_video_figure

_BODY_RE = re.compile(r"<body[^>]*>(.*?)</body>", re.IGNORECASE | re.DOTALL)
_ATTR_SRC_RE = re.compile(r'(\b(?:src|poster)\s*=\s*["\'])([^"\']+)(["\'])', re.IGNORECASE)


def _strip_xml_decl(text: str) -> str:
    text = re.sub(r"<\?xml[^>]*\?>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, flags=re.IGNORECASE)
    return text.strip()


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def resolve_template_dirs(
    presentation_dir: Path, config: PresentationConfig
) -> tuple[list[Path], Path]:
    """Return ordered Jinja2 search paths and the active presentation template directory.

    Override lookup order:
    1. `<presentation_dir>/templates/`
    2. Custom template path from `presentation.yaml` (if filesystem path)
    3. Built-in presentation theme `<builtin>/presentations/<template>/`
    4. Built-in default presentation theme `<builtin>/presentations/default/`
    5. Built-in root `<builtin>/` (providing `slides/<slideType>.html.j2`)
    """
    builtin_root = get_builtin_templates_dir()
    builtin_default_pres = builtin_root / "presentations" / "default"

    search_dirs: list[Path] = []
    local_tpl = presentation_dir / "templates"
    if local_tpl.is_dir():
        search_dirs.append(local_tpl)

    tpl_spec = config.template.strip() or "default"
    custom_path = Path(tpl_spec)
    if not custom_path.is_absolute():
        candidate_rel = (presentation_dir / tpl_spec).resolve()
        if candidate_rel.is_dir():
            custom_path = candidate_rel

    active_pres_dir = builtin_default_pres
    if custom_path.is_dir():
        search_dirs.append(custom_path)
        active_pres_dir = custom_path
    else:
        named_builtin = builtin_root / "presentations" / tpl_spec
        if named_builtin.is_dir():
            search_dirs.append(named_builtin)
            active_pres_dir = named_builtin
        else:
            raise FileNotFoundError(
                f"Presentation template '{tpl_spec}' not found as a path or built-in theme."
            )

    if builtin_default_pres not in search_dirs:
        search_dirs.append(builtin_default_pres)
    search_dirs.append(builtin_root)
    return search_dirs, active_pres_dir


def create_jinja_env(search_dirs: list[Path]) -> Environment:
    loaders = [FileSystemLoader(str(d)) for d in search_dirs if d.is_dir()]
    return Environment(
        loader=ChoiceLoader(loaders),
        autoescape=select_autoescape(enabled_extensions=("html", "xml"), default=False),
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _rewrite_html_assets(html_text: str, bundler: AssetBundler, source_file: Path) -> str:
    def _sub(match: re.Match[str]) -> str:
        prefix, url, suffix = match.group(1), match.group(2), match.group(3)
        new_url = bundler.bundle_media_url(url, source_file)
        return f"{prefix}{new_url}{suffix}"

    return _ATTR_SRC_RE.sub(_sub, html_text)


def render_slide_content(
    slide: SlideNode,
    slides_dir: Path,
    graph: PresentationGraph,
    config: PresentationConfig,
    bundler: AssetBundler,
    jinja_env: Environment,
) -> str:
    """Render a single slide into its inner HTML using the slideType template."""
    known_ids = set(graph.nodes.keys())
    context: dict[str, Any] = {
        "slide": slide,
        "config": config,
        "title": slide.display_title(),
    }

    if slide.slide_type == "markdown":
        assert slide.file is not None
        src_path = slides_dir / slide.file
        md_text = src_path.read_text(encoding="utf-8")
        context["html_content"] = render_markdown_slide(
            md_text,
            src_path,
            slide.id,
            known_ids,
            bundler,
            config=config,
            slide_title=slide.display_title(),
        )

    elif slide.slide_type == "svg":
        assert slide.file is not None
        src_path = slides_dir / slide.file
        context["svg_content"] = _strip_xml_decl(src_path.read_text(encoding="utf-8"))

    elif slide.slide_type == "html":
        assert slide.file is not None
        src_path = slides_dir / slide.file
        raw_html = src_path.read_text(encoding="utf-8")
        body_match = _BODY_RE.search(raw_html)
        fragment = body_match.group(1) if body_match else raw_html
        context["html_content"] = _rewrite_html_assets(fragment, bundler, src_path)

    elif slide.slide_type == "collada":
        assert slide.file is not None
        bundler.features.three = True
        src_path = slides_dir / slide.file
        dae_xml = src_path.read_text(encoding="utf-8")
        context["collada_b64"] = _b64(dae_xml)
        context["collada_filename"] = src_path.name

    elif slide.slide_type == "plantuml":
        assert slide.file is not None
        src_path = slides_dir / slide.file
        source_text = src_path.read_text(encoding="utf-8").strip()
        offline_svg = render_plantuml_offline_svg(source_text, config.rendering)
        if offline_svg is not None:
            context["inline_svg"] = offline_svg
        else:
            bundler.features.pako = True
            context["inline_svg"] = None
        context["diagram_source"] = source_text
        context["diagram_b64"] = _b64(source_text)

    elif slide.slide_type == "dot":
        assert slide.file is not None
        bundler.features.graphviz = True
        src_path = slides_dir / slide.file
        source_text = src_path.read_text(encoding="utf-8").strip()
        context["diagram_source"] = source_text
        context["diagram_b64"] = _b64(source_text)

    elif slide.slide_type == "mermaid":
        assert slide.file is not None
        bundler.features.mermaid = True
        src_path = slides_dir / slide.file
        source_text = src_path.read_text(encoding="utf-8").strip()
        context["diagram_source"] = source_text
        context["diagram_b64"] = _b64(source_text)

    elif slide.slide_type == "video":
        assert slide.file is not None
        src_path = slides_dir / slide.file
        context["video_html"] = render_video_figure(
            slide.file,
            bundler=bundler,
            source_file=src_path,
            options=dict(slide.extra_attrs),
            alt=slide.label,
            widget_id=f"ia-video-{slide.id}",
            is_dedicated_slide=True,
        )

    elif slide.slide_type == "python":
        assert slide.file is not None
        src_path = slides_dir / slide.file
        code = src_path.read_text(encoding="utf-8")
        context["html_content"] = execute_python_html(
            code,
            slide_id=slide.id,
            slide_title=slide.display_title(),
            source_file=src_path,
            slides_dir=slides_dir,
            presentation_dir=slides_dir.parent,
            config=config,
            bundler=bundler,
        )

    elif slide.slide_type == "navigation":
        context["nav_links"] = slide.nav_links
        context["nav_kind"] = slide.nav_kind or "overview"
        context["outgoing_links"] = [l for l in slide.nav_links if l.direction == "outgoing"]
        context["incoming_links"] = [l for l in slide.nav_links if l.direction == "incoming"]
        context["overview_links"] = [l for l in slide.nav_links if l.direction == "overview"]

    else:
        raise ValueError(f"Unsupported slideType '{slide.slide_type}' for slide '{slide.id}'.")

    template_name = f"slides/{slide.slide_type}.html.j2"
    template = jinja_env.get_template(template_name)
    return template.render(**context)
