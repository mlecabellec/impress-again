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


def test_relative_rotation_chain_across_unrotated_edges(tmp_path: Path) -> None:
    """Relative rotations must propagate even across intermediate edges without drx/dry/drz."""
    (tmp_path / "dots").mkdir()
    (tmp_path / "slides").mkdir()
    for name in ("a.md", "b.md", "c.md", "d.md", "e.md", "anchor.md", "child.md"):
        (tmp_path / "slides" / name).write_text(f"# {name}\n", encoding="utf-8")

    (tmp_path / "dots" / "main.dot").write_text(
        """
digraph g {
  a [id="a", file="a.md", x=0, y=0, z=0];
  b [id="b", file="b.md"];
  c [id="c", file="c.md"];
  d [id="d", file="d.md"];
  e [id="e", file="e.md"];
  anchor [id="anchor", file="anchor.md", x=5000, y=0, z=0];
  child [id="child", file="child.md"];

  a -> b [dx=1400, dy=0, dz=0];
  b -> c [dx=1400, dy=0, dz=0, drz=30];
  c -> d [dx=1400, dy=0, dz=0];
  d -> e [dx=1400, dy=0, dz=0, drx=10, dry=-20, drz=15];
  anchor -> child [dx=1400, dy=0, dz=0, drz=90];
}
""",
        encoding="utf-8",
    )

    cfg = PresentationConfig(first_slide="a")
    graph = parse_dots_directory(tmp_path)
    resolve_coordinates(graph, cfg)

    assert (graph.nodes["a"].rx, graph.nodes["a"].ry, graph.nodes["a"].rz) == (0.0, 0.0, 0.0)
    assert (graph.nodes["b"].rx, graph.nodes["b"].ry, graph.nodes["b"].rz) == (0.0, 0.0, 0.0)
    assert (graph.nodes["c"].rx, graph.nodes["c"].ry, graph.nodes["c"].rz) == (0.0, 0.0, 30.0)
    # d inherits c's rotation along a positioned edge with no explicit delta
    assert (graph.nodes["d"].rx, graph.nodes["d"].ry, graph.nodes["d"].rz) == (0.0, 0.0, 30.0)
    # e accumulates relative rotation from d
    assert (graph.nodes["e"].rx, graph.nodes["e"].ry, graph.nodes["e"].rz) == (10.0, -20.0, 45.0)
    # Disconnected explicitly-positioned anchor without explicit rotation propagates drz=90
    assert (graph.nodes["child"].rx, graph.nodes["child"].ry, graph.nodes["child"].rz) == (0.0, 0.0, 90.0)


def test_relative_rotation_only_edge_on_positioned_target(tmp_path: Path) -> None:
    """An edge with only drz (no dx/dy/dz) still rotates a target that has explicit x/y/z."""
    (tmp_path / "dots").mkdir()
    (tmp_path / "slides").mkdir()
    for name in ("a.md", "b.md"):
        (tmp_path / "slides" / name).write_text(f"# {name}\n", encoding="utf-8")

    (tmp_path / "dots" / "main.dot").write_text(
        """
digraph g {
  a [id="a", file="a.md", x=0, y=0, z=0, rz=15];
  b [id="b", file="b.md", x=1400, y=0, z=0];
  a -> b [drz=45];
}
""",
        encoding="utf-8",
    )

    cfg = PresentationConfig(first_slide="a")
    graph = parse_dots_directory(tmp_path)
    resolve_coordinates(graph, cfg)

    assert (graph.nodes["b"].x, graph.nodes["b"].y, graph.nodes["b"].z) == (1400.0, 0.0, 0.0)
    assert (graph.nodes["b"].rx, graph.nodes["b"].ry, graph.nodes["b"].rz) == (0.0, 0.0, 60.0)
