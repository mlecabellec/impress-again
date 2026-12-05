"""CLI tests for init, validate, build, help, and --version commands."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from impress_again.cli import main


def test_cli_init_validate_build_roundtrip(tmp_path: Path) -> None:
    runner = CliRunner()

    ver = runner.invoke(main, ["--version"])
    assert ver.exit_code == 0
    assert "impress-again" in ver.output

    deck_dir = tmp_path / "starter"
    res_init = runner.invoke(main, ["init", str(deck_dir), "--title", "CLI Demo"])
    assert res_init.exit_code == 0, res_init.output
    assert (deck_dir / "presentation.yaml").is_file()
    assert (deck_dir / "dots" / "main.dot").is_file()

    res_val = runner.invoke(main, ["validate", str(deck_dir)])
    assert res_val.exit_code == 0, res_val.output
    assert "is valid" in res_val.output

    out_dir = tmp_path / "built"
    res_build = runner.invoke(
        main, ["build", str(deck_dir), "-o", str(out_dir), "--single-file"]
    )
    assert res_build.exit_code == 0, res_build.output
    assert (out_dir / "index.html").is_file()
    assert "single-file" in res_build.output


def test_cli_detailed_help_and_manual_topics() -> None:
    runner = CliRunner()

    top_help = runner.invoke(main, ["-h"])
    assert top_help.exit_code == 0
    assert "Project Layout:" in top_help.output
    assert "Examples:" in top_help.output

    build_help = runner.invoke(main, ["build", "--help"])
    assert build_help.exit_code == 0
    assert "--single-file" in build_help.output
    assert "--wasm" in build_help.output

    full_manual = runner.invoke(main, ["help"])
    assert full_manual.exit_code == 0
    for section in (
        "PRESENTATION.YAML REFERENCE",
        "DOT GRAPH TOPOLOGY",
        "SUPPORTED SLIDE TYPES",
        "MARKDOWN SLIDE EXTENSIONS",
        "DYNAMIC SLIDE MASKING",
        "JINJA2 TEMPLATE OVERRIDE",
        "QUICKSTART EXAMPLES",
    ):
        assert section in full_manual.output

    topic_md = runner.invoke(main, ["help", "markdown"])
    assert topic_md.exit_code == 0
    assert "csv-table" in topic_md.output
    assert "d3-wordcloud" in topic_md.output


def test_cli_validate_create_missing_slides(tmp_path: Path) -> None:
    runner = CliRunner()
    deck_dir = tmp_path / "deck"
    (deck_dir / "dots").mkdir(parents=True)
    (deck_dir / "slides").mkdir(parents=True)

    (deck_dir / "presentation.yaml").write_text(
        'title: "Stub Test"\nfirst_slide: "intro"\n',
        encoding="utf-8",
    )
    # Keep intro.md pre-existing to verify it is NOT overwritten
    (deck_dir / "slides" / "intro.md").write_text("# Keep Me\n", encoding="utf-8")

    (deck_dir / "dots" / "main.dot").write_text(
        """
digraph presentation {
  intro [id="intro", label="Intro", file="intro.md", slideType="markdown", x=0, y=0, z=0];
  nested_md [id="nested_md", label="Nested Markdown", file="section/note.md", slideType="markdown"];
  vec [id="vec", label="Vector Graphic", file="diagram.svg", slideType="svg"];
  page [id="page", label="Custom HTML", file="widget.html", slideType="html"];
  seq [id="seq", label="Sequence", file="flow.puml", slideType="plantuml"];
  topo [id="topo", label="Topology", file="graph.dot", slideType="dot"];
  mmd [id="mmd", label="Mermaid Flow", file="chart.mmd", slideType="mermaid"];
  model [id="model", label="3D Model", file="scene.dae", slideType="collada"];

  intro -> nested_md [dx=1400, dy=0, dz=0];
  nested_md -> vec [dx=1400, dy=0, dz=0];
  vec -> page [dx=1400, dy=0, dz=0];
  page -> seq [dx=1400, dy=0, dz=0];
  seq -> topo [dx=1400, dy=0, dz=0];
  topo -> mmd [dx=1400, dy=0, dz=0];
  mmd -> model [dx=1400, dy=0, dz=0];
}
""",
        encoding="utf-8",
    )

    # Without --create-missing, validation fails with missing file errors
    res_fail = runner.invoke(main, ["validate", str(deck_dir)])
    assert res_fail.exit_code == 1
    assert "missing source file" in res_fail.output

    # With --create-missing, all missing files are scaffolded and validation succeeds
    res_create = runner.invoke(main, ["validate", str(deck_dir), "--create-missing"])
    assert res_create.exit_code == 0, res_create.output
    assert "is valid" in res_create.output
    assert "CREATED:" in res_create.output

    # Existing slide must remain untouched
    assert (deck_dir / "slides" / "intro.md").read_text(encoding="utf-8") == "# Keep Me\n"

    # All declared missing files must exist with appropriate content
    assert "# Nested Markdown" in (deck_dir / "slides" / "section" / "note.md").read_text(encoding="utf-8")
    assert "<svg " in (deck_dir / "slides" / "diagram.svg").read_text(encoding="utf-8")
    assert "<h2>Custom HTML</h2>" in (deck_dir / "slides" / "widget.html").read_text(encoding="utf-8")
    assert "@startuml" in (deck_dir / "slides" / "flow.puml").read_text(encoding="utf-8")
    assert "digraph topo" in (deck_dir / "slides" / "graph.dot").read_text(encoding="utf-8")
    assert "flowchart LR" in (deck_dir / "slides" / "chart.mmd").read_text(encoding="utf-8")
    assert "<COLLADA " in (deck_dir / "slides" / "scene.dae").read_text(encoding="utf-8")

    # Built presentation succeeds cleanly with all generated stubs
    out_dir = tmp_path / "out"
    res_build = runner.invoke(main, ["build", str(deck_dir), "-o", str(out_dir)])
    assert res_build.exit_code == 0, res_build.output
    assert (out_dir / "index.html").is_file()
