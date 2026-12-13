"""Core data models for impress-again presentations, slides, and graphs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SUPPORTED_SLIDE_TYPES = frozenset(
    {
        "markdown",
        "svg",
        "html",
        "collada",
        "plantuml",
        "dot",
        "mermaid",
        "navigation",
        "video",
        "python",
    }
)

VALID_MASKING_MODES = frozenset({"all", "active", "neighbors", "hops"})
VALID_NAVIGATION_MODES = frozenset({"slides", "widgets", "manual", "both"})


@dataclass
class MaskingConfig:
    mode: str = "all"
    hops: int = 2

    def validate(self) -> None:
        if self.mode not in VALID_MASKING_MODES:
            raise ValueError(
                f"Invalid masking.mode '{self.mode}'. Expected one of {sorted(VALID_MASKING_MODES)}."
            )
        if self.hops < 0:
            raise ValueError(f"masking.hops must be >= 0, got {self.hops}.")


@dataclass
class NavigationConfig:
    mode: str = "widgets"
    generate_overview: bool = True
    generate_branch_hubs: bool = True

    def validate(self) -> None:
        if self.mode not in VALID_NAVIGATION_MODES:
            raise ValueError(
                f"Invalid navigation.mode '{self.mode}'. Expected one of {sorted(VALID_NAVIGATION_MODES)}."
            )


@dataclass
class RenderingConfig:
    default_width: int = 1024
    default_height: int = 768
    transition_duration: int = 800
    perspective: int = 1000
    max_scale: float = 2.0
    min_scale: float = 0.25
    plantuml_server: str = "https://www.plantuml.com/plantuml/svg"
    plantuml_offline: bool = False
    plantuml_local_cmd: str = ""
    mermaid_theme: str = "dark"
    grid_spacing_x: float = 1400.0
    grid_spacing_y: float = 1050.0
    allow_python_snippets: bool = True
    embed_videos: bool = False
    code_highlight: bool = True
    math: bool = True


@dataclass
class PresentationConfig:
    title: str = "Untitled Presentation"
    author: str = ""
    description: str = ""
    template: str = "default"
    first_slide: str = ""
    single_file: bool = False
    use_wasm: bool = True
    navigation: NavigationConfig = field(default_factory=NavigationConfig)
    masking: MaskingConfig = field(default_factory=MaskingConfig)
    rendering: RenderingConfig = field(default_factory=RenderingConfig)
    extra: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        self.navigation.validate()
        self.masking.validate()
        if not self.first_slide:
            raise ValueError("presentation.yaml must define a non-empty 'first_slide'.")


@dataclass
class NavLink:
    target_id: str
    target_label: str
    edge_label: str = ""
    direction: str = "outgoing"  # outgoing | incoming | overview


@dataclass
class SlideNode:
    id: str
    label: str = ""
    file: str | None = None
    slide_type: str = "markdown"
    x: float | None = None
    y: float | None = None
    z: float | None = None
    rx: float | None = None
    ry: float | None = None
    rz: float | None = None
    width: int | None = None
    height: int | None = None
    alpha: float | None = None
    scale: float | None = None
    extra_attrs: dict[str, str] = field(default_factory=dict)
    generated: bool = False
    nav_kind: str = ""  # "overview" | "branch" for generated navigation slides
    nav_source_id: str = ""
    nav_links: list[NavLink] = field(default_factory=list)
    rendered_html: str = ""
    # Explicit coordinate tracking before BFS resolution
    explicit_pos: bool = False
    explicit_rot: bool = False

    def display_title(self) -> str:
        return self.label or self.id


@dataclass
class SlideEdge:
    source: str
    target: str
    label: str = ""
    dx: float | None = None
    dy: float | None = None
    dz: float | None = None
    drx: float | None = None
    dry: float | None = None
    drz: float | None = None

    @property
    def has_relative_pos(self) -> bool:
        return any(v is not None for v in (self.dx, self.dy, self.dz))

    @property
    def has_relative_rot(self) -> bool:
        return any(v is not None for v in (self.drx, self.dry, self.drz))


@dataclass
class PresentationGraph:
    nodes: dict[str, SlideNode] = field(default_factory=dict)
    edges: list[SlideEdge] = field(default_factory=list)

    def outgoing(self, slide_id: str) -> list[SlideEdge]:
        return [e for e in self.edges if e.source == slide_id]

    def incoming(self, slide_id: str) -> list[SlideEdge]:
        return [e for e in self.edges if e.target == slide_id]

    def undirected_adjacency(self) -> dict[str, list[str]]:
        adj: dict[str, list[str]] = {sid: [] for sid in self.nodes}
        for edge in self.edges:
            if edge.source in adj and edge.target in adj and edge.source != edge.target:
                if edge.target not in adj[edge.source]:
                    adj[edge.source].append(edge.target)
                if edge.source not in adj[edge.target]:
                    adj[edge.target].append(edge.source)
        return adj

    def ordered_slides(self, first_slide: str) -> list[SlideNode]:
        """Return slides with `first_slide` first, followed by remaining slides in stable order."""
        ordered: list[SlideNode] = []
        if first_slide in self.nodes:
            ordered.append(self.nodes[first_slide])
        for sid, node in self.nodes.items():
            if sid != first_slide:
                ordered.append(node)
        return ordered

    def build_csr(self, slide_order: list[str] | None = None) -> dict[str, Any]:
        """Build undirected Compressed Sparse Row (CSR) adjacency arrays for WASM/JS masking."""
        ids = slide_order if slide_order is not None else list(self.nodes.keys())
        idx_map = {sid: i for i, sid in enumerate(ids)}
        adj = self.undirected_adjacency()
        offsets: list[int] = [0]
        neighbors: list[int] = []
        for sid in ids:
            nbr_indices = sorted(idx_map[n] for n in adj.get(sid, []) if n in idx_map)
            neighbors.extend(nbr_indices)
            offsets.append(len(neighbors))
        return {
            "ids": ids,
            "offsets": offsets,
            "neighbors": neighbors,
        }
