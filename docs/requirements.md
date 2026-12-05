# Requirements Specification

This document records the formal functional and non-functional requirements for **impress-again**.

## 1. Distribution & Autonomy

| ID | Priority | Requirement |
| :--- | :--- | :--- |
| **REQ-001** | Must | The project shall be implemented in Python (`uv` + `pyproject.toml`) and named `impress-again`. |
| **REQ-002** | Must | The project shall produce an autonomous all-in-one executable binary (PyInstaller, targeting Linux x86_64) embedding all templates and third-party JS/WASM dependencies. |
| **REQ-003** | Must | All required third-party JavaScript and WebAssembly libraries (including an owned copy of latest `impress.js`) shall be vendored in the source tree. |
| **REQ-004** | Must | Generated presentations shall operate without external runtime CDNs for bundled libraries (D3.js, d3-cloud, Mermaid, Three.js + ColladaLoader, Graphviz WASM, Pako, `impress.js`, `graph_mask.wasm`). |

## 2. Presentation Generation & Output Modes

| ID | Priority | Requirement |
| :--- | :--- | :--- |
| **REQ-010** | Must | The primary output artifact shall be an interactive `impress.js` HTML5 presentation. |
| **REQ-011** | Must | A configuration option (`single_file: true`) shall produce a single self-contained HTML file with embedded CSS, JavaScript, WebAssembly (base64), images, SVGs, videos, CSV data, and Collada models. |
| **REQ-012** | Must | A configuration option (`use_wasm: true`) shall enable WebAssembly modules for heavy non-DOM workloads (Graphviz `@hpcc-js/wasm-graphviz` and the `graph_mask.wasm` BFS masking engine) and embed `.wasm` payloads cleanly in single-file mode. |

## 3. Template System

| ID | Priority | Requirement |
| :--- | :--- | :--- |
| **REQ-020** | Must | The generator shall support Jinja2 **presentation templates** defining overall document layout, styling, and client runtime wiring. |
| **REQ-021** | Must | The generator shall support Jinja2 **slide templates** selected by each slide's `slideType` attribute. |
| **REQ-022** | Must | Template lookup shall follow a deterministic override chain: presentation-local `templates/` -> custom template path in `presentation.yaml` -> built-in presentation theme -> built-in default slide templates. |
| **REQ-023** | Must | The project shall ship with at least one built-in presentation template and at least one built-in slide template for every supported slide type. |

## 4. Supported Slide Types

| ID | Priority | Requirement |
| :--- | :--- | :--- |
| **REQ-030** | Must | **Markdown slides** (`markdown`) rendered from `.md` files shall support: |
| **REQ-030a** | Must | PlantUML diagrams rendered as SVG (client-side encoder + configurable PlantUML/Kroki server, zero host Java dependency). |
| **REQ-030b** | Must | Image and video inclusion, including SVG (auto-detecting video/SVG extensions in Markdown image syntax). |
| **REQ-030c** | Must | Dynamic tables populated from inline or external CSV data with client-side paging, filtering, and column sorting. |
| **REQ-030d** | Must | Custom D3.js diagram scripts (` ```d3 `) executed inside isolated slide containers. |
| **REQ-030e** | Must | Pre-configured D3.js charts: bar graph from CSV (` ```d3-bar `), line graph from CSV (` ```d3-line `), and word cloud from YAML (` ```d3-wordcloud `). |
| **REQ-030f** | Must | Mermaid (` ```mermaid `) and Graphviz DOT (` ```dot `) diagrams rendered client-side. |
| **REQ-030g** | Must | Internal links to other slides using their slide `id` (`[label](#slide-id)`). |
| **REQ-031** | Must | **SVG slides** (`svg`) rendered directly from `.svg` files. |
| **REQ-032** | Must | **HTML slides** (`html`) rendered directly from `.html` fragment/document files. |
| **REQ-033** | Must | **Collada 3D slides** (`collada`) rendering `.dae` models interactively via Three.js (`ColladaLoader` + `OrbitControls`), working offline including over `file://`. |
| **REQ-034** | Must | **Direct diagram slides** rendered straight from `.puml`/`.plantuml` (`plantuml`), `.dot`/`.gv` (`dot`), or `.mmd`/`.mermaid` (`mermaid`) source files. |
| **REQ-035** | Must | **Navigation slides** (`navigation`) automatically generated from the presentation navigation graph to jump between slides via defined links. |

## 5. Presentation Input Format

| ID | Priority | Requirement |
| :--- | :--- | :--- |
| **REQ-040** | Must | Presentations shall be defined by `presentation.yaml`, a `slides/` directory, and a `dots/` directory. |
| **REQ-041** | Must | `presentation.yaml` shall specify the presentation template, `first_slide` ID, and configuration keys covering rendering options, single-file output, WebAssembly usage, navigation mode, masking mode/hops, and PlantUML server URL. |
| **REQ-042** | Must | All `.dot` files in `dots/` shall be merged into a unified graph keyed by node `id` (defaulting to the DOT node identifier). |
| **REQ-043** | Must | DOT nodes shall support custom attributes: `file`, `id`, `label`, `slideType`, `x`, `y`, `z`, `rx`, `ry`, `rz`, `width`, `height`, `alpha` (and optional `scale`). |
| **REQ-044** | Must | DOT edges shall support custom attributes: `label`, `dx`, `dy`, `dz`, `drx`, `dry`, `drz`. Relative offsets apply to the target node when it lacks explicit absolute coordinates/rotations, resolved via BFS from `first_slide` with a deterministic grid fallback for unpositioned slides. |

## 6. Dynamic Masking & Navigation

| ID | Priority | Requirement |
| :--- | :--- | :--- |
| **REQ-050** | Must | The bundled `impress.js` shall be modified to support dynamic slide masking to preserve high rendering performance on large slide decks. |
| **REQ-051** | Must | Dynamic masking shall support four configurable modes: `all` (all slides), `active` (active slide only), `neighbors` (active slide + directly connected slides), and `hops` (active slide + all slides within undirected graph distance <= `N`, configurable via `masking.hops`). |
| **REQ-052** | Must | Masked slides shall be hidden via `display: none` / CSS visibility optimization and heavy widgets (Three.js scenes, videos, charts) shall be lazily mounted/paused when hidden. |
| **REQ-053** | Must | Navigation shall support `slides` (auto-generated graph-map + branch hub slides), `widgets` (floating/side navigation HUD with labeled links), `manual` (slide-internal links only), and `both` (`slides` + `widgets`). |

## 7. Quality, Documentation & CI/CD

| ID | Priority | Requirement |
| :--- | :--- | :--- |
| **REQ-060** | Must | Three integration test presentations covering every supported slide type and major feature mode shall be included in the repository. |
| **REQ-061** | Must | Documentation shall be initialized and maintained with `mkdocs-kit`, and the latest `mkdocs-kit` release binary shall be stored in `tools/`. |
| **REQ-062** | Must | A Gitea Actions workflow (`.gitea/workflows/`) shall execute the automated test suite and render `mkdocs-kit` documentation. |
| **REQ-063** | Must | An example GitHub Actions workflow (`.github/workflows/`) demonstrating presentation rendering shall be provided. |
