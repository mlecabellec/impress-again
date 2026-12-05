"""Command-line interface for impress-again (init, validate, build, serve)."""

from __future__ import annotations

from pathlib import Path

import click

from impress_again import __version__
from impress_again.builder import build_presentation, validate_presentation
from impress_again.server import serve_directory


@click.group()
@click.version_option(version=__version__, prog_name="impress-again")
def main() -> None:
    """impress-again — Autonomous impress.js presentation generator."""


@main.command()
@click.argument("directory", type=click.Path(path_type=Path))
@click.option("--title", default="My Presentation", help="Presentation title.")
def init(directory: Path, title: str) -> None:
    """Scaffold a starter presentation project in DIRECTORY."""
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


@main.command()
@click.argument("presentation_dir", type=click.Path(exists=True, file_okay=False, path_type=Path))
def validate(presentation_dir: Path) -> None:
    """Validate presentation.yaml, DOT graphs, slide assets, and links."""
    errors, warnings = validate_presentation(presentation_dir)
    for warn in warnings:
        click.echo(f"WARNING: {warn}", err=True)
    for err in errors:
        click.echo(f"ERROR: {err}", err=True)
    if errors:
        raise SystemExit(1)
    click.echo(f"Presentation '{presentation_dir}' is valid ({len(warnings)} warning(s)).")


@main.command()
@click.argument("presentation_dir", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option(
    "-o",
    "--output",
    "output_dir",
    type=click.Path(path_type=Path),
    default=None,
    help="Output directory (default: <presentation_dir>/dist).",
)
@click.option(
    "--single-file/--multi-file",
    "single_file",
    default=None,
    help="Override presentation.yaml single_file option.",
)
@click.option(
    "--wasm/--no-wasm",
    "use_wasm",
    default=None,
    help="Override presentation.yaml use_wasm option.",
)
def build(
    presentation_dir: Path,
    output_dir: Path | None,
    single_file: bool | None,
    use_wasm: bool | None,
) -> None:
    """Build an impress.js presentation from PRESENTATION_DIR."""
    target_out = output_dir if output_dir is not None else (presentation_dir / "dist")
    try:
        result = build_presentation(
            presentation_dir,
            target_out,
            single_file_override=single_file,
            use_wasm_override=use_wasm,
        )
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    mode_label = "single-file" if result.single_file else "multi-file"
    click.echo(
        f"Built {result.slide_count} slide(s) -> {result.output_html} "
        f"[{mode_label}, wasm={result.use_wasm}, masking={result.masking_mode}, nav={result.navigation_mode}]"
    )


@main.command()
@click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind address.")
@click.option("--port", default=8080, show_default=True, type=int, help="HTTP port.")
def serve(directory: Path, host: str, port: int) -> None:
    """Serve a built presentation directory over HTTP."""
    serve_directory(directory, host=host, port=port)


if __name__ == "__main__":
    main()
