# Architecture

## High-Level Pipeline

```
presentation.yaml ──▶ Config Loader (config.py)
                           │
dots/*.dot ─────────▶ DOT Merger & 3D Solver (dot_parser.py)
                           │
                           ▼
                   Navigation Planner (navigation.py)
                   (master overview + branch hub slides + adjacency CSR)
                           │
slides/* ───────────▶ Slide & Markdown Renderers (slide_renderer.py, markdown_renderer.py)
                           │
                           ▼
                   Jinja2 Template Engine (presentation + per-slideType templates)
                           │
                           ▼
                   Asset & WASM Bundler (asset_bundler.py)
                   ├── Multi-file directory output (index.html + assets/)
                   └── Single-file HTML5 output (inline JS/CSS + base64 media/WASM)
```

## Core Components

### 1. Configuration (`config.py`, `models.py`)
Loads and validates `presentation.yaml` into typed dataclasses (`PresentationConfig`, `MaskingConfig`, `NavigationConfig`, `RenderingConfig`). Supports sensible defaults so minimal YAML files work out of the box.

### 2. Multi-DOT Graph Engine (`dot_parser.py`)
- Parses all `.dot` files in `dots/` in deterministic sorted filename order using `pydot`.
- Merges nodes by explicit `id` attribute (defaulting to the DOT node identifier). Later definitions supplement attributes without discarding earlier metadata.
- Merges directed edges carrying `label`, `dx`, `dy`, `dz`, and `drx`/`dry`/`drz` (or `drotate_x`/`drotate_y`/`drotate_z`).
- Resolves 3D coordinates and rotations via BFS starting from `first_slide`:
  - Explicit absolute coordinates (`x`, `y`, `z`, `rx`, `ry`, `rz`) always take precedence.
  - Missing coordinates on a target node inherit `source + delta` from the first visited incoming edge; anchored source nodes default unset rotations to `0`, and relative-positioned edges propagate/inherit parent rotations cleanly.
  - Any disconnected or still-unpositioned nodes receive deterministic grid fallback coordinates spaced cleanly from the existing bounding box.

### 3. Dynamic Slide Masking (`vendor/impress.js` + `vendor/wasm/graph_mask.wasm`)
- Our owned copy of `impress.js` v2.0.0 includes an integrated `impress-again:masking` extension hooked into `impress:init` and `impress:stepenter`.
- Given the presentation's undirected adjacency graph (serialized into Compressed Sparse Row arrays for WASM):
  - `all`: Every slide remains visible.
  - `active`: Only the active slide (`dist == 0`) is visible.
  - `neighbors`: Active slide and directly linked slides (`dist <= 1`).
  - `hops`: Active slide and all slides within `dist <= masking.hops`.
- When `use_wasm: true`, `graph_mask.wasm` (`compute_hops`) executes the BFS directly in linear WebAssembly memory; when `use_wasm: false` (or if WebAssembly is unavailable), an identical pure-JS BFS solver runs seamlessly.
- Hidden slides receive the `.ia-masked` class (`display: none` + `content-visibility: hidden` fallback) and trigger custom `impress-again:mask` / `impress-again:unmask` lifecycle events so heavy Collada Three.js canvases and videos automatically pause/unmount and resume lazily on visibility.

### 4. Client-Side Diagram, Table & 3D Runtime (`templates/presentations/default/runtime.js`)
All third-party libraries are vendored as classic browser IIFE/UMD bundles so presentations work offline even from `file://`:
- **Graphviz DOT**: `@hpcc-js/wasm-graphviz` (WASM).
- **Mermaid**: `mermaid.min.js` v11.
- **PlantUML**: `pako_deflate.min.js` + standard PlantUML base64 alphabet encoder requesting SVG from the configured `plantuml_server` URL (with graceful offline source fallback if unreachable).
- **D3.js**: `d3.min.js` v7 + `d3.layout.cloud.js` powering custom scripts and built-in bar, line, and word-cloud renderers.
- **Dynamic CSV Tables**: Zero-dependency interactive widget providing real-time text filtering, multi-column sorting, and configurable pagination.
- **Collada 3D**: `three-collada.min.js` (Three.js + `ColladaLoader` + `OrbitControls`), parsing `.dae` XML directly in memory (`ColladaLoader.parse`) so single-file `file://` presentations never hit CORS restrictions.

### 5. Autonomous Packaging & Build Helpers (`scripts/build_binary.py`, `helpers/`)
- Uses PyInstaller (`--onefile`) including `src/impress_again/templates/` and `src/impress_again/vendor/` via `--add-data`, resolving runtime paths through `sys._MEIPASS` when frozen.
- The default presentation template pads `#impress` `data-width` and `data-height` with a `48px` viewport margin on each side for clean slide framing.
- Linux build and environment automation scripts in `helpers/` (`check-prereqs.sh`, `setup-venv.sh`, `setup-deps.sh`, `build.sh`) orchestrate prerequisite detection, virtual environment setup (`uv` or `venv`/`pip`), test execution, binary packaging + smoke tests, and `mkdocs-kit` documentation builds.
