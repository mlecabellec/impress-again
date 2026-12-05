"""Unit tests for presentation.yaml loading and validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from impress_again.config import load_presentation_config


def test_load_minimal_config(tmp_path: Path) -> None:
    (tmp_path / "presentation.yaml").write_text("first_slide: intro\n", encoding="utf-8")
    cfg = load_presentation_config(tmp_path)
    assert cfg.first_slide == "intro"
    assert cfg.template == "default"
    assert cfg.single_file is False
    assert cfg.use_wasm is True
    assert cfg.masking.mode == "all"
    assert cfg.navigation.mode == "widgets"


def test_load_shorthand_and_full_config(tmp_path: Path) -> None:
    (tmp_path / "presentation.yaml").write_text(
        """
title: "Custom Deck"
first_slide: "s1"
single_file: true
use_wasm: false
navigation: "slides"
masking:
  mode: "hops"
  hops: 3
rendering:
  default_width: 1280
  default_height: 720
  plantuml_server: "http://localhost:8080/svg/"
custom_brand: "Acme"
""",
        encoding="utf-8",
    )
    cfg = load_presentation_config(tmp_path)
    assert cfg.title == "Custom Deck"
    assert cfg.single_file is True
    assert cfg.use_wasm is False
    assert cfg.navigation.mode == "slides"
    assert cfg.masking.mode == "hops"
    assert cfg.masking.hops == 3
    assert cfg.rendering.default_width == 1280
    assert cfg.rendering.plantuml_server == "http://localhost:8080/svg"
    assert cfg.extra["custom_brand"] == "Acme"


def test_invalid_masking_mode_raises(tmp_path: Path) -> None:
    (tmp_path / "presentation.yaml").write_text(
        "first_slide: s1\nmasking:\n  mode: unknown\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Invalid masking.mode"):
        load_presentation_config(tmp_path)


def test_missing_first_slide_raises(tmp_path: Path) -> None:
    (tmp_path / "presentation.yaml").write_text("title: Missing Start\n", encoding="utf-8")
    with pytest.raises(ValueError, match="first_slide"):
        load_presentation_config(tmp_path)
