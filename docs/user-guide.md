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
  mermaid_theme: "dark"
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

### Media & Slide Links

- Images & SVG: `![Diagram](diagram.svg)` or `![Photo](photo.png)`
- Videos: `![Demo video](demo.mp4)` (automatically rendered as an HTML5 `<video controls>` element and embedded in single-file mode)
- Slide links: `[Jump to Architecture](#arch)` (smoothly transitions via `impress().goto('arch')`)

## CLI Commands

```bash
impress-again init <dir>                     # Scaffold a starter presentation
impress-again validate <dir> [--create-missing] # Validate YAML, DOT graphs, files, and links (optional stub creation)
impress-again build <dir> -o <out> [--single-file] [--wasm / --no-wasm]
impress-again serve <out> [--port 8080]      # Preview built presentation locally
impress-again help [topic]                   # Built-in offline reference manual
```

For automated Linux environment setup, testing, standalone binary packaging, and documentation builds, see [Build Helpers](build-helpers.md).
