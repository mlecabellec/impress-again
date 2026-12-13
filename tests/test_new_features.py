"""Tests for video player, Python HTML snippets, auto-3D positioning, and modern authoring extensions."""

from __future__ import annotations

from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from click.testing import CliRunner

from impress_again.asset_bundler import AssetBundler
from impress_again.auto_layout import VALID_AUTO_LAYOUTS, compute_3d_layout
from impress_again.builder import build_presentation, validate_presentation
from impress_again.cli import main
from impress_again.dot_parser import parse_dots_directory
from impress_again.markdown_renderer import render_markdown_slide
from impress_again.models import PresentationConfig


def test_video_fence_and_inline_attrs_options(tmp_path: Path) -> None:
    slides = tmp_path / "slides"
    slides.mkdir()
    (slides / "demo.mp4").write_bytes(b"\x00\x00\x00\x18ftypisom")
    (slides / "poster.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    md_file = slides / "vid.md"

    md_text = """
```video
src: demo.mp4
poster: poster.png
caption: Product Walkthrough
layout: left
fit: cover
width: 70%
height: 360px
aspect: 16/9
autoplay: true
loop: true
muted: true
start: 2.5
end: 10
playback_rate: 1.5
```

![Inline Clip](demo.mp4){width=50% layout=right autoplay}
"""
    bundler = AssetBundler(
        slides_dir=slides, output_dir=tmp_path / "out", single_file=True, use_wasm=True
    )
    rendered = render_markdown_slide(md_text, md_file, "v1", {"v1"}, bundler)
    soup = BeautifulSoup(rendered, "html.parser")

    figs = soup.select("figure.ia-video")
    assert len(figs) == 2
    assert "ia-video-layout-left" in figs[0]["class"]
    assert "ia-video-layout-right" in figs[1]["class"]

    v0 = figs[0].select_one("video")
    assert v0 is not None
    assert v0["src"].startswith("assets/media/")
    assert v0["poster"].startswith("data:image/png;base64,")
    assert v0["data-ia-autoplay"] == "true"
    assert v0["data-ia-start"] == "2.5"
    assert v0["data-ia-end"] == "10"
    assert v0["data-ia-rate"] == "1.5"
    assert v0.has_attr("loop") and v0.has_attr("muted")
    assert figs[0].select_one('.ia-video-player[data-ia-custom-player="true"]') is not None
    assert figs[0].select_one("figcaption").text == "Product Walkthrough"

    v1 = figs[1].select_one("video")
    assert v1 is not None
    assert v1["data-ia-autoplay"] == "true"


def test_python_html_snippets_and_security_controls(tmp_path: Path) -> None:
    deck = tmp_path / "pydeck"
    (deck / "dots").mkdir(parents=True)
    (deck / "slides").mkdir(parents=True)
    (deck / "presentation.yaml").write_text('title: "PyDeck"\nfirst_slide: "s1"\n', encoding="utf-8")
    (deck / "slides" / "data.csv").write_text("k,v\nA,10\nB,20\n", encoding="utf-8")
    (deck / "slides" / "s1.md").write_text(
        """# Dynamic

```python-html
rows = read_csv("data.csv")
print("<ul class='dyn'>" + "".join(f"<li>{r['k']}={r['v']}</li>" for r in rows) + "</ul>")
```
""",
        encoding="utf-8",
    )
    (deck / "slides" / "s2.py").write_text(
        'def render(ctx):\n    return f"<p class=\'py-slide\'>Hello {ctx[\'slide_id\']}</p>"\n',
        encoding="utf-8",
    )
    (deck / "dots" / "main.dot").write_text(
        """digraph g {
  s1 [id="s1", file="s1.md", x=0, y=0, z=0];
  s2 [id="s2", file="s2.py", slideType="python"];
  s1 -> s2 [dx=1400, dy=0, dz=0];
}""",
        encoding="utf-8",
    )

    errors, warnings = validate_presentation(deck)
    assert errors == []

    out = tmp_path / "out"
    build_presentation(deck, out, single_file_override=True)
    soup = BeautifulSoup((out / "index.html").read_text(encoding="utf-8"), "html.parser")
    assert "A=10" in soup.select_one("#s1 .ia-python-html ul.dyn").text
    assert soup.select_one("#s2 p.py-slide").text == "Hello s2"

    # Disabling Python snippets blocks execution cleanly
    with pytest.raises(PermissionError):
        build_presentation(deck, tmp_path / "out_denied", allow_python_override=False)

    # Syntax errors are caught by validate without executing code
    (deck / "slides" / "s2.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
    errs, _ = validate_presentation(deck)
    assert any("Python syntax error" in e for e in errs)


@pytest.mark.parametrize("layout", VALID_AUTO_LAYOUTS)
def test_validate_auto_position_all_3d_layouts(tmp_path: Path, layout: str) -> None:
    deck = tmp_path / f"deck_{layout}"
    (deck / "dots").mkdir(parents=True)
    (deck / "slides").mkdir(parents=True)
    (deck / "presentation.yaml").write_text('title: "Auto3D"\nfirst_slide: "a"\n', encoding="utf-8")
    for sid in ("a", "b", "c", "d", "e"):
        (deck / "slides" / f"{sid}.md").write_text(f"# {sid}\n", encoding="utf-8")

    (deck / "dots" / "main.dot").write_text(
        """digraph g {
  a [id="a", file="a.md"];
  b [id="b", file="b.md"];
  c [id="c", file="c.md"];
  d [id="d", file="d.md"];
  e [id="e", file="e.md"];
  a -> b;
  a -> c;
  b -> d;
  c -> e;
}""",
        encoding="utf-8",
    )

    runner = CliRunner()
    res = runner.invoke(main, ["validate", str(deck), "--auto-position", "--layout", layout])
    assert res.exit_code == 0, res.output
    assert "POSITIONED:" in res.output

    # Re-parse DOT to verify coordinates were persisted
    graph = parse_dots_directory(deck)
    coords = set()
    for sid in ("a", "b", "c", "d", "e"):
        node = graph.nodes[sid]
        assert node.explicit_pos is True
        assert node.x is not None and node.y is not None and node.z is not None
        coords.add((node.x, node.y, node.z))
    # All 5 slides must have distinct 3D positions
    assert len(coords) == 5

    # Calling compute_3d_layout directly is deterministic
    cfg = PresentationConfig(first_slide="a")
    c1 = compute_3d_layout(graph, cfg, layout=layout)
    c2 = compute_3d_layout(graph, cfg, layout=layout)
    assert c1 == c2


def test_markdown_notes_fragments_columns_math_and_pygments(tmp_path: Path) -> None:
    slides = tmp_path / "slides"
    slides.mkdir()
    md_file = slides / "rich.md"
    md_text = """# Rich Slide

::: columns 2:1
Left column with inline math $a^2 + b^2 = c^2$.

```python {2} linenos
x = 1
y = x + 2
```
|||
Right column with display math:

$$\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}$$
:::

::: fragment zoom
Revealed on click!
:::

::: notes
Secret speaker note.
:::
"""
    bundler = AssetBundler(
        slides_dir=slides, output_dir=tmp_path / "out", single_file=True, use_wasm=True
    )
    rendered = render_markdown_slide(md_text, md_file, "r1", {"r1"}, bundler)
    soup = BeautifulSoup(rendered, "html.parser")

    cols = soup.select_one(".ia-columns")
    assert cols is not None
    assert "2fr 1fr" in cols.get("style", "")
    assert len(cols.select(".ia-col")) == 2
    assert soup.select_one(".ia-code-block .ia-codehilite .hll") is not None
    assert soup.select_one(".ia-code-block .linenos") is not None
    assert soup.select_one(".ia-math-inline") is not None
    assert soup.select_one(".ia-math-display") is not None
    assert soup.select_one(".fragment.ia-frag-zoom") is not None
    assert "Secret speaker note." in soup.select_one("aside.ia-speaker-notes").text
    assert bundler.features.katex is True
    assert bundler.features.pygments is True
