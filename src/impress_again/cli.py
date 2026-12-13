"""Command-line interface for impress-again (init, validate, build, serve, help)."""

from __future__ import annotations

from pathlib import Path

import click

from impress_again import __version__
from impress_again.auto_layout import VALID_AUTO_LAYOUTS, AutoPositionUpdate
from impress_again.builder import build_presentation, validate_presentation
from impress_again.server import serve_directory, serve_with_watch

CONTEXT_SETTINGS = {
    "help_option_names": ["-h", "--help"],
    "max_content_width": 100,
}

HELP_TOPICS: dict[str, str] = {
    "yaml": """\
PRESENTATION.YAML REFERENCE
===========================
Required keys:
  first_slide: <slide-id>          Starting slide ID (must match a node in dots/*.dot)

Common keys:
  title: "Presentation Title"      HTML title & HUD header
  author: "Author Name"            HTML author metadata
  description: "Summary"           HTML description metadata
  template: "default"              Built-in theme name or path to custom template directory
  single_file: false               true -> embed CSS, JS, WASM (base64), media & data into index.html
  use_wasm: true                   true -> enable graph_mask.wasm + Graphviz WASM engines

Navigation section:
  navigation:
    mode: "both"                   slides | widgets | manual | both
    generate_overview: true        Auto-generate #nav-overview interactive graph map slide
    generate_branch_hubs: true     Auto-generate #nav-branch-<id> hub slides at multi-edge forks

Dynamic masking section (modified impress.js):
  masking:
    mode: "hops"                   all | active | neighbors | hops
    hops: 2                        Undirected graph hop radius N when mode == "hops"

Rendering section:
  rendering:
    default_width: 1024            Default slide width (px)
    default_height: 768            Default slide height (px)
    transition_duration: 800       Camera transition duration (ms)
    perspective: 1000              CSS 3D perspective (px)
    max_scale: 2.0                 Maximum zoom scale
    min_scale: 0.25                Minimum zoom scale
    plantuml_server: "https://www.plantuml.com/plantuml/svg"
    plantuml_offline: false        true -> render PlantUML via local CLI at build time (air-gapped)
    plantuml_local_cmd: ""         Optional custom local PlantUML command (e.g. "plantuml")
    mermaid_theme: "dark"          dark | default | forest | neutral
    grid_spacing_x: 1400           Fallback grid horizontal spacing (px)
    grid_spacing_y: 1050           Fallback grid vertical spacing (px)
    allow_python_snippets: true    Enable build-time Python HTML snippets (```python-html & .py slides)
    embed_videos: false            false -> keep videos in assets/media/ even in --single-file mode
    code_highlight: true           Enable build-time Pygments syntax highlighting
    math: true                     Enable offline vendored KaTeX math rendering ($...$ / $$...$$)
""",
    "dot": """\
DOT GRAPH TOPOLOGY (dots/*.dot)
===============================
All *.dot files in dots/ are merged in sorted filename order into one unified graph.

Node attributes:
  id="intro"                       Slide HTML id (defaults to DOT node name)
  label="Welcome"                  Slide title & navigation label
  file="intro.md"                  Source file relative to slides/ (optional for navigation slides)
  slideType="markdown"             markdown | svg | html | collada | plantuml | dot | mermaid | navigation
  x=0, y=0, z=0                    Absolute 3D coordinates (px)
  rx=0, ry=0, rz=0                 Absolute 3D rotations (degrees)
  width=1024, height=768           Slide dimensions (px)
  alpha=1.0                        Slide opacity (0.0 to 1.0)
  scale=1.0                        Slide scale multiplier

Edge attributes:
  label="Next Step"                Link label shown in navigation slides & HUD
  dx=1400, dy=0, dz=-200           Relative translation applied if target has no absolute x/y/z
  drx=0, dry=15, drz=0             Relative rotation applied if target has no absolute rx/ry/rz

Resolution rules:
  1. Explicit absolute coordinates on a target node always win.
  2. BFS from first_slide propagates relative dx/dy/dz/drx/dry/drz (first visited edge wins).
  3. Unpositioned nodes are placed automatically on a deterministic non-overlapping grid.
""",
    "slides": """\
SUPPORTED SLIDE TYPES
=====================
  markdown   (.md)          Rich Markdown with embedded diagrams, CSV tables, D3 charts, media, links
  svg        (.svg)         Inline vector SVG slide
  html       (.html/.htm)   Custom HTML fragment/page with local asset bundling
  collada    (.dae)         Interactive 3D Collada viewer via Three.js (ColladaLoader + OrbitControls)
  plantuml   (.puml)        Direct PlantUML diagram slide (client-side Pako encoder -> SVG)
  dot        (.dot/.gv)     Direct Graphviz diagram slide rendered via @hpcc-js/wasm-graphviz
  mermaid    (.mmd)         Direct Mermaid v11 diagram slide
  video      (.mp4/.webm)   Dedicated autonomous HTML5 video slide with embedded player controls
  python     (.py)          Build-time Python script dynamically returning HTML
  navigation (generated)    Interactive graph overview map & branch hub slides
""",
    "markdown": """\
MARKDOWN SLIDE EXTENSIONS
=========================
Fenced code blocks:
  ```plantuml     PlantUML diagram rendered as SVG via rendering.plantuml_server
  ```mermaid      Mermaid v11 diagram rendered client-side
  ```dot          Graphviz DOT diagram rendered client-side via WebAssembly
  ```csv-table    Interactive CSV table with paging, filtering, and column sorting
                  Supports `file: data/file.csv` or inline CSV after `---`
  ```d3           Custom D3.js script (receives container, d3, width, height)
  ```d3-bar       Pre-configured D3 bar chart from CSV (options: file, x, y, title, color, height)
  ```d3-line      Pre-configured D3 line chart from CSV (options: file, x, y, title, color, height)
  ```d3-wordcloud Pre-configured D3 word cloud from YAML (options: file, title, width, height)
  ```video        Autonomous HTML5 video player (options: src, poster, caption, layout, fit,
                  width, height, aspect, autoplay, loop, muted, controls, start, end, playback_rate)
  ```python-html  Build-time Python snippet rendering dynamic HTML (via render(ctx), html, or print)
  ```lang {2-4}   Build-time Pygments syntax highlighting with line focus, linenos, or stepped
                  groups: ```python {1-2 | 4-6 | all} linenos
  ```timeline     Declarative WAAPI animations (YAML list of target, on: enter|click:N, effect, duration)

Layouts, Animations, Notes & Math:
  ::: columns 2:1 ... ||| ... :::        Multi-column responsive grid layout
  ::: incremental [fade-left] ... :::    Auto-fragment every bullet in a list
  ::: fragment [step] [effect] ... :::   Step-by-step reveal (fade-in/up/left/right, zoom-in, highlight, strike, fade-out)
  ::: animate fade-up delay=200ms :::    Automatic entrance animation on slide enter
  ::: svg-steps #a | #b,#c | all :::     Step-by-step SVG / diagram element highlighting
  ::: notes ... :::                      Speaker notes shown in Presenter Console (press P)
  $E = mc^2$ / $$...$$                   Offline KaTeX math rendering (vendored JS/CSS/fonts)

Media & internal links:
  ![Caption](media/img.png)                      Raster image (copied or base64-inlined)
  ![Vector](media/diagram.svg)                   Inline SVG figure
  ![Demo](media/clip.mp4){width=80% autoplay}    Autonomous embedded HTML5 video player
  [Jump to Details](#details)                    Smooth impress().goto('details') slide link

Presenter Shortcuts:
  P (Presenter Console) | L (Laser Pointer) | D (Draw Overlay) | C (Clear Drawing) | Print (PDF)
""",
    "masking": """\
DYNAMIC SLIDE MASKING & WEBASSEMBLY
===================================
impress-again ships a modified copy of impress.js v2.0.0 with dynamic slide masking
to maintain smooth rendering performance on large decks:

  masking.mode = "all"             Display all slides
  masking.mode = "active"          Display only the active slide (0 hops)
  masking.mode = "neighbors"       Display active slide + directly connected slides (1 hop)
  masking.mode = "hops"            Display active slide + all slides within undirected distance <= N

When use_wasm: true, undirected BFS hop distances are computed by graph_mask.wasm
(with automatic pure-JS fallback). Masked slides receive .ia-masked (display: none)
and emit `impress-again:mask` / `impress-again:unmask` events to pause/resume
Three.js render loops and HTML5 videos.
""",
    "templates": """\
JINJA2 TEMPLATE OVERRIDE HIERARCHY
==================================
Templates resolve in the following priority order:
  1. <presentation_dir>/templates/
  2. Custom directory configured via `template:` in presentation.yaml
  3. Built-in presentation theme (templates/presentations/<name>/: "default", "light")
  4. Built-in default theme (templates/presentations/default/)
  5. Built-in slide templates (templates/slides/<slideType>.html.j2)

Override any presentation asset (presentation.html.j2, style.css, runtime.js)
or individual slide template (slides/markdown.html.j2, slides/collada.html.j2, etc.).
""",
    "examples": """\
QUICKSTART EXAMPLES
===================
  # Scaffold a starter presentation
  impress-again init my-deck --title "Architecture Overview"

  # Validate YAML, DOT graphs, referenced files, and internal slide links
  impress-again validate my-deck

  # Validate and auto-create starter stubs for any missing slide files declared in dots/*.dot
  impress-again validate my-deck --create-missing

  # Validate and auto-position unpositioned slides in 3D (layered3d | helix | sphere | grid3d)
  impress-again validate my-deck --auto-position --layout helix

  # Build multi-file presentation
  impress-again build my-deck -o build/my-deck

  # Build portable single-file offline HTML5 presentation (videos kept external by default)
  impress-again build my-deck -o build/my-deck-portable --single-file

  # Build air-gapped presentation with offline local PlantUML SVG rendering
  impress-again build my-deck -o build/my-deck-offline --single-file --offline-plantuml

  # Build with WebAssembly masking disabled (pure-JS BFS fallback)
  impress-again build my-deck -o build/my-deck-js --no-wasm

  # Serve locally for browser preview (or --watch a source project for live reload)
  impress-again serve build/my-deck --host 127.0.0.1 --port 8080
  impress-again serve my-deck --watch --port 8080
""",
}

MAIN_EPILOG = """\
\b
Project Layout:
  <presentation>/
    presentation.yaml   Configuration (template, first_slide, single_file, use_wasm, navigation, masking)
    dots/*.dot          One or more Graphviz DOT files defining slides and 3D navigation edges
    slides/*            Slide sources (.md, .svg, .html, .dae, .puml, .dot, .mmd) and local media/data
    templates/          Optional local Jinja2 presentation/slide template overrides

\b
Examples:
  impress-again init my-deck --title "My Talk"
  impress-again validate my-deck
  impress-again build my-deck -o build/my-deck --single-file
  impress-again serve build/my-deck --port 8080
  impress-again help [all|yaml|dot|slides|markdown|masking|templates|examples]
"""


@click.group(context_settings=CONTEXT_SETTINGS, epilog=MAIN_EPILOG)
@click.version_option(version=__version__, prog_name="impress-again")
def main() -> None:
    """impress-again — Autonomous impress.js 3D presentation generator.

    Generates standalone multi-file or single-file HTML5 presentations powered by
    impress.js from declarative YAML configuration, multi-file DOT topology graphs,
    and rich slide sources (Markdown, SVG, HTML, Collada 3D, PlantUML, DOT, Mermaid,
    and auto-generated Navigation slides).

    Run `impress-again help` for the full built-in reference manual, or
    `impress-again <command> --help` for command-specific options.
    """


@main.command(
    context_settings=CONTEXT_SETTINGS,
    epilog="Example:\n  impress-again init ./my-talk --title 'Q4 Architecture Review'",
)
@click.argument("directory", type=click.Path(path_type=Path))
@click.option("--title", default="My Presentation", show_default=True, help="Presentation title.")
def init(directory: Path, title: str) -> None:
    """Scaffold a starter presentation project in DIRECTORY.

    Creates presentation.yaml, dots/main.dot, and sample Markdown slides so you can
    validate and build immediately.
    """
    if directory.exists() and any(directory.iterdir()):
        raise click.ClickException(f"Target directory '{directory}' is not empty.")

    (directory / "dots").mkdir(parents=True, exist_ok=True)
    (directory / "slides").mkdir(parents=True, exist_ok=True)

    (directory / "presentation.yaml").write_text(
        f"""title: "{title}"
author: "Author"
template: "default"
first_slide: "intro"
single_file: false
use_wasm: true

navigation:
  mode: "both"
  generate_overview: true
  generate_branch_hubs: true

masking:
  mode: "hops"
  hops: 2

rendering:
  default_width: 1024
  default_height: 768
  transition_duration: 800
  plantuml_server: "https://www.plantuml.com/plantuml/svg"
  mermaid_theme: "dark"
""",
        encoding="utf-8",
    )

    (directory / "dots" / "main.dot").write_text(
        """digraph presentation {
  intro [
    id="intro",
    label="Welcome",
    file="intro.md",
    slideType="markdown",
    x=0, y=0, z=0
  ];
  details [
    id="details",
    label="Key Details",
    file="details.md",
    slideType="markdown"
  ];
  intro -> details [label="Next", dx=1400, dy=0, dz=0];
}
""",
        encoding="utf-8",
    )

    (directory / "slides" / "intro.md").write_text(
        f"""# {title}

Generated with **impress-again**.

- Graph-driven 3D layout via DOT files
- Dynamic slide masking with WebAssembly
- Rich embedded diagrams, tables, charts, and 3D models

[Jump to Key Details](#details)
""",
        encoding="utf-8",
    )

    (directory / "slides" / "details.md").write_text(
        """# Key Details

```mermaid
flowchart LR
  YAML[presentation.yaml] --> Engine[impress-again]
  DOT[dots/*.dot] --> Engine
  Slides[slides/*] --> Engine
  Engine --> Output[impress.js HTML5]
```

[Back to Welcome](#intro)
""",
        encoding="utf-8",
    )

    click.echo(f"Initialized starter presentation in {directory}")


@main.command(
    context_settings=CONTEXT_SETTINGS,
    epilog=(
        "\b\nExamples:\n"
        "  impress-again validate tests/presentations/01_markdown_and_data\n"
        "  impress-again validate ./my-deck --create-missing\n"
        "  impress-again validate ./my-deck --auto-position --layout layered3d"
    ),
)
@click.argument("presentation_dir", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option(
    "--create-missing",
    is_flag=True,
    default=False,
    help="Create starter stub files for any missing slide files declared in dots/*.dot before validating.",
)
@click.option(
    "--auto-position",
    is_flag=True,
    default=False,
    help="Compute collision-free 3D positions (x, y, z, rx, ry, rz) and persist them into dots/*.dot.",
)
@click.option(
    "--layout",
    type=click.Choice(VALID_AUTO_LAYOUTS, case_sensitive=False),
    default="layered3d",
    show_default=True,
    help="3D auto-positioning algorithm used with --auto-position.",
)
@click.option(
    "--overwrite-positions",
    is_flag=True,
    default=False,
    help="With --auto-position, recompute and overwrite coordinates even for already-positioned slides.",
)
def validate(
    presentation_dir: Path,
    create_missing: bool,
    auto_position: bool,
    layout: str,
    overwrite_positions: bool,
) -> None:
    """Validate presentation.yaml, DOT graphs, slide assets, and internal links.

    Exits with status 0 if valid (printing any warnings to stderr) or status 1 if
    blocking configuration, DOT, template, or missing-file errors are found.
    """
    created_files: list[Path] = []
    positioned_slides: list[AutoPositionUpdate] = []
    errors, warnings = validate_presentation(
        presentation_dir,
        create_missing=create_missing,
        created_files=created_files,
        auto_position=auto_position,
        layout=layout.lower(),
        overwrite_positions=overwrite_positions,
        positioned_slides=positioned_slides,
    )
    for path in created_files:
        click.echo(f"CREATED: {path}")
    for upd in positioned_slides:
        click.echo(
            f"POSITIONED: {upd.slide_id} -> ({upd.x:.1f}, {upd.y:.1f}, {upd.z:.1f}) "
            f"rot=({upd.rx:.1f}, {upd.ry:.1f}, {upd.rz:.1f}) [{upd.dot_file.name}]"
        )
    for warn in warnings:
        click.echo(f"WARNING: {warn}", err=True)
    for err in errors:
        click.echo(f"ERROR: {err}", err=True)
    if errors:
        raise SystemExit(1)
    click.echo(f"Presentation '{presentation_dir}' is valid ({len(warnings)} warning(s)).")


@main.command(
    context_settings=CONTEXT_SETTINGS,
    epilog=(
        "\b\nExamples:\n"
        "  impress-again build ./my-deck -o ./out\n"
        "  impress-again build ./my-deck -o ./out --single-file\n"
        "  impress-again build ./my-deck -o ./out --single-file --offline-plantuml\n"
        "  impress-again build ./my-deck -o ./out --multi-file --no-wasm"
    ),
)
@click.argument("presentation_dir", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option(
    "-o",
    "--output",
    "output_dir",
    type=click.Path(path_type=Path),
    default=None,
    help="Output directory for index.html and assets (default: <presentation_dir>/dist).",
)
@click.option(
    "--single-file/--multi-file",
    "single_file",
    default=None,
    help="Override presentation.yaml single_file mode (embed CSS/JS/WASM/media; videos stay external unless --embed-videos).",
)
@click.option(
    "--wasm/--no-wasm",
    "use_wasm",
    default=None,
    help="Override presentation.yaml use_wasm mode (enable or disable graph_mask.wasm engine).",
)
@click.option(
    "--allow-python/--no-python",
    "allow_python",
    default=None,
    help="Enable or disable build-time Python HTML snippet execution.",
)
@click.option(
    "--embed-videos/--external-videos",
    "embed_videos",
    default=None,
    help="In --single-file mode, inline videos as base64 (--embed-videos) or keep them in assets/media/ (--external-videos).",
)
@click.option(
    "--offline-plantuml/--remote-plantuml",
    "offline_plantuml",
    default=None,
    help="Render PlantUML diagrams at build time via local CLI for air-gapped HTML.",
)
def build(
    presentation_dir: Path,
    output_dir: Path | None,
    single_file: bool | None,
    use_wasm: bool | None,
    allow_python: bool | None,
    embed_videos: bool | None,
    offline_plantuml: bool | None,
) -> None:
    """Build an impress.js HTML5 presentation from PRESENTATION_DIR.

    Parses presentation.yaml and dots/*.dot, resolves 3D coordinates and navigation
    slides, renders all slide types via Jinja2 templates, and writes index.html
    (plus external assets when single_file is false) into OUTPUT_DIR.
    """
    target_out = output_dir if output_dir is not None else (presentation_dir / "dist")
    try:
        result = build_presentation(
            presentation_dir,
            target_out,
            single_file_override=single_file,
            use_wasm_override=use_wasm,
            allow_python_override=allow_python,
            embed_videos_override=embed_videos,
            offline_plantuml_override=offline_plantuml,
        )
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    mode_label = "single-file" if result.single_file else "multi-file"
    click.echo(
        f"Built {result.slide_count} slide(s) -> {result.output_html} "
        f"[{mode_label}, wasm={result.use_wasm}, masking={result.masking_mode}, nav={result.navigation_mode}]"
    )


@main.command(
    context_settings=CONTEXT_SETTINGS,
    epilog=(
        "\b\nExamples:\n"
        "  impress-again serve build/presentations/01_markdown_and_data --port 8080\n"
        "  impress-again serve tests/presentations/01_markdown_and_data --watch --port 8080"
    ),
)
@click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind address.")
@click.option("--port", default=8080, show_default=True, type=int, help="HTTP port.")
@click.option(
    "--watch",
    is_flag=True,
    default=False,
    help="Watch a presentation source directory, auto-rebuild on changes, and live-reload browsers.",
)
@click.option(
    "-o",
    "--output",
    "output_dir",
    type=click.Path(path_type=Path),
    default=None,
    help="Build output directory used with --watch (default: <directory>/dist).",
)
def serve(
    directory: Path,
    host: str,
    port: int,
    watch: bool,
    output_dir: Path | None,
) -> None:
    """Serve a built presentation directory over HTTP (or live-reload a source project with --watch)."""
    if watch:
        if not (directory / "presentation.yaml").is_file():
            raise click.ClickException(
                f"--watch requires a presentation source directory containing presentation.yaml: {directory}"
            )
        target_out = output_dir if output_dir is not None else (directory / "dist")
        serve_with_watch(
            directory,
            target_out,
            lambda: build_presentation(directory, target_out),
            host=host,
            port=port,
        )
    else:
        serve_directory(directory, host=host, port=port)


@main.command(
    name="help",
    context_settings=CONTEXT_SETTINGS,
    epilog=(
        "Available topics: all, yaml, dot, slides, markdown, masking, templates, examples\n"
        "Example:\n  impress-again help markdown"
    ),
)
@click.argument(
    "topic",
    required=False,
    default="all",
    type=click.Choice(["all", *HELP_TOPICS.keys()], case_sensitive=False),
)
def help_command(topic: str) -> None:
    """Display the detailed built-in reference manual (optionally filtered by TOPIC)."""
    selected = topic.lower()
    header = f"impress-again v{__version__} — Built-in Reference Manual\n" + ("=" * 54) + "\n"
    if selected == "all":
        body = "\n".join(HELP_TOPICS.values())
        click.echo(header + "\n" + body)
    else:
        click.echo(header + "\n" + HELP_TOPICS[selected])


if __name__ == "__main__":
    main()
