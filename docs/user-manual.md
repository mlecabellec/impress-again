# User Manual

This manual is the complete reference for installing, authoring, validating, building, customizing, and presenting decks with **impress-again**.

---

## 1. Installation & Execution

### Using the Autonomous Binary (Recommended)

`impress-again` is distributed as a self-contained Linux `x86_64` executable (`dist/impress-again`) with the Python runtime, Jinja2 templates, and all third-party JS/WASM libraries embedded:

```bash
chmod +x ./dist/impress-again
./dist/impress-again --version
./dist/impress-again --help
./dist/impress-again help          # Built-in detailed reference manual
```

### Automated Build & Environment Helpers (Linux)

For a turnkey setup on any common Linux distribution (works with both `uv` and standard `python3 -m venv` + `pip`), use the scripts in `helpers/`:

```bash
./helpers/check-prereqs.sh      # Detect system prerequisites & distro-specific install hints
./helpers/setup-venv.sh         # Prepare or verify .venv
./helpers/setup-deps.sh         # Install & verify Python dependencies
./helpers/build.sh              # Run full build: tests + dist/impress-again + smoke tests + docs
```

See the [Build Helpers](build-helpers.md) guide for all targets and options.

### Running from Source (`uv`)

```bash
uv sync
uv run impress-again --help
uv run python scripts/build_binary.py   # Produces dist/impress-again
```

---

## 2. Command-Line Reference

`impress-again` provides five subcommands:

| Command | Purpose |
| :--- | :--- |
| `impress-again init <dir>` | Scaffold a starter presentation (`presentation.yaml`, `dots/`, `slides/`). |
| `impress-again validate <dir> [--create-missing]` | Validate YAML config, DOT graphs, referenced files, and internal `#slide-id` links (optionally creating starter stubs for missing slide files). |
| `impress-again build <dir>` | Generate the `impress.js` HTML5 presentation (multi-file or single-file). |
| `impress-again serve <out>` | Serve a built presentation locally over HTTP with proper WASM/SVG/DAE MIME types. |
| `impress-again help [topic]` | Display detailed offline help (`all`, `yaml`, `dot`, `markdown`, `slides`, `masking`, `templates`, `examples`). |

### Common CLI Examples

```bash
# 1. Create a new presentation
impress-again init my-talk --title "Infrastructure Roadmap 2026-2029"

# 2. Validate before building (exits non-zero on errors)
impress-again validate my-talk

# 2b. Validate and auto-create starter stub files for any missing slides declared in dots/*.dot
impress-again validate my-talk --create-missing

# 3. Build multi-file output
impress-again build my-talk -o build/my-talk

# 4. Build a single self-contained offline HTML file
impress-again build my-talk -o build/my-talk-portable --single-file

# 5. Build with pure-JS masking fallback (disable WebAssembly masking)
impress-again build my-talk -o build/my-talk-js --no-wasm

# 6. Preview in browser
impress-again serve build/my-talk --host 127.0.0.1 --port 8080
```

### Exit Codes

- `0`: Success.
- `1`: Validation error, missing file, invalid YAML/DOT syntax, or build failure.
- `2`: Invalid CLI usage or unknown option.

---

## 3. Presentation Directory Structure

```text
my-presentation/
├── presentation.yaml          # Global configuration (required)
├── dots/                      # One or more Graphviz .dot files (required)
│   ├── 01_main.dot
│   └── 02_appendix.dot
├── slides/                    # Slide source files and local media/data (required)
│   ├── intro.md
│   ├── diagram.svg
│   ├── widget.html
│   ├── model.dae
│   ├── sequence.puml
│   ├── graph.dot
│   ├── state.mmd
│   ├── data/
│   │   ├── metrics.csv
│   │   └── keywords.yaml
│   └── media/
│       ├── photo.png
│       └── demo.mp4
└── templates/                 # Optional local Jinja2 template overrides
    ├── presentation.html.j2
    ├── style.css
    ├── runtime.js
    └── slides/
        └── markdown.html.j2
```

---

## 4. `presentation.yaml` Reference

```yaml
title: "My Presentation"         # HTML <title> and HUD header
author: "Engineering Team"       # HTML author metadata
description: "Deck summary"      # HTML description metadata
template: "default"              # Built-in theme name or path to custom template directory
first_slide: "intro"             # Required: ID of the starting slide (must exist in dots/*.dot)

single_file: false               # true -> inline CSS/JS/WASM/media/data into one index.html
use_wasm: true                   # true -> use graph_mask.wasm + Graphviz WASM

navigation:
  mode: "both"                   # slides | widgets | manual | both
  generate_overview: true        # Create #nav-overview interactive map slide (slides/both)
  generate_branch_hubs: true     # Create #nav-branch-<id> hub slides at multi-edge forks

masking:
  mode: "hops"                   # all | active | neighbors | hops
  hops: 2                        # Undirected hop radius N when mode == "hops"

rendering:
  default_width: 1024            # Default slide width in px
  default_height: 768            # Default slide height in px
  transition_duration: 800       # impress.js 3D camera transition duration (ms)
  perspective: 1000              # CSS 3D perspective (px)
  max_scale: 2.0                 # Maximum viewport zoom scale
  min_scale: 0.25                # Minimum viewport zoom scale
  plantuml_server: "https://www.plantuml.com/plantuml/svg"
  mermaid_theme: "dark"          # Mermaid theme (dark | default | forest | neutral)
  grid_spacing_x: 1400           # Fallback grid horizontal spacing (px)
  grid_spacing_y: 1050           # Fallback grid vertical spacing (px)
```

---

## 5. DOT Graph Topology & 3D Positioning (`dots/*.dot`)

All `.dot` files in `dots/` are parsed in sorted filename order and merged into a single presentation graph keyed by node `id`.

### Node Attributes

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `id` | string | DOT node name | HTML `id` of the `.step` element and target for `#slide-id` links. |
| `label` | string | `""` | Slide header title and navigation label. |
| `file` | path | — | Source file path relative to `slides/` (required except for `navigation` slides). |
| `slideType` | string | Inferred from file ext | One of `markdown`, `svg`, `html`, `collada`, `plantuml`, `dot`, `mermaid`, `navigation`. |
| `x`, `y`, `z` | float | Resolved via BFS/grid | Absolute 3D coordinates in pixels. |
| `rx`, `ry`, `rz` | float | `0` | Absolute 3D rotations in degrees (`data-rotate-x/y/z`). |
| `width`, `height` | int | `rendering.default_*` | Slide dimensions in pixels. |
| `alpha` | float (`0.0..1.0`) | `1.0` | Slide opacity multiplier. |
| `scale` | float | `1.0` | Slide scale factor (`data-scale`). |

### Edge Attributes

| Attribute | Type | Description |
| :--- | :--- | :--- |
| `label` | string | Link text displayed in navigation slides and the floating navigation HUD. |
| `dx`, `dy`, `dz` | float | Relative translation from source slide to target slide (used when target has no explicit `x/y/z`). |
| `drx`, `dry`, `drz` *(aliases: `drotate_x`, `drotate_y`, `drotate_z`)* | float | Relative rotation delta in degrees (used when target has no explicit `rx/ry/rz`). |

### Coordinate & Rotation Resolution Rules

1. Explicit absolute coordinates (`x/y/z`) and rotations (`rx/ry/rz`) on a node always take precedence over incoming relative offsets.
2. If `first_slide` has no explicit coordinates, it is anchored at `(0, 0, 0)` with rotations `(0, 0, 0)`. Any anchored source node initializes unresolved rotation axes to `0` before propagating.
3. Breadth-first search (BFS) from `first_slide` (and any other anchored nodes) propagates `dx/dy/dz` and `drx/dry/drz` (`drotate_x/y/z`). Along a relative-positioned edge without explicit rotation deltas, the target inherits the source node's rotation. The first visited edge wins if a node has multiple incoming edges.
4. Any remaining unpositioned nodes are placed on a deterministic, non-overlapping grid below the positioned bounding box.
5. The default `#impress` viewport adds a `48px` margin on each side (`data-width` / `data-height` padded by `96px`) so slide borders and shadows remain cleanly framed.

---

## 6. Supported Slide Types

| `slideType` | File Extension(s) | Rendering Behavior |
| :--- | :--- | :--- |
| `markdown` | `.md`, `.markdown` | Parsed to HTML with embedded diagrams, CSV tables, D3 charts, media, and slide links. |
| `svg` | `.svg` | Inline vector SVG scaled cleanly inside the slide viewport. |
| `html` | `.html`, `.htm` | HTML fragment or `<body>` content with local `src`/`poster` assets automatically bundled. |
| `collada` | `.dae` | Interactive Three.js WebGL scene (`ColladaLoader.parse` + `OrbitControls`), lazily mounted on slide entry and paused when hidden. Works offline over `file://`. |
| `plantuml` | `.puml`, `.plantuml` | Full-slide PlantUML diagram encoded client-side via Pako and rendered as SVG from `plantuml_server`. |
| `dot` | `.dot`, `.gv` | Full-slide Graphviz diagram rendered client-side to SVG via `@hpcc-js/wasm-graphviz`. |
| `mermaid` | `.mmd`, `.mermaid` | Full-slide Mermaid v11 diagram rendered lazily when visible. |
| `navigation` | *(optional)* | Interactive graph map and clickable slide/branch navigation cards. |

---

## 7. Markdown Slide Extensions

### PlantUML, Mermaid, and Graphviz DOT

````markdown
```plantuml
@startuml
User -> Browser: Open index.html
@enduml
```

```mermaid
flowchart LR
  A[Input] --> B[Output]
```

```dot
digraph { A -> B -> C; }
```
````

### Dynamic CSV Table (Paging, Filtering, Sorting)

From an external CSV file in `slides/`:

````markdown
```csv-table
file: data/servers.csv
title: Server Inventory
pageSize: 5
filterable: true
sortable: true
```
````

Or inline CSV after `---`:

````markdown
```csv-table
title: Quick Metrics
pageSize: 3
---
Name,Score
Alpha,98
Beta,84
Gamma,91
```
````

### D3.js Pre-Configured Charts & Custom Scripts

- **Bar Graph from CSV** (`d3-bar`) and **Line Graph from CSV** (`d3-line`):

````markdown
```d3-bar
file: data/quarterly.csv
title: Quarterly Growth
x: Quarter
y: Count
color: "#38bdf8"
height: 260
```
````

- **Word Cloud from YAML** (`d3-wordcloud`):

````markdown
```d3-wordcloud
file: data/topics.yaml
title: Key Topics
width: 680
height: 260
```
````

- **Custom D3.js Script** (fenced block with language tag `d3` — receives `container`, `d3`, `width`, `height`):

```javascript
// Inside a ```d3 fenced block in your Markdown slide:
d3.select(container)
  .append("svg")
  .attr("width", width)
  .attr("height", 160)
  .append("circle")
  .attr("cx", width / 2)
  .attr("cy", 80)
  .attr("r", 50)
  .attr("fill", "#38bdf8");
```

### Images, SVGs, Videos & Internal Slide Links

- Raster images: `![Banner](media/banner.png)` (copied to `assets/media/` or base64-inlined in single-file mode).
- Inline SVG: `![Badge](media/badge.svg)` (embedded directly as `<svg>`).
- Videos: `![Demo](media/clip.mp4)` (auto-upgraded to `<video controls>` with lazy pause on slide leave/mask).
- Slide links: `[Jump to Architecture](#arch)` (triggers smooth `impress().goto('arch')` transition).

---

## 8. Dynamic Slide Masking & Navigation Controls

### Masking Modes (`masking.mode`)

- `all`: Display all slides simultaneously.
- `active`: Display only the currently active slide (0 hops).
- `neighbors`: Display the active slide and directly connected slides (1 undirected hop).
- `hops`: Display the active slide and all slides within undirected graph distance `<= masking.hops`.

When `use_wasm: true`, hop distances are calculated by the vendored WebAssembly module `graph_mask.wasm` (with automatic pure-JS fallback). Masked slides receive `.ia-masked` (`display: none`) and emit `impress-again:mask` / `impress-again:unmask` events to pause/resume Three.js animation loops and videos.

### Keyboard & HUD Controls

- **Arrow keys / Space / PageDown / PageUp**: Standard `impress.js` navigation.
- **Floating Navigation HUD** (`navigation.mode: widgets` or `both`): Displays active slide, clickable outgoing/incoming labeled edges, masking/engine telemetry, and a toggleable interactive SVG graph mini-map.

---

## 9. Customizing Templates (Jinja2)

Template lookup resolves in priority order:

1. `<presentation_dir>/templates/`
2. Custom directory specified by `template:` in `presentation.yaml`
3. Built-in presentation theme (`templates/presentations/<name>/`)
4. Built-in default theme (`templates/presentations/default/`)
5. Built-in slide templates (`templates/slides/<slideType>.html.j2`)

To customize a single slide type (for example `markdown`), create `<presentation_dir>/templates/slides/markdown.html.j2`. Available context variables include `slide`, `config`, `title`, and the slide-specific content (`html_content`, `svg_content`, `collada_b64`, `diagram_b64`, `nav_links`, etc.).

---

## 10. Troubleshooting

- **PlantUML diagrams show source fallback**: Check network reachability to `rendering.plantuml_server` or point `plantuml_server` to a local/self-hosted PlantUML or Kroki server.
- **Validation warning about `#target-id`**: Ensure the link target matches a node `id` in `dots/*.dot` (or a generated `nav-overview` / `nav-branch-<id>` slide).
- **Single-file presentation opened via `file://`**: All JS, CSS, WASM (base64), media, CSV/YAML data, and Collada `.dae` XML are embedded directly in `index.html` and require no local HTTP server.
