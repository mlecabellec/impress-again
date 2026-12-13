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

### 4. Client-Side Runtime, Video Player, Animations & Air-Gapped Assets (`runtime.js`, `style.css`)
All third-party libraries are vendored as classic browser IIFE/UMD bundles so presentations work 100% offline in air-gapped environments and over `file://`:
- **Graphviz DOT**: `@hpcc-js/wasm-graphviz` (WASM).
- **Mermaid**: `mermaid.min.js` v11.
- **PlantUML**: Optional build-time offline rendering via local `plantuml` CLI (`plantuml_offline.py` -> inline `<svg>`), or client-side `pako_deflate.min.js` encoder with graceful offline source fallback.
- **D3.js**: `d3.min.js` v7 + `d3.layout.cloud.js` powering custom scripts and built-in bar, line, and word-cloud renderers.
- **Offline Math (KaTeX)**: Vendored `katex.min.js` + `katex.min.css` with all 20 `.woff2` fonts base64-inlined; bundled on demand when `$...$` / `$$...$$` math is present.
- **Build-Time Syntax Highlighting**: Pygments highlights fenced code blocks at build time with optional line numbers, line focus (`{2-4}`), and multi-step line focus (`{1-2 | 4-6 | all}`).
- **Autonomous Video Player (`video_renderer.py`)**: Zero-dependency custom HTML5 video controls (play/pause, seek, time, mute, speed, fullscreen, start/end trim, autoplay on `stepenter` with muted fallback, pause on `stepleave`/`mask`). Videos stay external in `assets/media/` even in `--single-file` mode by default (`embed_videos: false`).
- **Build-Time Python HTML (`python_runner.py`)**: Executes ` ```python-html ` blocks and `python` (`.py`) slides at build time with helper context (`read_csv`, `read_yaml`, `read_json`, `bundle_media`, `escape_html`), AST-checked during `validate`.
- **4-Layer Markdown-Native Animations**: Incremental lists (`::: incremental`), synced fragments (`::: fragment`), CSS entrance animations (`::: animate`), stepped code & SVG focus (`::: svg-steps`), and native Web Animations API (` ```timeline `) — respecting `prefers-reduced-motion` and `@media print`.
- **Presenter Tools**: Dual-screen Presenter Console (`P`), Laser Pointer (`L`), Chalkboard Drawing Overlay (`D` / `C`), `@media print` PDF handout mode, and live-reload dev server (`serve --watch`).
- **Automatic 3D Positioning (`auto_layout.py`)**: `validate --auto-position` computes collision-free 3D `(x, y, z, rx, ry, rz)` (`layered3d`, `helix`, `sphere`, `grid3d`) and writes them back into `dots/*.dot`.
- **Collada 3D**: `three-collada.min.js` (Three.js + `ColladaLoader` + `OrbitControls`), parsing `.dae` XML directly in memory (`ColladaLoader.parse`).

### 5. Autonomous Packaging, Built-in Themes & Build Helpers (`scripts/build_binary.py`, `helpers/`)
- Built-in themes: `default` (dark) and `light`, overridable via `<presentation>/templates/`.
- Uses PyInstaller (`--onefile`) including `src/impress_again/templates/`, `src/impress_again/vendor/`, `markdown.extensions`, and `pygments.lexers`/`pygments.formatters` via `--add-data`/`--collect-submodules`, resolving runtime paths through `sys._MEIPASS` when frozen.
- The default presentation template pads `#impress` `data-width` and `data-height` with a `48px` viewport margin on each side for clean slide framing.
- Linux build and environment automation scripts in `helpers/` (`check-prereqs.sh`, `setup-venv.sh`, `setup-deps.sh`, `build.sh`) orchestrate prerequisite detection, virtual environment setup (`uv` or `venv`/`pip`), test execution, binary packaging + smoke tests, and `mkdocs-kit` documentation builds.
