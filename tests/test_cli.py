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
