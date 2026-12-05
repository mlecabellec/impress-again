## PlantUML Sequence

```plantuml
@startuml
actor Author
participant "impress-again" as CLI
participant "Browser Runtime" as UI
Author -> CLI: build presentation
CLI -> UI: index.html + graph_mask.wasm
UI --> Author: interactive 3D deck
@enduml
```

## Mermaid Flowchart

```mermaid
flowchart LR
  MD[Markdown Slide] --> PUML[PlantUML SVG]
  MD --> MMD[Mermaid SVG]
  MD --> DOT[Graphviz WASM]
```

## Graphviz DOT

```dot
digraph G {
  rankdir=LR;
  node [shape=box, style=filled, fillcolor="#1e293b", fontcolor="#f8fafc", color="#38bdf8"];
  edge [color="#94a3b8"];
  YAML -> Parser -> Renderer -> HTML5;
}
```

[Next: D3 Charts](#charts) · [Back to Intro](#intro)
