"""Navigation slide generator and client-side navigation/masking graph serializer."""

from __future__ import annotations

from typing import Any

from impress_again.models import (
    NavLink,
    PresentationConfig,
    PresentationGraph,
    SlideEdge,
    SlideNode,
)


def populate_navigation(graph: PresentationGraph, config: PresentationConfig) -> None:
    """Attach navigation metadata and optionally generate navigation slides."""
    nav_mode = config.navigation.mode

    # Populate nav_links for every existing slide (used by navigation slides & widgets)
    for sid, node in list(graph.nodes.items()):
        links: list[NavLink] = []
        for edge in graph.outgoing(sid):
            target = graph.nodes.get(edge.target)
            if target:
                links.append(
                    NavLink(
                        target_id=target.id,
                        target_label=target.display_title(),
                        edge_label=edge.label or target.display_title(),
                        direction="outgoing",
                    )
                )
        for edge in graph.incoming(sid):
            src = graph.nodes.get(edge.source)
            if src:
                links.append(
                    NavLink(
                        target_id=src.id,
                        target_label=src.display_title(),
                        edge_label=edge.label or src.display_title(),
                        direction="incoming",
                    )
                )
        node.nav_links = links

    # Also populate any author-defined navigation slides with full deck directory if empty
    for sid, node in list(graph.nodes.items()):
        if node.slide_type == "navigation" and not node.generated and not node.nav_links:
            node.nav_kind = "overview"
            node.nav_links = [
                NavLink(
                    target_id=other.id,
                    target_label=other.display_title(),
                    edge_label=other.display_title(),
                    direction="overview",
                )
                for other in graph.nodes.values()
                if other.id != sid
            ]

    if nav_mode not in {"slides", "both"}:
        return

    existing_nodes = [n for n in graph.nodes.values() if not n.generated]
    if not existing_nodes:
        return

    # 1. Generate branch hub navigation slides for nodes with >= 2 outgoing links
    if config.navigation.generate_branch_hubs:
        for node in existing_nodes:
            outgoing = graph.outgoing(node.id)
            if len(outgoing) < 2:
                continue
            hub_id = f"nav-branch-{node.id}"
            if hub_id in graph.nodes:
                continue

            hub_links: list[NavLink] = [
                NavLink(
                    target_id=node.id,
                    target_label=node.display_title(),
                    edge_label=f"Back to {node.display_title()}",
                    direction="incoming",
                )
            ]
            for edge in outgoing:
                target = graph.nodes.get(edge.target)
                if target:
                    hub_links.append(
                        NavLink(
                            target_id=target.id,
                            target_label=target.display_title(),
                            edge_label=edge.label or target.display_title(),
                            direction="outgoing",
                        )
                    )

            hub_node = SlideNode(
                id=hub_id,
                label=f"Choose Path from {node.display_title()}",
                slide_type="navigation",
                x=(node.x or 0.0),
                y=(node.y or 0.0) + (node.height or config.rendering.default_height) + 320.0,
                z=(node.z or 0.0) - 200.0,
                rx=0.0,
                ry=0.0,
                rz=0.0,
                width=config.rendering.default_width,
                height=config.rendering.default_height,
                alpha=1.0,
                scale=1.0,
                generated=True,
                nav_kind="branch",
                nav_source_id=node.id,
                nav_links=hub_links,
            )
            graph.nodes[hub_id] = hub_node
            graph.edges.append(
                SlideEdge(source=node.id, target=hub_id, label="Branch Navigation")
            )
            for edge in outgoing:
                graph.edges.append(
                    SlideEdge(
                        source=hub_id,
                        target=edge.target,
                        label=edge.label or graph.nodes[edge.target].display_title(),
                    )
                )

    # 2. Generate master overview navigation slide
    if config.navigation.generate_overview and "nav-overview" not in graph.nodes:
        xs = [n.x or 0.0 for n in existing_nodes]
        ys = [n.y or 0.0 for n in existing_nodes]
        center_x = (min(xs) + max(xs)) / 2.0
        top_y = min(ys) - max(config.rendering.grid_spacing_y, 1200.0)

        overview_links = [
            NavLink(
                target_id=n.id,
                target_label=n.display_title(),
                edge_label=n.slide_type,
                direction="overview",
            )
            for n in existing_nodes
        ]
        overview_node = SlideNode(
            id="nav-overview",
            label=f"{config.title} — Navigation Map",
            slide_type="navigation",
            x=center_x,
            y=top_y,
            z=900.0,
            rx=0.0,
            ry=0.0,
            rz=0.0,
            width=max(config.rendering.default_width, 1180),
            height=max(config.rendering.default_height, 820),
            alpha=1.0,
            scale=1.25,
            generated=True,
            nav_kind="overview",
            nav_links=overview_links,
        )
        graph.nodes["nav-overview"] = overview_node
        if config.first_slide in graph.nodes:
            graph.edges.append(
                SlideEdge(
                    source="nav-overview",
                    target=config.first_slide,
                    label="Start Presentation",
                )
            )


def serialize_navigation_graph(
    graph: PresentationGraph, slide_order: list[SlideNode], config: PresentationConfig
) -> dict[str, Any]:
    """Produce JSON-serializable metadata for client-side masking and navigation widgets."""
    ordered_ids = [s.id for s in slide_order]
    return {
        "firstSlide": config.first_slide,
        "navigationMode": config.navigation.mode,
        "masking": {
            "mode": config.masking.mode,
            "hops": config.masking.hops,
        },
        "useWasm": config.use_wasm,
        "plantumlServer": config.rendering.plantuml_server,
        "mermaidTheme": config.rendering.mermaid_theme,
        "nodes": [
            {
                "id": s.id,
                "label": s.display_title(),
                "slideType": s.slide_type,
                "generated": s.generated,
                "x": s.x,
                "y": s.y,
                "z": s.z,
            }
            for s in slide_order
        ],
        "edges": [
            {
                "source": e.source,
                "target": e.target,
                "label": e.label,
            }
            for e in graph.edges
            if e.source in graph.nodes and e.target in graph.nodes
        ],
        "csr": graph.build_csr(ordered_ids),
    }
