"""Tests for 4-layer Markdown-native animations and built-in light theme."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from bs4 import BeautifulSoup

from impress_again.asset_bundler import AssetBundler
from impress_again.builder import build_presentation
from impress_again.markdown_renderer import render_markdown_slide


def test_markdown_four_layer_animations(tmp_path: Path) -> None:
    slides = tmp_path / "slides"
    slides.mkdir()
    (slides / "arch.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><circle id="c1" r="5"/><rect id="r1" width="10" height="10"/></svg>',
        encoding="utf-8",
    )
    md_file = slides / "anim.md"
    md_text = """# Animations

::: animate fade-up delay=200ms duration=600ms
<div id="hero">Hero Banner</div>
:::

::: incremental fade-left
- Alpha
- Beta
:::

::: fragment 2 zoom-in
Synced step 2
:::

```python {1-2 | 3 | all} linenos
a = 1
b = 2
c = a + b
```

::: svg-steps #c1 | #r1 | all
![Arch](arch.svg)
:::

```timeline
- target: "#hero"
  on: enter
  effect: pulse
  duration: 500
```
"""
    bundler = AssetBundler(
        slides_dir=slides, output_dir=tmp_path / "out", single_file=True, use_wasm=True
    )
    html_out = render_markdown_slide(md_text, md_file, "a1", {"a1"}, bundler)
    soup = BeautifulSoup(html_out, "html.parser")

    # Layer 1: incremental list & synced fragment
    inc_items = soup.select(".ia-incremental li.fragment.ia-frag-fade-left")
    assert len(inc_items) == 2
    synced = soup.select_one('.fragment.ia-frag-zoom-in[data-fragment-index="2"]')
    assert synced is not None

    # Layer 2: entrance animation
    anim = soup.select_one(".ia-anim.ia-anim-fade-up")
    assert anim is not None
    assert "--ia-delay: 200ms" in anim.get("style", "")
    assert "--ia-duration: 600ms" in anim.get("style", "")

    # Layer 3: stepped code focus & stepped SVG focus
    code_blk = soup.select_one(".ia-code-block[data-ia-code-steps]")
    assert code_blk is not None
    assert json.loads(code_blk["data-ia-code-steps"]) == [[1, 2], [3], []]
    assert len(code_blk.select('span[id^="ia-cl-"]')) >= 3

    svg_wrap = soup.select_one(".ia-svg-steps[data-ia-svg-steps]")
    assert svg_wrap is not None
    assert json.loads(svg_wrap["data-ia-svg-steps"]) == ["#c1", "#r1", "all"]
    assert svg_wrap.select_one("svg circle#c1") is not None

    # Layer 4: WAAPI timeline
    tl = soup.select_one(".ia-timeline[data-timeline-b64]")
    assert tl is not None
    entries = json.loads(base64.b64decode(tl["data-timeline-b64"]).decode("utf-8"))
    assert entries[0]["target"] == "#hero"
    assert entries[0]["effect"] == "pulse"


def test_builtin_light_theme_template(tmp_path: Path) -> None:
    deck = tmp_path / "light_deck"
    (deck / "dots").mkdir(parents=True)
    (deck / "slides").mkdir(parents=True)
    (deck / "presentation.yaml").write_text(
        'title: "Light Theme Test"\ntemplate: "light"\nfirst_slide: "s1"\nsingle_file: true\n',
        encoding="utf-8",
    )
    (deck / "slides" / "s1.md").write_text("# Light Slide\n", encoding="utf-8")
    (deck / "dots" / "main.dot").write_text(
        'digraph g { s1 [id="s1", file="s1.md", x=0, y=0, z=0]; }',
        encoding="utf-8",
    )

    out = tmp_path / "out"
    res = build_presentation(deck, out)
    html_text = res.output_html.read_text(encoding="utf-8")
    assert "Light Theme Overrides" in html_text
    assert "--ia-bg-top: #f1f5f9;" in html_text


def test_presentation_04_all_features_showcase_airgapped(tmp_path: Path) -> None:
    from impress_again.builder import validate_presentation

    pres_dir = Path(__file__).parent / "presentations" / "04_all_features_showcase"
    errors, warnings = validate_presentation(pres_dir)
    assert errors == []
    assert warnings == []

    out_dir = tmp_path / "p04"
    res = build_presentation(pres_dir, out_dir)
    assert res.single_file is True
    assert res.use_wasm is True

    html_text = res.output_html.read_text(encoding="utf-8")
    soup = BeautifulSoup(html_text, "html.parser")

    # 100% air-gapped: zero external scripts, stylesheets, or http(s) images
    assert soup.select("script[src]") == []
    assert soup.select('link[rel="stylesheet"]') == []
    assert not any(
        img.get("src", "").startswith(("http://", "https://")) for img in soup.select("img")
    )

    # Nested animations inside ::: columns rendered properly (no raw ::: left behind)
    anim_slide = soup.select_one("#animations")
    assert anim_slide is not None
    assert ":::" not in anim_slide.text
    assert anim_slide.select_one(".ia-columns .ia-incremental li.fragment.ia-frag-fade-left") is not None
    assert anim_slide.select_one('.ia-columns .fragment.ia-frag-zoom-in[data-fragment-index="1"]') is not None
    assert anim_slide.select_one('.ia-columns .fragment.ia-frag-highlight[data-fragment-index="1"]') is not None
    assert anim_slide.select_one(".ia-columns .ia-code-block[data-ia-code-steps]") is not None
    assert anim_slide.select_one(".ia-columns .ia-svg-steps[data-ia-svg-steps] svg") is not None
    assert anim_slide.select_one(".ia-anim.ia-anim-zoom-in") is not None
    assert anim_slide.select_one(".ia-timeline[data-timeline-b64]") is not None

    # All specialized slide types present
    for sel in (
        '#welcome[data-slide-type="markdown"]',
        '#slide-html[data-slide-type="html"]',
        '#slide-svg[data-slide-type="svg"] svg',
        '#slide-collada[data-slide-type="collada"] .ia-collada-viewer',
        '#slide-puml[data-slide-type="plantuml"] .ia-plantuml',
        '#slide-dot[data-slide-type="dot"] .ia-graphviz',
        '#slide-mermaid[data-slide-type="mermaid"] .ia-mermaid',
        '#slide-video[data-slide-type="video"] video',
        '#slide-python[data-slide-type="python"] .ia-custom-html',
        '#nav-overview[data-slide-type="navigation"]',
    ):
        assert soup.select_one(sel) is not None, f"Missing expected selector: {sel}"

    # Video files stay external in assets/media/ even in single-file mode
    for vid in soup.select("video[src]"):
        assert vid["src"].startswith("assets/media/")
        assert (out_dir / vid["src"]).is_file()
