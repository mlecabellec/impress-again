# User Guide

## Presentation Directory Layout

```
my-presentation/
├── presentation.yaml
├── dots/
│   ├── main.dot
│   └── appendix.dot      # Optional additional DOT files (auto-merged)
├── slides/
│   ├── intro.md
│   ├── architecture.svg
│   ├── widget.html
│   ├── model.dae
│   ├── sequence.puml
│   ├── topology.dot
│   ├── flowchart.mmd
│   └── data/
│       └── metrics.csv
└── templates/            # Optional local Jinja2 template overrides
```

## `presentation.yaml` Reference

```yaml
title: "My Interactive Presentation"
author: "Engineering Team"
template: "default"              # Built-in name or filesystem path to custom template dir
first_slide: "intro"             # ID of the initial slide

single_file: false               # true -> embed all JS, CSS, WASM, media into one index.html
use_wasm: true                   # true -> use WASM engines (Graphviz WASM + graph_mask.wasm)

navigation:
  mode: "both"                   # slides | widgets | manual | both
  generate_overview: true        # Generate master graph navigation slide (when mode includes slides)
  generate_branch_hubs: true     # Generate hub slides for multi-branch nodes

masking:
  mode: "hops"                   # all | active | neighbors | hops
  hops: 2                        # Distance N when mode == "hops"

rendering:
  default_width: 1024
  default_height: 768
  transition_duration: 800
  plantuml_server: "https://www.plantuml.com/plantuml/svg"
  plantuml_offline: false        # true -> render PlantUML locally at build time (air-gapped)
  mermaid_theme: "dark"
  allow_python_snippets: true    # Enable ```python-html blocks and .py slides
  embed_videos: false            # Keep video files in assets/media/ even in --single-file mode
  code_highlight: true           # Build-time Pygments highlighting
  math: true                     # Offline vendored KaTeX math ($...$ / $$...$$)
```

> **Built-in Themes**: Set `template: "default"` (dark) or `template: "light"`, or point to a custom template directory.

## Automatic 3D Positioning (`validate --auto-position`)

```bash
# Persist collision-free 3D coordinates (x, y, z, rx, ry, rz) for unpositioned slides into dots/*.dot
impress-again validate my-deck --auto-position --layout layered3d

# Supported layouts: layered3d | helix | sphere | grid3d
# Add --overwrite-positions to recompute all slides
```

## DOT Graph Syntax (`dots/*.dot`)

```dot
digraph presentation {
  intro [
    id="intro",
    label="Welcome",
    file="intro.md",
    slideType="markdown",
    x=0, y=0, z=0, rx=0, ry=0, rz=0,
    width=1024, height=768, alpha=1.0
  ];

  arch [
    label="System Architecture",
    file="architecture.svg",
    slideType="svg",
    alpha=0.95
  ];

  intro -> arch [label="View Architecture", dx=1400, dy=0, dz=-200, drz=15];
}
```

## Markdown Slide Extensions

### Diagrams (PlantUML, Mermaid, Graphviz DOT)

````markdown
```plantuml
@startuml
Alice -> Bob: Hello impress-again
@enduml
```

```mermaid
flowchart LR
  YAML --> Builder --> HTML5
```

```dot
digraph G { A -> B -> C; }
```
````

### Dynamic CSV Tables

````markdown
```csv-table
file: data/metrics.csv
pageSize: 5
```
````

Or with inline CSV data:

````markdown
```csv-table
pageSize: 3
---
Service,LatencyMs,Status
API,12,OK
Auth,8,OK
Worker,45,WARN
```
````

### D3.js Charts & Custom Scripts

- **Bar graph from CSV**: ` ```d3-bar ` (`file:` or inline CSV, optional `x`, `y`, `title`, `color`)
- **Line graph from CSV**: ` ```d3-line ` (`file:` or inline CSV, optional `x`, `y`, `title`, `color`)
- **Word cloud from YAML**: ` ```d3-wordcloud ` (`file:` or inline YAML list of `{text, size}` or mapping `word: weight`)
- **Custom D3 script**: ` ```d3 ` (receives `container`, `d3`, `width`, `height`)

### Autonomous Embedded Video Player

- Dedicated `video` slideType (`.mp4`, `.webm`, `.ogv`, `.mov`) or Markdown inline attributes:
  `![Demo](media/demo.mp4){width=75% layout=left autoplay loop}`
- Or full YAML ` ```video ` block (`src`, `poster`, `caption`, `layout` [`center`|`left`|`right`|`full`|`cover`], `fit`, `width`, `height`, `aspect`, `autoplay`, `loop`, `muted`, `controls`, `start`, `end`, `playback_rate`).
- In `--single-file` mode, video files stay external in `assets/media/` by default (pass `--embed-videos` to base64-inline them).

### Build-Time Python HTML Snippets

- Use ` ```python-html ` blocks in Markdown or dedicated `python` (`.py`) slides to dynamically generate HTML via `render(ctx)`, `html = ...`, or `print(...)`.
- Helpers available in `ctx`: `read_file`, `read_csv`, `read_yaml`, `read_json`, `bundle_media`, `escape_html`.
- Control execution with `rendering.allow_python_snippets` or `--allow-python/--no-python`.

### 4-Layer Markdown-Native Animations

1. **Incremental lists & synced fragments**: `::: incremental fade-left ... :::` and `::: fragment 1 zoom-in ... :::` (effects: `fade-in`, `fade-up`, `fade-left`, `fade-right`, `zoom-in`, `highlight`, `strike`, `fade-out`).
2. **Entrance animations on slide enter**: `::: animate fade-up delay=200ms duration=500ms ... :::`.
3. **Stepped code focus & SVG walkthrough**: ```` ```python {1-2 | 4-6 | all} linenos ```` and `::: svg-steps #nodeA | #nodeB | all ... :::`.
4. **Declarative WAAPI timelines**: ` ```timeline ` YAML list of `{target, on: enter|click:N, effect, duration, delay, easing, keyframes}`.

### Multi-Column Layouts, Offline Math, Speaker Notes & Presenter Tools

- **Columns**: `::: columns 2:1 ... ||| ... :::` (or nested `::: col` blocks).
- **Offline KaTeX Math**: `$E = mc^2$` and `$$...$$` (vendored JS/CSS with inlined `.woff2` fonts).
- **Speaker Notes & Shortcuts**: `::: notes ... :::` — press **P** for Presenter Console, **L** for Laser Pointer, **D** for Drawing Mode (**C** to clear), and browser Print for clean `@media print` PDF handouts.

### Media & Slide Links

- Images & SVG: `![Diagram](diagram.svg)` or `![Photo](photo.png)`
- Slide links: `[Jump to Architecture](#arch)` (smoothly transitions via `impress().goto('arch')`)

## CLI Commands

```bash
impress-again init <dir>                                          # Scaffold a starter presentation
impress-again validate <dir> [--create-missing] [--auto-position --layout layered3d]
impress-again build <dir> -o <out> [--single-file] [--offline-plantuml] [--allow-python|--no-python]
impress-again serve <out> [--port 8080]                           # Preview built presentation
impress-again serve <deck> --watch [--port 8080]                  # Live-reload dev server
impress-again help [topic]                                        # Built-in offline reference manual
```

For automated Linux environment setup, testing, standalone binary packaging, and documentation builds, see [Build Helpers](build-helpers.md).
