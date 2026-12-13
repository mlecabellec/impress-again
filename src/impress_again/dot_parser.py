"""Multi-DOT graph parser, merger, and 3D coordinate/rotation solver."""

from __future__ import annotations

import math
from collections import deque
from pathlib import Path

import pydot

from impress_again.models import (
    SUPPORTED_SLIDE_TYPES,
    PresentationConfig,
    PresentationGraph,
    SlideEdge,
    SlideNode,
)

_EXTENSION_TO_SLIDE_TYPE = {
    ".md": "markdown",
    ".markdown": "markdown",
    ".svg": "svg",
    ".html": "html",
    ".htm": "html",
    ".dae": "collada",
    ".puml": "plantuml",
    ".plantuml": "plantuml",
    ".pu": "plantuml",
    ".dot": "dot",
    ".gv": "dot",
    ".mmd": "mermaid",
    ".mermaid": "mermaid",
    ".mp4": "video",
    ".webm": "video",
    ".ogv": "video",
    ".ogg": "video",
    ".mov": "video",
    ".py": "python",
}

_PSEUDO_NODES = {"node", "edge", "graph", '"\\n"', "\\n"}


def _unquote(value: object) -> str:
    text = str(value).strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "'"}:
        text = text[1:-1]
    return text.replace('\\"', '"').replace("\\n", "\n")


def _parse_float(attrs: dict[str, str], *keys: str) -> float | None:
    for key in keys:
        if key in attrs and attrs[key] != "":
            return float(attrs[key])
    return None


def _parse_int(attrs: dict[str, str], *keys: str) -> int | None:
    for key in keys:
        if key in attrs and attrs[key] != "":
            return int(round(float(attrs[key])))
    return None


def _infer_slide_type(explicit_type: str | None, filename: str | None) -> str:
    if explicit_type:
        norm = explicit_type.strip().lower()
        aliases = {
            "md": "markdown",
            "puml": "plantuml",
            "graphviz": "dot",
            "mmd": "mermaid",
            "dae": "collada",
            "3d": "collada",
            "nav": "navigation",
            "py": "python",
            "mp4": "video",
            "webm": "video",
        }
        norm = aliases.get(norm, norm)
        return norm
    if filename:
        ext = Path(filename).suffix.lower()
        if ext in _EXTENSION_TO_SLIDE_TYPE:
            return _EXTENSION_TO_SLIDE_TYPE[ext]
    return "markdown"


def _collect_graph_elements(
    graph_obj: pydot.Dot | pydot.Subgraph,
    raw_nodes: list[tuple[str, dict[str, str]]],
    raw_edges: list[tuple[str, str, dict[str, str]]],
) -> None:
    """Recursively collect nodes and edges from a pydot graph and its subgraphs."""
    for node in graph_obj.get_nodes():
        name = _unquote(node.get_name())
        if not name or name.lower() in _PSEUDO_NODES:
            continue
        attrs = {str(k): _unquote(v) for k, v in node.get_attributes().items()}
        raw_nodes.append((name, attrs))

    for edge in graph_obj.get_edges():
        src = _unquote(edge.get_source())
        dst = _unquote(edge.get_destination())
        # Strip port suffixes like node:port
        src = src.split(":")[0]
        dst = dst.split(":")[0]
        attrs = {str(k): _unquote(v) for k, v in edge.get_attributes().items()}
        raw_edges.append((src, dst, attrs))

    for sub in graph_obj.get_subgraphs():
        _collect_graph_elements(sub, raw_nodes, raw_edges)


def parse_dots_directory(presentation_dir: Path) -> PresentationGraph:
    """Parse and merge all `*.dot` files in `<presentation_dir>/dots/`."""
    dots_dir = presentation_dir / "dots"
    if not dots_dir.is_dir():
        raise FileNotFoundError(f"Missing dots directory: {dots_dir}")

    dot_files = sorted(dots_dir.glob("*.dot"))
    if not dot_files:
        raise FileNotFoundError(f"No .dot files found in {dots_dir}")

    merged = PresentationGraph()
    global_name_to_id: dict[str, str] = {}

    for dot_file in dot_files:
        text = dot_file.read_text(encoding="utf-8")
        parsed_graphs = pydot.graph_from_dot_data(text)
        if not parsed_graphs:
            raise ValueError(f"Failed to parse DOT file: {dot_file}")

        for g in parsed_graphs:
            raw_nodes: list[tuple[str, dict[str, str]]] = []
            raw_edges: list[tuple[str, str, dict[str, str]]] = []
            _collect_graph_elements(g, raw_nodes, raw_edges)

            # Map DOT local node names to explicit `id` attributes (falling back to cross-file map)
            local_name_to_id: dict[str, str] = dict(global_name_to_id)

            for dot_name, attrs in raw_nodes:
                slide_id = attrs.get("id", "").strip() or dot_name
                local_name_to_id[dot_name] = slide_id
                global_name_to_id[dot_name] = slide_id

                x = _parse_float(attrs, "x")
                y = _parse_float(attrs, "y")
                z = _parse_float(attrs, "z")
                rx = _parse_float(attrs, "rx", "rr", "rotate_x")
                ry = _parse_float(attrs, "ry", "rotate_y")
                rz = _parse_float(attrs, "rz", "rotate_z")
                width = _parse_int(attrs, "width")
                height = _parse_int(attrs, "height")
                alpha = _parse_float(attrs, "alpha")
                scale = _parse_float(attrs, "scale")
                filename = attrs.get("file") or None
                label = attrs.get("label") or ""
                explicit_type = attrs.get("slideType") or attrs.get("slide_type") or None

                known_attr_keys = {
                    "id",
                    "label",
                    "file",
                    "slideType",
                    "slide_type",
                    "x",
                    "y",
                    "z",
                    "rx",
                    "rr",
                    "ry",
                    "rz",
                    "rotate_x",
                    "rotate_y",
                    "rotate_z",
                    "width",
                    "height",
                    "alpha",
                    "scale",
                }
                extra = {k: v for k, v in attrs.items() if k not in known_attr_keys}

                if slide_id not in merged.nodes:
                    slide_type = _infer_slide_type(explicit_type, filename)
                    merged.nodes[slide_id] = SlideNode(
                        id=slide_id,
                        label=label,
                        file=filename,
                        slide_type=slide_type,
                        x=x,
                        y=y,
                        z=z,
                        rx=rx,
                        ry=ry,
                        rz=rz,
                        width=width,
                        height=height,
                        alpha=alpha,
                        scale=scale,
                        extra_attrs=extra,
                        explicit_pos=any(v is not None for v in (x, y, z)),
                        explicit_rot=any(v is not None for v in (rx, ry, rz)),
                    )
                else:
                    existing = merged.nodes[slide_id]
                    if label:
                        existing.label = label
                    if filename:
                        existing.file = filename
                    if explicit_type:
                        existing.slide_type = _infer_slide_type(explicit_type, existing.file)
                    elif filename and existing.slide_type == "markdown":
                        existing.slide_type = _infer_slide_type(None, filename)
                    if x is not None:
                        existing.x = x
                        existing.explicit_pos = True
                    if y is not None:
                        existing.y = y
                        existing.explicit_pos = True
                    if z is not None:
                        existing.z = z
                        existing.explicit_pos = True
                    if rx is not None:
                        existing.rx = rx
                        existing.explicit_rot = True
                    if ry is not None:
                        existing.ry = ry
                        existing.explicit_rot = True
                    if rz is not None:
                        existing.rz = rz
                        existing.explicit_rot = True
                    if width is not None:
                        existing.width = width
                    if height is not None:
                        existing.height = height
                    if alpha is not None:
                        existing.alpha = alpha
                    if scale is not None:
                        existing.scale = scale
                    existing.extra_attrs.update(extra)

            for raw_src, raw_dst, attrs in raw_edges:
                src_id = local_name_to_id.get(raw_src, raw_src)
                dst_id = local_name_to_id.get(raw_dst, raw_dst)

                # Ensure implicit edge endpoints exist as nodes if referenced only in edges
                for endpoint in (src_id, dst_id):
                    if endpoint not in merged.nodes:
                        merged.nodes[endpoint] = SlideNode(id=endpoint)

                edge = SlideEdge(
                    source=src_id,
                    target=dst_id,
                    label=attrs.get("label", ""),
                    dx=_parse_float(attrs, "dx"),
                    dy=_parse_float(attrs, "dy"),
                    dz=_parse_float(attrs, "dz"),
                    drx=_parse_float(attrs, "drx", "drotate_x"),
                    dry=_parse_float(attrs, "dry", "drotate_y"),
                    drz=_parse_float(attrs, "drz", "drotate_z"),
                )
                merged.edges.append(edge)

    return merged


def resolve_coordinates(graph: PresentationGraph, config: PresentationConfig) -> None:
    """Resolve absolute/relative coordinates and rotations for all slides.

    Strategy:
    1. Anchor `first_slide` at (0, 0, 0) / (0, 0, 0) if it has no explicit coordinates.
    2. Run BFS starting from `first_slide` followed by any explicitly positioned nodes.
       Along outgoing edges, apply `dx/dy/dz` to target nodes lacking explicit positions
       (first-visited wins) and `drx/dry/drz` to target nodes lacking explicit rotations.
    3. Place any remaining unpositioned slides on a deterministic non-overlapping grid.
    4. Normalize defaults for width, height, alpha, scale, and missing individual axes.
    """
    if not graph.nodes:
        return

    first_id = config.first_slide
    if first_id in graph.nodes:
        first_node = graph.nodes[first_id]
        if not first_node.explicit_pos:
            first_node.x = 0.0
            first_node.y = 0.0
            first_node.z = 0.0
            first_node.explicit_pos = True
        else:
            first_node.x = first_node.x or 0.0
            first_node.y = first_node.y or 0.0
            first_node.z = first_node.z or 0.0
        if not first_node.explicit_rot:
            first_node.rx = 0.0
            first_node.ry = 0.0
            first_node.rz = 0.0

    # Fill missing single axes on explicitly positioned/rotated nodes
    pos_resolved: set[str] = set()
    rot_resolved: set[str] = set()
    for sid, node in graph.nodes.items():
        if node.explicit_pos:
            node.x = node.x if node.x is not None else 0.0
            node.y = node.y if node.y is not None else 0.0
            node.z = node.z if node.z is not None else 0.0
            pos_resolved.add(sid)
        if node.explicit_rot:
            node.rx = node.rx if node.rx is not None else 0.0
            node.ry = node.ry if node.ry is not None else 0.0
            node.rz = node.rz if node.rz is not None else 0.0
            rot_resolved.add(sid)

    if first_id in graph.nodes:
        rot_resolved.add(first_id)

    # Multi-source BFS: prioritize first_slide, then other anchored slides
    queue: deque[str] = deque()
    visited_bfs: set[str] = set()

    if first_id in graph.nodes:
        queue.append(first_id)
        visited_bfs.add(first_id)
    for sid in graph.nodes:
        if sid in pos_resolved and sid not in visited_bfs:
            queue.append(sid)
            visited_bfs.add(sid)

    while queue:
        src_id = queue.popleft()
        src = graph.nodes[src_id]

        # Ensure any anchored source node has a resolved base rotation before propagating
        if src_id not in rot_resolved:
            src.rx = src.rx if src.rx is not None else 0.0
            src.ry = src.ry if src.ry is not None else 0.0
            src.rz = src.rz if src.rz is not None else 0.0
            rot_resolved.add(src_id)

        for edge in graph.outgoing(src_id):
            dst_id = edge.target
            if dst_id not in graph.nodes:
                continue
            dst = graph.nodes[dst_id]

            # Apply relative position if target has no explicit position and isn't resolved yet
            if dst_id not in pos_resolved and src_id in pos_resolved and edge.has_relative_pos:
                dst.x = (src.x or 0.0) + (edge.dx or 0.0)
                dst.y = (src.y or 0.0) + (edge.dy or 0.0)
                dst.z = (src.z or 0.0) + (edge.dz or 0.0)
                pos_resolved.add(dst_id)

            # Apply relative rotation (or inherit parent rotation along a positioned edge)
            if dst_id not in rot_resolved and src_id in rot_resolved:
                if edge.has_relative_rot:
                    dst.rx = (src.rx or 0.0) + (edge.drx or 0.0)
                    dst.ry = (src.ry or 0.0) + (edge.dry or 0.0)
                    dst.rz = (src.rz or 0.0) + (edge.drz or 0.0)
                    rot_resolved.add(dst_id)
                elif edge.has_relative_pos:
                    dst.rx = src.rx or 0.0
                    dst.ry = src.ry or 0.0
                    dst.rz = src.rz or 0.0
                    rot_resolved.add(dst_id)

            if dst_id not in visited_bfs and (dst_id in pos_resolved or dst_id in rot_resolved):
                visited_bfs.add(dst_id)
                queue.append(dst_id)

    # Grid fallback for remaining unpositioned slides
    unpositioned = [sid for sid in graph.nodes if sid not in pos_resolved]
    if unpositioned:
        spacing_x = config.rendering.grid_spacing_x
        spacing_y = config.rendering.grid_spacing_y
        if pos_resolved:
            max_y = max((graph.nodes[sid].y or 0.0) for sid in pos_resolved)
            min_x = min((graph.nodes[sid].x or 0.0) for sid in pos_resolved)
            base_x = min_x
            base_y = max_y + spacing_y
        else:
            base_x = 0.0
            base_y = 0.0

        cols = max(1, math.ceil(math.sqrt(len(unpositioned))))
        for idx, sid in enumerate(unpositioned):
            row, col = divmod(idx, cols)
            node = graph.nodes[sid]
            node.x = base_x + col * spacing_x
            node.y = base_y + row * spacing_y
            node.z = 0.0
            pos_resolved.add(sid)

    # Finalize defaults for rotations, dimensions, alpha, and scale
    for node in graph.nodes.values():
        node.x = float(node.x if node.x is not None else 0.0)
        node.y = float(node.y if node.y is not None else 0.0)
        node.z = float(node.z if node.z is not None else 0.0)
        node.rx = float(node.rx if node.rx is not None else 0.0)
        node.ry = float(node.ry if node.ry is not None else 0.0)
        node.rz = float(node.rz if node.rz is not None else 0.0)
        if node.width is None:
            node.width = config.rendering.default_width
        if node.height is None:
            node.height = config.rendering.default_height
        if node.alpha is None:
            node.alpha = 1.0
        else:
            node.alpha = max(0.0, min(1.0, float(node.alpha)))
        if node.scale is None:
            node.scale = 1.0


def validate_graph(
    graph: PresentationGraph, config: PresentationConfig, presentation_dir: Path
) -> list[str]:
    """Validate graph integrity, slide types, first_slide, and referenced source files."""
    errors: list[str] = []
    slides_dir = presentation_dir / "slides"

    if config.first_slide not in graph.nodes:
        errors.append(
            f"Configured first_slide '{config.first_slide}' was not found in dots/*.dot nodes "
            f"(available: {', '.join(graph.nodes.keys())})."
        )

    for sid, node in graph.nodes.items():
        if node.slide_type not in SUPPORTED_SLIDE_TYPES:
            errors.append(
                f"Slide '{sid}' has unsupported slideType '{node.slide_type}'. "
                f"Supported types: {', '.join(sorted(SUPPORTED_SLIDE_TYPES))}."
            )
        if node.slide_type != "navigation" and not node.generated:
            if not node.file:
                errors.append(f"Slide '{sid}' ({node.slide_type}) is missing a 'file' attribute.")
            else:
                src_path = slides_dir / node.file
                if not src_path.is_file():
                    errors.append(
                        f"Slide '{sid}' references missing source file: {src_path}"
                    )

    return errors
