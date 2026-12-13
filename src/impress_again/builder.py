"""End-to-end presentation builder and validator."""

from __future__ import annotations

import html as html_mod
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from impress_again.asset_bundler import AssetBundler, safe_inline_js
from impress_again.auto_layout import AutoPositionUpdate, auto_position_dots
from impress_again.config import load_presentation_config
from impress_again.dot_parser import (
    parse_dots_directory,
    resolve_coordinates,
    validate_graph,
)
from impress_again.markdown_renderer import (
    extract_internal_slide_links,
    extract_python_snippets,
)
from impress_again.models import (
    SUPPORTED_SLIDE_TYPES,
    PresentationConfig,
    PresentationGraph,
    SlideNode,
)
from impress_again.navigation import populate_navigation, serialize_navigation_graph
from impress_again.python_runner import check_python_syntax
from impress_again.slide_renderer import (
    create_jinja_env,
    render_slide_content,
    resolve_template_dirs,
)


@dataclass
class BuildResult:
    output_html: Path
    slide_count: int
    single_file: bool
    use_wasm: bool
    masking_mode: str
    navigation_mode: str


def _find_first_asset(search_dirs: list[Path], filename: str) -> Path | None:
    for directory in search_dirs:
        candidate = directory / filename
        if candidate.is_file():
            return candidate
    return None


def _render_slide_stub(node: SlideNode) -> str:
    """Return a valid starter stub file body for a missing slide of `node.slide_type`."""
    title = node.display_title()
    esc_html = html_mod.escape(title)
    esc_id = html_mod.escape(node.id)
    safe_dot_name = re.sub(r"[^A-Za-z0-9_]", "_", node.id) or "slide"
    if safe_dot_name[0].isdigit():
        safe_dot_name = f"s_{safe_dot_name}"
    esc_quote = title.replace("\\", "\\\\").replace('"', '\\"')

    if node.slide_type == "markdown":
        return f"# {title}\n\nTODO: Add content for `{node.id}`.\n"

    if node.slide_type == "svg":
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" width="800" height="500">\n'
            '  <rect width="800" height="500" rx="16" fill="#f5f7fa" stroke="#002654" stroke-width="2" />\n'
            f'  <text x="400" y="260" text-anchor="middle" font-family="sans-serif" font-size="32" fill="#002654">{esc_html}</text>\n'
            "</svg>\n"
        )

    if node.slide_type == "html":
        return (
            '<div class="ia-custom-html">\n'
            f"  <h2>{esc_html}</h2>\n"
            f"  <p>TODO: Add HTML content for <code>{esc_id}</code>.</p>\n"
            "</div>\n"
        )

    if node.slide_type == "plantuml":
        return f'@startuml\ntitle {title}\n"Start" -> "{esc_quote}": TODO\n@enduml\n'

    if node.slide_type == "dot":
        return (
            f"digraph {safe_dot_name} {{\n"
            "  rankdir=LR;\n"
            f'  start [label="{esc_quote}"];\n'
            '  next [label="TODO"];\n'
            "  start -> next;\n"
            "}\n"
        )

    if node.slide_type == "mermaid":
        return f'flowchart LR\n  A["{esc_quote}"] --> B["TODO"]\n'

    if node.slide_type == "collada":
        return (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">\n'
            "  <asset>\n"
            "    <unit name=\"meter\" meter=\"1\"/>\n"
            "    <up_axis>Y_UP</up_axis>\n"
            "  </asset>\n"
            "  <library_geometries>\n"
            '    <geometry id="tri-mesh" name="Triangle">\n'
            "      <mesh>\n"
            '        <source id="tri-positions">\n'
            '          <float_array id="tri-positions-array" count="9">0 1 0 -1 -1 0 1 -1 0</float_array>\n'
            "          <technique_common>\n"
            '            <accessor source="#tri-positions-array" count="3" stride="3">\n'
            '              <param name="X" type="float"/>\n'
            '              <param name="Y" type="float"/>\n'
            '              <param name="Z" type="float"/>\n'
            "            </accessor>\n"
            "          </technique_common>\n"
            "        </source>\n"
            '        <vertices id="tri-vertices">\n'
            '          <input semantic="POSITION" source="#tri-positions"/>\n'
            "        </vertices>\n"
            '        <triangles count="1">\n'
            '          <input semantic="VERTEX" source="#tri-vertices" offset="0"/>\n'
            "          <p>0 1 2</p>\n"
            "        </triangles>\n"
            "      </mesh>\n"
            "    </geometry>\n"
            "  </library_geometries>\n"
            "  <library_visual_scenes>\n"
            '    <visual_scene id="Scene" name="Scene">\n'
            '      <node id="Triangle" name="Triangle">\n'
            '        <instance_geometry url="#tri-mesh"/>\n'
            "      </node>\n"
            "    </visual_scene>\n"
            "  </library_visual_scenes>\n"
            "  <scene>\n"
            '    <instance_visual_scene url="#Scene"/>\n'
            "  </scene>\n"
            "</COLLADA>\n"
        )

    if node.slide_type == "python":
        return (
            '"""Dynamic HTML slide generated with Python."""\n\n'
            "def render(ctx):\n"
            f'    title = ctx["escape_html"]("{esc_quote}")\n'
            '    return f"""\n'
            '<div class="ia-custom-html">\n'
            "  <h2>{title}</h2>\n"
            f'  <p>TODO: Generate dynamic HTML for <code>{esc_id}</code>.</p>\n'
            "</div>\n"
            '"""\n'
        )

    return f"# {title}\n"


def create_missing_slide_files(
    graph: PresentationGraph, presentation_dir: Path
) -> list[Path]:
    """Create starter stub files under `slides/` for any missing slide files declared in DOT."""
    slides_dir = (presentation_dir / "slides").resolve()
    created: list[Path] = []

    for node in graph.nodes.values():
        if node.slide_type == "navigation" or node.generated:
            continue
        if node.slide_type == "video":
            # Binary video files cannot be meaningfully scaffolded as text stubs
            continue
        if node.slide_type not in SUPPORTED_SLIDE_TYPES or not node.file:
            continue
        target_path = (slides_dir / node.file).resolve()
        try:
            target_path.relative_to(slides_dir)
        except ValueError:
            # Skip paths escaping slides/ (validation will handle or report errors)
            continue
        if target_path.is_file():
            continue
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(_render_slide_stub(node), encoding="utf-8")
        created.append(target_path)

    return created


def validate_presentation(
    presentation_dir: Path,
    *,
    create_missing: bool = False,
    created_files: list[Path] | None = None,
    auto_position: bool = False,
    layout: str = "layered3d",
    overwrite_positions: bool = False,
    positioned_slides: list[AutoPositionUpdate] | None = None,
) -> tuple[list[str], list[str]]:
    """Validate a presentation directory. Returns `(errors, warnings)`.

    When `create_missing` is True, missing slide files declared in `dots/*.dot`
    are scaffolded with type-appropriate starter stubs prior to validation.
    When `auto_position` is True, collision-free 3D coordinates are computed and
    persisted back into `dots/*.dot` for unpositioned slides (or all slides when
    `overwrite_positions=True`).
    """
    errors: list[str] = []
    warnings: list[str] = []

    try:
        config = load_presentation_config(presentation_dir)
    except Exception as exc:
        return [str(exc)], warnings

    try:
        resolve_template_dirs(presentation_dir, config)
    except Exception as exc:
        errors.append(str(exc))

    try:
        graph = parse_dots_directory(presentation_dir)
    except Exception as exc:
        errors.append(str(exc))
        return errors, warnings

    if create_missing:
        newly_created = create_missing_slide_files(graph, presentation_dir)
        if created_files is not None:
            created_files.extend(newly_created)

    if auto_position:
        try:
            updates = auto_position_dots(
                presentation_dir,
                graph,
                config,
                layout=layout,
                overwrite=overwrite_positions,
            )
            if positioned_slides is not None:
                positioned_slides.extend(updates)
        except Exception as exc:
            errors.append(f"Auto-positioning failed: {exc}")

    errors.extend(validate_graph(graph, config, presentation_dir))

    slides_dir = presentation_dir / "slides"
    known_ids = set(graph.nodes.keys())
    if config.navigation.mode in {"slides", "both"}:
        if config.navigation.generate_overview:
            known_ids.add("nav-overview")
        if config.navigation.generate_branch_hubs:
            for sid in graph.nodes:
                if len(graph.outgoing(sid)) >= 2:
                    known_ids.add(f"nav-branch-{sid}")

    # Check internal markdown links and Python snippet syntax
    for sid, node in graph.nodes.items():
        if node.slide_type == "markdown" and node.file:
            src_path = slides_dir / node.file
            if src_path.is_file():
                md_text = src_path.read_text(encoding="utf-8")
                for target_id in extract_internal_slide_links(md_text):
                    if target_id not in known_ids:
                        warnings.append(
                            f"Slide '{sid}' links to '#{target_id}', which is not a known slide ID."
                        )
                for idx, snippet in enumerate(extract_python_snippets(md_text), start=1):
                    syn_err = check_python_syntax(
                        snippet, f"{src_path} (python-html block #{idx})"
                    )
                    if syn_err:
                        errors.append(syn_err)
        elif node.slide_type == "python" and node.file:
            src_path = slides_dir / node.file
            if src_path.is_file():
                syn_err = check_python_syntax(src_path.read_text(encoding="utf-8"), str(src_path))
                if syn_err:
                    errors.append(syn_err)

    return errors, warnings


def build_presentation(
    presentation_dir: Path,
    output_dir: Path,
    *,
    single_file_override: bool | None = None,
    use_wasm_override: bool | None = None,
    allow_python_override: bool | None = None,
    embed_videos_override: bool | None = None,
    offline_plantuml_override: bool | None = None,
) -> BuildResult:
    """Build an impress.js presentation from `presentation_dir` into `output_dir`."""
    presentation_dir = presentation_dir.resolve()
    output_dir = output_dir.resolve()

    config: PresentationConfig = load_presentation_config(presentation_dir)
    if single_file_override is not None:
        config.single_file = single_file_override
    if use_wasm_override is not None:
        config.use_wasm = use_wasm_override
    if allow_python_override is not None:
        config.rendering.allow_python_snippets = allow_python_override
    if embed_videos_override is not None:
        config.rendering.embed_videos = embed_videos_override
    if offline_plantuml_override is not None:
        config.rendering.plantuml_offline = offline_plantuml_override

    graph: PresentationGraph = parse_dots_directory(presentation_dir)
    errors = validate_graph(graph, config, presentation_dir)
    if errors:
        raise ValueError("Presentation validation failed:\n- " + "\n- ".join(errors))

    resolve_coordinates(graph, config)
    populate_navigation(graph, config)

    search_dirs, _ = resolve_template_dirs(presentation_dir, config)
    jinja_env = create_jinja_env(search_dirs)

    output_dir.mkdir(parents=True, exist_ok=True)
    slides_dir = presentation_dir / "slides"

    bundler = AssetBundler(
        slides_dir=slides_dir,
        output_dir=output_dir,
        single_file=config.single_file,
        use_wasm=config.use_wasm,
        embed_videos=config.rendering.embed_videos,
    )

    ordered_slides = graph.ordered_slides(config.first_slide)
    for slide in ordered_slides:
        slide.rendered_html = render_slide_content(
            slide=slide,
            slides_dir=slides_dir,
            graph=graph,
            config=config,
            bundler=bundler,
            jinja_env=jinja_env,
        )

    vendor_assets = bundler.collect_vendor_assets()

    # Load presentation theme CSS and runtime JS (respecting overrides)
    theme_css_path = _find_first_asset(search_dirs, "style.css")
    runtime_js_path = _find_first_asset(search_dirs, "runtime.js")

    theme_css_inline = ""
    theme_css_href = ""
    runtime_js_inline = ""
    runtime_js_src = ""

    if theme_css_path is not None:
        if config.single_file:
            theme_css_inline = theme_css_path.read_text(encoding="utf-8")
        else:
            dest = output_dir / "assets" / "style.css"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(theme_css_path, dest)
            theme_css_href = "assets/style.css"

    if runtime_js_path is not None:
        if config.single_file:
            runtime_js_inline = safe_inline_js(runtime_js_path.read_text(encoding="utf-8"))
        else:
            dest = output_dir / "assets" / "runtime.js"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(runtime_js_path, dest)
            runtime_js_src = "assets/runtime.js"

    nav_graph = serialize_navigation_graph(graph, ordered_slides, config)
    nav_graph_json = safe_inline_js(json.dumps(nav_graph, ensure_ascii=False))

    pres_template = jinja_env.get_template("presentation.html.j2")
    rendered_doc = pres_template.render(
        config=config,
        slides=ordered_slides,
        nav_graph_json=nav_graph_json,
        vendor=vendor_assets,
        theme_css_inline=theme_css_inline,
        theme_css_href=theme_css_href,
        runtime_js_inline=runtime_js_inline,
        runtime_js_src=runtime_js_src,
    )

    output_html = output_dir / "index.html"
    output_html.write_text(rendered_doc, encoding="utf-8")

    return BuildResult(
        output_html=output_html,
        slide_count=len(ordered_slides),
        single_file=config.single_file,
        use_wasm=config.use_wasm,
        masking_mode=config.masking.mode,
        navigation_mode=config.navigation.mode,
    )
