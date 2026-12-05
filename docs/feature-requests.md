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
| **FR-009** | Live-Reload Watch Mode | Planned | Add `--watch` flag to `impress-again serve` to rebuild automatically when `slides/`, `dots/`, or `presentation.yaml` change. |
| **FR-010** | Cross-Platform Release Matrix | Planned | Extend PyInstaller CI packaging to Windows (`x86_64`) and macOS (`arm64`) binaries alongside Linux `x86_64`. |
| **FR-011** | Presenter Notes & Dual-Screen Console | Planned | Extend `impress.js` speaker console integration with Markdown speaker notes syntax. |
