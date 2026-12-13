# Embedded Diagrams (Offline PlantUML, Mermaid, Graphviz)

::: columns 1:1
### Offline PlantUML SVG

```plantuml
@startuml
actor Author
Author -> Builder : impress-again build --offline-plantuml
Builder -> HTML5 : Inline SVG (Zero Network)
@enduml
```
|||
### Mermaid v11 & Graphviz WASM

```mermaid
flowchart LR
  MD[Markdown] --> Engine[impress-again]
  DOT[DOT 3D Graph] --> Engine
  Engine --> Deck[Air-Gapped HTML5]
```

```dot
digraph G {
  rankdir=LR;
  node [shape=box, style=rounded, color="#38bdf8", fontcolor="#f8fafc"];
  edge [color="#94a3b8"];
  Parse -> Layout3D -> Render -> Bundle;
}
```
:::
