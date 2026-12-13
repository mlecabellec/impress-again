"""Loader and validator for presentation.yaml files."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from impress_again.models import (
    MaskingConfig,
    NavigationConfig,
    PresentationConfig,
    RenderingConfig,
)


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def load_presentation_config(presentation_dir: Path) -> PresentationConfig:
    """Load and validate `<presentation_dir>/presentation.yaml`."""
    yaml_path = presentation_dir / "presentation.yaml"
    if not yaml_path.is_file():
        raise FileNotFoundError(f"Missing presentation configuration file: {yaml_path}")

    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError(f"{yaml_path} must contain a YAML mapping at top level.")

    # Navigation section (accepts either mapping or string shorthand)
    nav_raw = raw.get("navigation", {})
    if isinstance(nav_raw, str):
        nav_cfg = NavigationConfig(mode=nav_raw.strip().lower())
    elif isinstance(nav_raw, dict):
        nav_cfg = NavigationConfig(
            mode=str(nav_raw.get("mode", "widgets")).strip().lower(),
            generate_overview=_as_bool(nav_raw.get("generate_overview"), True),
            generate_branch_hubs=_as_bool(nav_raw.get("generate_branch_hubs"), True),
        )
    else:
        raise ValueError("Invalid 'navigation' configuration in presentation.yaml.")

    # Masking section (accepts either mapping or string shorthand)
    mask_raw = raw.get("masking", {})
    if isinstance(mask_raw, str):
        mask_cfg = MaskingConfig(mode=mask_raw.strip().lower())
    elif isinstance(mask_raw, dict):
        mask_cfg = MaskingConfig(
            mode=str(mask_raw.get("mode", "all")).strip().lower(),
            hops=int(mask_raw.get("hops", mask_raw.get("n", 2))),
        )
    else:
        raise ValueError("Invalid 'masking' configuration in presentation.yaml.")

    # Rendering section
    rend_raw = raw.get("rendering", {})
    if not isinstance(rend_raw, dict):
        raise ValueError("Invalid 'rendering' configuration in presentation.yaml.")
    rend_cfg = RenderingConfig(
        default_width=int(rend_raw.get("default_width", 1024)),
        default_height=int(rend_raw.get("default_height", 768)),
        transition_duration=int(rend_raw.get("transition_duration", 800)),
        perspective=int(rend_raw.get("perspective", 1000)),
        max_scale=float(rend_raw.get("max_scale", 2.0)),
        min_scale=float(rend_raw.get("min_scale", 0.25)),
        plantuml_server=str(
            rend_raw.get("plantuml_server", "https://www.plantuml.com/plantuml/svg")
        ).rstrip("/"),
        plantuml_offline=_as_bool(rend_raw.get("plantuml_offline"), False),
        plantuml_local_cmd=str(rend_raw.get("plantuml_local_cmd", "")).strip(),
        mermaid_theme=str(rend_raw.get("mermaid_theme", "dark")),
        grid_spacing_x=float(rend_raw.get("grid_spacing_x", 1400.0)),
        grid_spacing_y=float(rend_raw.get("grid_spacing_y", 1050.0)),
        allow_python_snippets=_as_bool(rend_raw.get("allow_python_snippets"), True),
        embed_videos=_as_bool(rend_raw.get("embed_videos"), False),
        code_highlight=_as_bool(rend_raw.get("code_highlight"), True),
        math=_as_bool(rend_raw.get("math"), True),
    )

    known_keys = {
        "title",
        "author",
        "description",
        "template",
        "first_slide",
        "firstSlide",
        "single_file",
        "singleFile",
        "use_wasm",
        "useWasm",
        "compile_wasm",
        "navigation",
        "masking",
        "rendering",
    }
    extra = {k: v for k, v in raw.items() if k not in known_keys}

    first_slide = str(raw.get("first_slide", raw.get("firstSlide", ""))).strip()
    single_file = _as_bool(raw.get("single_file", raw.get("singleFile")), False)
    use_wasm = _as_bool(
        raw.get("use_wasm", raw.get("useWasm", raw.get("compile_wasm"))), True
    )

    cfg = PresentationConfig(
        title=str(raw.get("title", presentation_dir.name)),
        author=str(raw.get("author", "")),
        description=str(raw.get("description", "")),
        template=str(raw.get("template", "default")),
        first_slide=first_slide,
        single_file=single_file,
        use_wasm=use_wasm,
        navigation=nav_cfg,
        masking=mask_cfg,
        rendering=rend_cfg,
        extra=extra,
    )
    cfg.validate()
    return cfg
