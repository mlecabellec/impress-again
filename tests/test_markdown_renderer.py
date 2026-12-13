"""Unit tests for Markdown slide rendering and embedded extensions."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from bs4 import BeautifulSoup

from impress_again.asset_bundler import AssetBundler
from impress_again.markdown_renderer import render_markdown_slide


def test_markdown_embeds_all_extensions(tmp_path: Path) -> None:
    slides = tmp_path / "slides"
    slides.mkdir()
    (slides / "chart.csv").write_text("Month,Sales\nJan,10\nFeb,25\n", encoding="utf-8")
    (slides / "tags.yaml").write_text("Alpha: 40\nBeta: 20\n", encoding="utf-8")
    (slides / "icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><circle r="5"/></svg>', encoding="utf-8"
    )
    (slides / "clip.mp4").write_bytes(b"\x00\x00\x00\x18ftypisom")
    md_file = slides / "slide.md"

    md_text = """# Demo

```plantuml
@startuml
A -> B
@enduml
```

```mermaid
graph TD
  A --> B
```

```dot
digraph { X -> Y; }
```

```csv-table
file: chart.csv
pageSize: 2
```

```d3-bar
file: chart.csv
x: Month
y: Sales
```

```d3-line
Month,Sales
Jan,1
Feb,2
```

```d3-wordcloud
file: tags.yaml
```

```d3
d3.select(container).append("svg");
```

![Icon](icon.svg)
![Clip](clip.mp4)
[Go Next](#target-slide)
"""
    bundler = AssetBundler(
        slides_dir=slides, output_dir=tmp_path / "out", single_file=True, use_wasm=True
    )
    rendered = render_markdown_slide(
        md_text, md_file, "s1", {"s1", "target-slide"}, bundler
    )
    soup = BeautifulSoup(rendered, "html.parser")

    assert soup.select_one(".ia-plantuml") is not None
    assert soup.select_one(".ia-mermaid") is not None
    assert soup.select_one(".ia-graphviz") is not None

    table_div = soup.select_one(".ia-csv-table")
    assert table_div is not None
    table_cfg = json.loads(base64.b64decode(table_div["data-config-b64"]).decode("utf-8"))
    assert table_cfg["headers"] == ["Month", "Sales"]
    assert len(table_cfg["rows"]) == 2

    assert soup.select_one(".ia-d3-bar") is not None
    assert soup.select_one(".ia-d3-line") is not None
    assert soup.select_one(".ia-d3-wordcloud") is not None
    assert soup.select_one(".ia-d3-custom") is not None
    assert soup.select_one("figure.ia-svg svg circle") is not None

    video_el = soup.select_one("figure.ia-video video")
    assert video_el is not None
    assert video_el["src"].startswith("assets/media/")
    assert (tmp_path / "out" / video_el["src"]).is_file()

    link = soup.select_one('a.ia-slide-link[data-slide-target="target-slide"]')
    assert link is not None

    # Verify feature tracking flags were toggled
    assert bundler.features.pako is True
    assert bundler.features.mermaid is True
    assert bundler.features.graphviz is True
    assert bundler.features.d3 is True
    assert bundler.features.d3_cloud is True
