# Feature Requests & Roadmap

Tracking implemented features and future enhancements for **impress-again**.

| ID | Title | Status | Description |
| :--- | :--- | :--- | :--- |
| **FR-001** | Autonomous PyInstaller Linux Binary | Implemented | Single-file executable (`dist/impress-again`) bundling Python runtime, templates, and all third-party JS/WASM assets. |
| **FR-002** | Multi-DOT Graph Merging & BFS 3D Layout | Implemented | Merge all `dots/*.dot` files by slide `id`, resolve relative `dx/dy/dz/drx/dry/drz` offsets from `first_slide`, and auto-place unpositioned nodes. |
| **FR-003** | Dynamic Slide Masking in `impress.js` | Implemented | Modified `impress.js` v2.0.0 supporting `all`, `active`, `neighbors`, and `hops` (`N`) undirected graph masking with lazy media lifecycle hooks. |
| **FR-004** | WebAssembly Graph & Diagram Engines | Implemented | `graph_mask.wasm` (BFS hop-distance solver) and `@hpcc-js/wasm-graphviz` (DOT renderer) toggleable via `use_wasm`, with base64 single-file embedding. |
| **FR-005** | Rich Markdown Slide Extensions | Implemented | Fenced blocks for PlantUML, Mermaid, Graphviz DOT, dynamic CSV tables (paging/sorting/filtering), custom D3.js scripts, D3 bar/line/word-cloud charts, media auto-detection, and internal slide links. |
| **FR-006** | Specialized Slide Types | Implemented | Dedicated templates and renderers for `svg`, `html`, `collada` (Three.js), `plantuml`, `dot`, `mermaid`, and `navigation` slides. |
| **FR-007** | Configurable Navigation Modes | Implemented | `slides` (master graph overview + branch hub slides), `widgets` (floating HUD with labeled edges + mini-map), `manual`, and `both`. |
| **FR-008** | Full CLI Ergonomics | Implemented | Subcommands `init`, `validate`, `build`, and `serve`. |
| **FR-009** | Live-Reload Watch Mode | Implemented | `impress-again serve <deck> --watch` watches `presentation.yaml`, `dots/`, `slides/`, and `templates/` to auto-rebuild and live-reload browsers. |
| **FR-010** | Cross-Platform Release Matrix | Planned | Extend PyInstaller CI packaging to Windows (`x86_64`) and macOS (`arm64`) binaries alongside Linux `x86_64`. |
| **FR-011** | Presenter Notes & Dual-Screen Console | Implemented | Markdown `::: notes` / `<!-- notes: -->` syntax with built-in synced Presenter Console (`P` key) featuring current/next slide, notes, clock, and resettable timer. |
| **FR-012** | Autonomous Embedded HTML5 Video Player | Implemented | Dedicated `video` slideType, ` ```video ` fenced block, and `![alt](clip.mp4){...}` inline options (layout, sizing, fit, aspect, autoplay, loop, muted, start/end, playback rate) with zero-dependency embedded player controls and external video files in `--single-file` mode. |
| **FR-013** | Build-Time Python HTML Snippets | Implemented | Fenced ` ```python-html ` blocks and `python` (`.py`) slideType executing at build time to dynamically render HTML, with AST syntax validation and `--allow-python/--no-python` control. |
| **FR-014** | Automatic 3D Slide Positioning (`validate`) | Implemented | `impress-again validate --auto-position --layout [layered3d|helix|sphere|grid3d]` computes collision-free 3D `(x, y, z, rx, ry, rz)` and persists them into `dots/*.dot`. |
| **FR-015** | Modern Authoring & Air-Gapped Extensions | Implemented | Incremental fragments (`::: fragment`), multi-column layouts (`::: columns`), build-time Pygments highlighting with line focus, offline vendored KaTeX math (`$...$`/`$$...$$`), laser pointer (`L`), drawing overlay (`D`/`C`), `@media print` PDF handouts, and optional offline local PlantUML SVG rendering. |
| **FR-016** | 4-Layer Markdown-Native Animation System | Implemented | Zero-dependency CSS + native Web Animations API (WAAPI): `::: incremental`, synced multi-element fragments with 8 effects, `::: animate` entrance animations, stepped Pygments code highlighting (`{1-2 \| 4-6 \| all}`), `::: svg-steps` diagram focus, and ` ```timeline ` WAAPI blocks, respecting `prefers-reduced-motion` and `@media print`. |
| **FR-017** | Built-in Light Presentation Theme | Implemented | Built-in `template: "light"` theme alongside `default`, inheriting templates/runtime while providing a crisp light-mode palette. |
