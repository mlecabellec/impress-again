"""Integration tests building and verifying all 3 test presentations."""

from __future__ import annotations

import json
from pathlib import Path

from bs4 import BeautifulSoup

from impress_again.builder import build_presentation, validate_presentation

PRESENTATIONS_ROOT = Path(__file__).parent / "presentations"


def test_presentation_01_markdown_and_data_multifile_and_singlefile(tmp_path: Path) -> None:
    pres_dir = PRESENTATIONS_ROOT / "01_markdown_and_data"
    errors, warnings = validate_presentation(pres_dir)
    assert errors == []
    assert warnings == []

    # 1. Multi-file build (default from presentation.yaml)
    out_multi = tmp_path / "p01_multi"
    res = build_presentation(pres_dir, out_multi)
    assert res.output_html.is_file()
    assert res.single_file is False
    assert res.use_wasm is True
    assert res.masking_mode == "hops"
    assert res.navigation_mode == "both"

    soup = BeautifulSoup(res.output_html.read_text(encoding="utf-8"), "html.parser")
    impress_root = soup.select_one("#impress")
    assert impress_root is not None
    assert int(impress_root["data-width"]) > 1080
    assert int(impress_root["data-height"]) > 780
    assert impress_root["data-masking-mode"] == "hops"
    assert impress_root["data-masking-hops"] == "2"

    # Expected slides + auto-generated navigation slides
    step_ids = [s["id"] for s in soup.select("#impress .step")]
    assert step_ids[0] == "intro"
    for expected in ("intro", "diagrams", "data-table", "charts", "word-cloud", "nav-overview", "nav-branch-intro"):
        assert expected in step_ids

    # Check Markdown widgets rendered
    assert soup.select_one("#diagrams .ia-plantuml") is not None
    assert soup.select_one("#diagrams .ia-mermaid") is not None
    assert soup.select_one("#diagrams .ia-graphviz") is not None
    assert soup.select_one("#data-table .ia-csv-table") is not None
    assert soup.select_one("#charts .ia-d3-bar") is not None
    assert soup.select_one("#charts .ia-d3-line") is not None
    assert soup.select_one("#word-cloud .ia-d3-wordcloud") is not None
    assert soup.select_one("#word-cloud .ia-d3-custom") is not None
    assert soup.select_one("#intro figure.ia-svg svg") is not None
    assert soup.select_one("#intro figure.ia-video video") is not None
    assert soup.select_one("#ia-nav-hud") is not None

    # External vendor & WASM files exist on disk
    assert (out_multi / "assets" / "vendor" / "impress.js").is_file()
    assert (out_multi / "assets" / "vendor" / "d3.min.js").is_file()
    assert (out_multi / "assets" / "vendor" / "d3.layout.cloud.js").is_file()
    assert (out_multi / "assets" / "vendor" / "mermaid.min.js").is_file()
    assert (out_multi / "assets" / "vendor" / "graphviz-wasm.min.js").is_file()
    assert (out_multi / "assets" / "vendor" / "pako_deflate.min.js").is_file()
    assert (out_multi / "assets" / "vendor" / "graph_mask.wasm").is_file()

    # 2. Single-file override embeds CSS/JS/WASM/PNG, while keeping video external in assets/media/
    out_single = tmp_path / "p01_single"
    res_single = build_presentation(pres_dir, out_single, single_file_override=True)
    assert res_single.single_file is True
    single_soup = BeautifulSoup(res_single.output_html.read_text(encoding="utf-8"), "html.parser")
    assert single_soup.select("script[src]") == []
    assert single_soup.select('link[rel="stylesheet"]') == []
    intro_video_src = single_soup.select_one("#intro video")["src"]
    assert intro_video_src.startswith("assets/media/")
    assert (out_single / intro_video_src).is_file()
    assert any(
        img["src"].startswith("data:image/png;base64,")
        for img in single_soup.select("#intro img")
    )
    # Check new advanced-features slide rendered all new extensions
    assert single_soup.select_one("#advanced-features .ia-columns") is not None
    assert single_soup.select_one("#advanced-features .ia-python-html .ia-kpi-box") is not None
    assert single_soup.select_one("#advanced-features .ia-code-block .ia-codehilite .hll") is not None
    assert single_soup.select_one("#advanced-features .ia-math-inline") is not None
    assert single_soup.select_one("#advanced-features .ia-math-display") is not None
    assert single_soup.select_one("#advanced-features .fragment") is not None
    assert single_soup.select_one("#advanced-features aside.ia-speaker-notes") is not None
    assert single_soup.select_one('#advanced-features .ia-video-player[data-ia-custom-player="true"]') is not None
    assert "katex" in res_single.output_html.read_text(encoding="utf-8").lower()

    # 3. Single-file with explicit embed_videos_override=True inlines MP4 as base64
    out_single_embed = tmp_path / "p01_single_embed"
    build_presentation(
        pres_dir, out_single_embed, single_file_override=True, embed_videos_override=True
    )
    embed_soup = BeautifulSoup((out_single_embed / "index.html").read_text(encoding="utf-8"), "html.parser")
    assert embed_soup.select_one("#intro video")["src"].startswith("data:video/mp4;base64,")


def test_presentation_02_multimedia_and_3d_single_file(tmp_path: Path) -> None:
    pres_dir = PRESENTATIONS_ROOT / "02_multimedia_and_3d"
    errors, warnings = validate_presentation(pres_dir)
    assert errors == []
    assert warnings == []

    out_dir = tmp_path / "p02"
    res = build_presentation(pres_dir, out_dir)
    assert res.single_file is True
    assert res.masking_mode == "neighbors"
    assert res.navigation_mode == "widgets"
    assert res.slide_count == 8

    html_text = res.output_html.read_text(encoding="utf-8")
    soup = BeautifulSoup(html_text, "html.parser")

    # Zero external script/css refs in single-file mode
    assert soup.select("script[src]") == []
    assert soup.select('link[rel="stylesheet"]') == []

    # Verify all specialized slide types are present
    assert soup.select_one('#cover[data-slide-type="html"]') is not None
    assert soup.select_one('#schematic[data-slide-type="svg"] svg') is not None
    assert soup.select_one('#model3d[data-slide-type="collada"] .ia-collada-viewer') is not None
    assert soup.select_one('#puml-direct[data-slide-type="plantuml"] .ia-plantuml') is not None
    assert soup.select_one('#dot-direct[data-slide-type="dot"] .ia-graphviz') is not None
    assert soup.select_one('#mermaid-direct[data-slide-type="mermaid"] .ia-mermaid') is not None
    assert soup.select_one('#video-direct[data-slide-type="video"] video') is not None
    assert soup.select_one('#python-direct[data-slide-type="python"] .ia-custom-html') is not None
    # Video stays external in assets/media/ even in single-file mode
    vid_src = soup.select_one('#video-direct video')["src"]
    assert vid_src.startswith("assets/media/")
    assert (out_dir / vid_src).is_file()

    # Collada Three.js bundle & WASM graph mask are inlined
    assert "ColladaLoader" in html_text
    assert soup.select_one("#ia-wasm-graph-mask") is not None
    assert soup.select_one("#ia-nav-hud") is not None


def test_presentation_03_large_graph_navigation_and_override(tmp_path: Path) -> None:
    pres_dir = PRESENTATIONS_ROOT / "03_large_graph_navigation"
    errors, warnings = validate_presentation(pres_dir)
    assert errors == []
    assert warnings == []

    out_dir = tmp_path / "p03"
    res = build_presentation(pres_dir, out_dir)
    assert res.masking_mode == "active"
    assert res.navigation_mode == "slides"

    soup = BeautifulSoup(res.output_html.read_text(encoding="utf-8"), "html.parser")

    # Navigation mode == "slides" should NOT render floating HUD, SHOULD render nav slides
    assert soup.select_one("#ia-nav-hud") is None
    assert soup.select_one('#directory[data-slide-type="navigation"]') is not None
    assert soup.select_one('#nav-overview[data-slide-type="navigation"]') is not None
    assert soup.select_one('#nav-branch-hub[data-slide-type="navigation"]') is not None

    # Local template override applied to Markdown slides
    assert soup.select_one("#hub .ia-custom-override") is not None

    # Verify multi-DOT merged graph JSON & CSR
    graph_json = json.loads(soup.select_one("#ia-nav-graph").text)
    node_ids = {n["id"] for n in graph_json["nodes"]}
    for expected in ("hub", "track-a1", "track-a3", "track-b1", "track-b3", "track-c2", "appendix-1", "appendix-2"):
        assert expected in node_ids
    assert len(graph_json["csr"]["offsets"]) == len(graph_json["csr"]["ids"]) + 1

    # Verify --no-wasm override omits embedded WASM payload
    out_nowasm = tmp_path / "p03_nowasm"
    res_nw = build_presentation(pres_dir, out_nowasm, use_wasm_override=False)
    assert res_nw.use_wasm is False
    nw_soup = BeautifulSoup(res_nw.output_html.read_text(encoding="utf-8"), "html.parser")
    assert nw_soup.select_one("#ia-wasm-graph-mask") is None
    assert not (out_nowasm / "assets" / "vendor" / "graph_mask.wasm").exists()
