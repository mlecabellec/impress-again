"""Automatic 3D slide positioning and DOT persistence for `impress-again validate`."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import pydot

from impress_again.dot_parser import _unquote
from impress_again.models import PresentationConfig, PresentationGraph

VALID_AUTO_LAYOUTS = ("layered3d", "helix", "sphere", "grid3d")


@dataclass
class AutoPositionUpdate:
    slide_id: str
    x: float
    y: float
    z: float
    rx: float
    ry: float
    rz: float
    dot_file: Path


def _bfs_layers(graph: PresentationGraph, first_slide: str) -> tuple[list[str], dict[str, int]]:
    """Return BFS traversal order and depth layer per slide."""
    order: list[str] = []
    depth: dict[str, int] = {}
    queue: deque[str] = deque()

    def _enqueue(start_id: str, base_depth: int) -> None:
        if start_id in depth or start_id not in graph.nodes:
            return
        depth[start_id] = base_depth
        queue.append(start_id)
        while queue:
            cur = queue.popleft()
            order.append(cur)
            for edge in graph.outgoing(cur):
                nxt = edge.target
                if nxt in graph.nodes and nxt not in depth:
                    depth[nxt] = depth[cur] + 1
                    queue.append(nxt)

    if first_slide in graph.nodes:
        _enqueue(first_slide, 0)

    for sid in graph.nodes:
        if sid not in depth:
            next_layer = (max(depth.values()) + 1) if depth else 0
            _enqueue(sid, next_layer)

    return order, depth


def _format_num(val: float) -> str:
    rounded = round(val, 1)
    if abs(rounded - round(rounded)) < 1e-6:
        return str(int(round(rounded)))
    return f"{rounded:.1f}"


def compute_3d_layout(
    graph: PresentationGraph,
    config: PresentationConfig,
    *,
    layout: str = "layered3d",
) -> dict[str, tuple[float, float, float, float, float, float]]:
    """Compute collision-free 3D coordinates (x, y, z, rx, ry, rz) for all graph nodes."""
    if layout not in VALID_AUTO_LAYOUTS:
        raise ValueError(
            f"Unsupported auto-position layout '{layout}'. Expected one of {VALID_AUTO_LAYOUTS}."
        )
    if not graph.nodes:
        return {}

    max_w = max((n.width or config.rendering.default_width) for n in graph.nodes.values())
    max_h = max((n.height or config.rendering.default_height) for n in graph.nodes.values())
    spacing_x = max(config.rendering.grid_spacing_x, max_w * 1.35)
    spacing_y = max(config.rendering.grid_spacing_y, max_h * 1.35)
    spacing_z = max(900.0, max_w * 0.9)

    order, depth = _bfs_layers(graph, config.first_slide)
    coords: dict[str, tuple[float, float, float, float, float, float]] = {}

    if layout == "layered3d":
        layers: dict[int, list[str]] = {}
        for sid in order:
            layers.setdefault(depth[sid], []).append(sid)

        for layer_idx, sids in sorted(layers.items()):
            count = len(sids)
            for idx, sid in enumerate(sids):
                offset = idx - (count - 1) / 2.0
                x = layer_idx * spacing_x
                y = offset * spacing_y
                z = -layer_idx * (spacing_z * 0.55) - abs(offset) * 260.0
                rx = max(-18.0, min(18.0, -offset * 5.0))
                ry = max(-22.0, min(22.0, offset * 7.5))
                rz = 0.0
                if layer_idx == 0 and idx == 0:
                    x, y, z, rx, ry, rz = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
                coords[sid] = (x, y, z, rx, ry, rz)

    elif layout == "helix":
        count = max(1, len(order))
        # Ensure chord distance between consecutive slides exceeds max_w * 1.35
        angle_step = math.radians(40.0)
        radius = max(spacing_x * 1.15, (spacing_x / (2.0 * math.sin(angle_step / 2.0))))
        for idx, sid in enumerate(order):
            theta = idx * angle_step
            x = radius * math.cos(theta) - radius
            y = radius * math.sin(theta)
            z = -idx * (spacing_z * 0.65)
            rx = 0.0
            ry = 0.0
            rz = math.degrees(theta) % 360.0
            if idx == 0:
                x, y, z, rx, ry, rz = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
            coords[sid] = (x, y, z, rx, ry, rz)

    elif layout == "sphere":
        n = len(order)
        # Surface area per slide ~ spacing_x * spacing_y => 4*pi*R^2 >= n * area
        radius = max(
            spacing_x * 1.2,
            math.sqrt((max(n, 2) * spacing_x * spacing_y) / (4.0 * math.pi)) * 1.25,
        )
        golden_angle = math.pi * (3.0 - math.sqrt(5.0))
        for idx, sid in enumerate(order):
            if n == 1:
                coords[sid] = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
                continue
            y_unit = 1.0 - (idx / float(n - 1)) * 2.0
            r_ring = math.sqrt(max(0.0, 1.0 - y_unit * y_unit))
            theta = golden_angle * idx
            x = math.cos(theta) * r_ring * radius
            y = y_unit * radius
            z = math.sin(theta) * r_ring * radius
            ry = math.degrees(math.atan2(x, z)) if (x or z) else 0.0
            rx = -math.degrees(math.asin(max(-1.0, min(1.0, y_unit)))) * 0.5
            coords[sid] = (x, y, z, rx, ry, 0.0)

    elif layout == "grid3d":
        n = len(order)
        per_plane = max(1, min(6, math.ceil(math.sqrt(n))))
        cols = max(1, math.ceil(math.sqrt(per_plane)))
        for idx, sid in enumerate(order):
            plane, rem = divmod(idx, per_plane)
            row, col = divmod(rem, cols)
            x = col * spacing_x
            y = row * spacing_y
            z = -plane * spacing_z
            coords[sid] = (x, y, z, 0.0, 0.0, 0.0)

    return coords


def _iter_pydot_nodes(graph_obj: pydot.Dot | pydot.Subgraph) -> list[pydot.Node]:
    nodes = list(graph_obj.get_nodes())
    for sub in graph_obj.get_subgraphs():
        nodes.extend(_iter_pydot_nodes(sub))
    return nodes


def auto_position_dots(
    presentation_dir: Path,
    graph: PresentationGraph,
    config: PresentationConfig,
    *,
    layout: str = "layered3d",
    overwrite: bool = False,
) -> list[AutoPositionUpdate]:
    """Compute 3D positions and persist them into `dots/*.dot`.

    When `overwrite` is False, only slides that lack explicit `x/y/z` coordinates
    and are not positioned by incoming relative `dx/dy/dz` edges are updated.
    """
    dots_dir = presentation_dir / "dots"
    dot_files = sorted(dots_dir.glob("*.dot"))
    if not dot_files:
        return []

    # Determine which nodes already have relative incoming positioning
    has_relative_in: set[str] = set()
    for edge in graph.edges:
        if edge.has_relative_pos:
            has_relative_in.add(edge.target)

    target_ids: set[str] = set()
    for sid, node in graph.nodes.items():
        if node.generated:
            continue
        if overwrite:
            target_ids.add(sid)
        elif not node.explicit_pos and sid not in has_relative_in:
            target_ids.add(sid)

    if not target_ids:
        return []

    computed = compute_3d_layout(graph, config, layout=layout)

    # Track which target_ids have been written to a dot file
    written_ids: set[str] = set()
    updates: list[AutoPositionUpdate] = []

    for dot_file in dot_files:
        text = dot_file.read_text(encoding="utf-8")
        parsed_graphs = pydot.graph_from_dot_data(text)
        if not parsed_graphs:
            continue

        file_modified = False
        for g in parsed_graphs:
            for pnode in _iter_pydot_nodes(g):
                raw_name = _unquote(pnode.get_name())
                if not raw_name or raw_name.lower() in {"node", "edge", "graph", "\\n"}:
                    continue
                attrs = {str(k): _unquote(v) for k, v in pnode.get_attributes().items()}
                sid = attrs.get("id", "").strip() or raw_name
                if sid in target_ids and sid not in written_ids and sid in computed:
                    x, y, z, rx, ry, rz = computed[sid]
                    pnode.set("x", _format_num(x))
                    pnode.set("y", _format_num(y))
                    pnode.set("z", _format_num(z))
                    pnode.set("rx", _format_num(rx))
                    pnode.set("ry", _format_num(ry))
                    pnode.set("rz", _format_num(rz))
                    written_ids.add(sid)
                    file_modified = True
                    updates.append(
                        AutoPositionUpdate(
                            slide_id=sid,
                            x=x,
                            y=y,
                            z=z,
                            rx=rx,
                            ry=ry,
                            rz=rz,
                            dot_file=dot_file,
                        )
                    )

        if file_modified:
            dot_file.write_text(
                "\n".join(g.to_string().rstrip() for g in parsed_graphs) + "\n",
                encoding="utf-8",
            )

    # Handle edge-only implicit nodes by appending them to the first DOT file
    remaining = sorted(target_ids - written_ids)
    if remaining and dot_files:
        first_dot = dot_files[0]
        parsed_graphs = pydot.graph_from_dot_data(first_dot.read_text(encoding="utf-8"))
        if parsed_graphs:
            g0 = parsed_graphs[0]
            for sid in remaining:
                if sid not in computed:
                    continue
                x, y, z, rx, ry, rz = computed[sid]
                pnode = pydot.Node(
                    sid,
                    id=f'"{sid}"',
                    x=_format_num(x),
                    y=_format_num(y),
                    z=_format_num(z),
                    rx=_format_num(rx),
                    ry=_format_num(ry),
                    rz=_format_num(rz),
                )
                g0.add_node(pnode)
                updates.append(
                    AutoPositionUpdate(
                        slide_id=sid,
                        x=x,
                        y=y,
                        z=z,
                        rx=rx,
                        ry=ry,
                        rz=rz,
                        dot_file=first_dot,
                    )
                )
            first_dot.write_text(
                "\n".join(g.to_string().rstrip() for g in parsed_graphs) + "\n",
                encoding="utf-8",
            )

    # Update in-memory graph nodes as well
    for upd in updates:
        if upd.slide_id in graph.nodes:
            n = graph.nodes[upd.slide_id]
            n.x, n.y, n.z = upd.x, upd.y, upd.z
            n.rx, n.ry, n.rz = upd.rx, upd.ry, upd.rz
            n.explicit_pos = True
            n.explicit_rot = True

    return updates
