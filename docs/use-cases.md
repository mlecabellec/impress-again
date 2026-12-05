# Use Cases

## UC-01: Author and Build a Technical Presentation from Markdown & Diagrams
- **Actor**: Technical Presenter / Engineer
- **Preconditions**: A presentation directory containing `presentation.yaml`, `slides/`, and `dots/`.
- **Flow**:
  1. Author writes Markdown slides embedding PlantUML, Mermaid, Graphviz DOT, CSV tables, and D3.js charts.
  2. Author models slide ordering and branching links in `dots/main.dot` using `dx`/`dy`/`dz` relative offsets.
  3. Author executes `impress-again build ./my-deck -o ./out`.
  4. Tool parses YAML and DOT graphs, resolves 3D coordinates, compiles slides via Jinja2 templates, and outputs a runnable `impress.js` presentation.
- **Postconditions**: Opening `./out/index.html` renders all slides, diagrams, interactive tables, and charts seamlessly.

## UC-02: Distribute an Offline Single-File Presentation
- **Actor**: Presenter traveling or sharing via email/USB
- **Preconditions**: `single_file: true` in `presentation.yaml` (or `--single-file` CLI flag).
- **Flow**:
  1. Author runs `impress-again build ./my-deck -o ./dist --single-file`.
  2. `impress-again` inlines all CSS, vendored JS libraries, base64-encoded `.wasm` modules, images, SVGs, videos, CSV datasets, and Collada `.dae` models into a single `index.html`.
  3. Recipient double-clicks `index.html` directly from the local filesystem (`file://`).
- **Postconditions**: All slides, 3D Collada models, Graphviz WASM graphs, Mermaid diagrams, and dynamic tables work offline without a web server.

## UC-03: Navigate Non-Linear Graph Decks with Dynamic Masking
- **Actor**: Presenter delivering a large (100+ slide) architecture briefing
- **Preconditions**: Presentation defines multiple `.dot` files merged by node `id`, with `masking.mode: hops` and `masking.hops: 2`.
- **Flow**:
  1. Presenter opens the deck; `impress.js` computes undirected BFS hop distances (via `graph_mask.wasm` when `use_wasm: true`).
  2. Only slides within 2 hops of the active slide are displayed; distant slides are hidden and their WebGL/video resources paused.
  3. Presenter uses either generated navigation slides (`navigation.mode: slides`), the floating HUD (`navigation.mode: widgets`), or slide links (`[Details](#deep-dive)`) to branch dynamically.
- **Postconditions**: Smooth 60 FPS transitions even on very large decks.

## UC-04: Present Interactive 3D CAD/Collada Models & Visual Media
- **Actor**: Hardware / Systems Architect
- **Preconditions**: `.dae` Collada model, `.svg` schematics, and `.html` interactive widgets placed in `slides/`.
- **Flow**:
  1. Author references `.dae`, `.svg`, and `.html` files in `dots/*.dot` with `slideType="collada"`, `slideType="svg"`, and `slideType="html"`.
  2. Author builds the deck and navigates to the Collada slide.
  3. Three.js initializes lazily on slide entry with OrbitControls for interactive rotation/zoom, and pauses the render loop on slide exit.

## UC-05: Customize Branding via Presentation & Slide Templates
- **Actor**: Corporate / Team Lead
- **Preconditions**: Custom Jinja2 templates placed in `<presentation>/templates/` or a shared template directory.
- **Flow**:
  1. Lead overrides `presentation.html.j2`, `style.css`, or a specific slide template like `slides/markdown.html.j2`.
  2. `impress-again` resolves overrides ahead of built-in templates.
- **Postconditions**: Presentation renders with custom branding while inheriting all standard slide types.

## UC-06: Validate and Preview Locally
- **Actor**: Presentation Author
- **Flow**:
  1. Author runs `impress-again validate ./my-deck` to catch missing slide files, broken internal links, invalid YAML keys, or malformed DOT syntax before building.
  2. Author runs `impress-again serve ./out` to preview the built deck over HTTP.

## UC-07: Automated CI/CD Presentation Rendering & Documentation
- **Actor**: DevOps / CI Pipeline (Gitea Actions & GitHub Actions)
- **Flow**:
  1. On commit/PR, Gitea Actions runs `pytest`, builds the presentation integration suites, and invokes `mkdocs-kit` to generate documentation artifacts.
  2. Downstream repositories reuse the example GitHub Actions workflow to render presentations automatically on push.
