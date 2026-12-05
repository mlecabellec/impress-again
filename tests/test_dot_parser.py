"""Unit tests for DOT parsing, multi-file merging, and 3D coordinate resolution."""

from __future__ import annotations

from pathlib import Path

from impress_again.dot_parser import (
    parse_dots_directory,
    resolve_coordinates,
    validate_graph,
)
from impress_again.models import PresentationConfig


def test_multi_dot_merge_relative_and_fallback(tmp_path: Path) -> None:
    (tmp_path / "dots").mkdir()
    (tmp_path / "slides").mkdir()
    for name in ("a.md", "b.md", "c.md", "d.md"):
        (tmp_path / "slides" / name).write_text(f"# {name}\n", encoding="utf-8")

    (tmp_path / "dots" / "01.dot").write_text(
        """
digraph g1 {
  n1 [id="start", label="Start", file="a.md", slideType="markdown", x=100, y=200, z=0, rx=0, ry=0, rz=10];
  n2 [id="step2", label="Step 2", file="b.md", slideType="markdown", alpha=0.8];
  n1 -> n2 [label="Next", dx=1000, dy=500, dz=-100, drx=5, dry=10, drz=15];
}
""",
        encoding="utf-8",
    )
    (tmp_path / "dots" / "02.dot").write_text(
        """
digraph g2 {
  step2 [id="step2"];
  fixed [id="fixed", label="Fixed", file="c.md", x=5000, y=5000, z=500, rx=45, ry=0, rz=0];
  orphan [id="orphan", label="Orphan", file="d.md"];
  step2 -> fixed [dx=10, dy=10, dz=10, drx=99];
  fixed -> orphan;
}
""",
        encoding="utf-8",
    )

    cfg = PresentationConfig(first_slide="start")
    graph = parse_dots_directory(tmp_path)
    errors = validate_graph(graph, cfg, tmp_path)
    assert errors == []

    resolve_coordinates(graph, cfg)

    # Start keeps explicit position/rotation
    s = graph.nodes["start"]
    assert (s.x, s.y, s.z) == (100.0, 200.0, 0.0)
    assert (s.rx, s.ry, s.rz) == (0.0, 0.0, 10.0)

    # Step2 inherits relative offsets from start
    s2 = graph.nodes["step2"]
    assert (s2.x, s2.y, s2.z) == (1100.0, 700.0, -100.0)
    assert (s2.rx, s2.ry, s2.rz) == (5.0, 10.0, 25.0)
    assert s2.alpha == 0.8

    # Fixed node ignores incoming relative dx/dy/dz/drx because explicit coords/rotations exist
    fx = graph.nodes["fixed"]
    assert (fx.x, fx.y, fx.z) == (5000.0, 5000.0, 500.0)
    assert fx.rx == 45.0

    # Orphan gets deterministic fallback placement below existing max_y (5000 + grid_spacing_y)
    orp = graph.nodes["orphan"]
    assert orp.y is not None and orp.y > 5000.0


def test_validate_catches_missing_slide_file(tmp_path: Path) -> None:
    (tmp_path / "dots").mkdir()
    (tmp_path / "slides").mkdir()
    (tmp_path / "dots" / "main.dot").write_text(
        'digraph g { s1 [id="s1", file="missing.md", slideType="markdown"]; }',
        encoding="utf-8",
    )
    cfg = PresentationConfig(first_slide="s1")
    graph = parse_dots_directory(tmp_path)
    errors = validate_graph(graph, cfg, tmp_path)
    assert any("missing.md" in e for e in errors)
