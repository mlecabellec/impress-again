# impress-again

Autonomous Python presentation generator producing interactive 3D **impress.js** presentations from `presentation.yaml`, Graphviz `.dot` topology graphs, and rich slide sources.

## Highlights

- **Single Autonomous Binary**: Packaged with PyInstaller (`scripts/build_binary.py`) including all templates (`default` & `light` themes) and vendored JavaScript/WebAssembly/KaTeX libraries.
- **Multi-DOT Graph Layout & Auto-3D Positioning**: Combines all `dots/*.dot` files into a unified 3D navigation graph with absolute/relative positioning plus `validate --auto-position --layout [layered3d|helix|sphere|grid3d]` to persist collision-free 3D coordinates into `dots/*.dot`.
- **Rich Slide Types & Air-Gapped Extensions**:
  - `markdown`: PlantUML (remote or `--offline-plantuml` build-time SVG), Mermaid, Graphviz DOT, dynamic CSV tables, D3.js charts/word-cloud/custom scripts, **autonomous embedded HTML5 video player** (` ```video ` & inline attributes), **build-time Python HTML snippets** (` ```python-html `), **4-layer Markdown-native animations** (`::: incremental`, `::: fragment`, `::: animate`, stepped code `{1-2 | 4-6 | all}`, `::: svg-steps`, WAAPI ` ```timeline `), multi-column layouts (`::: columns`), speaker notes (`::: notes`), offline KaTeX math, build-time Pygments highlighting, and internal slide links.
  - `svg`, `html`, `collada` (Three.js), `plantuml`, `dot`, `mermaid`, `video`, `python` (`.py`), and auto-generated `navigation` slides.
- **Presenter & Authoring Tools**: Dual-screen Presenter Console (`P`), Laser Pointer (`L`), Chalkboard Drawing Overlay (`D`/`C`), `@media print` PDF handouts, and live-reload dev server (`impress-again serve <deck> --watch`).
- **Dynamic Masking in `impress.js`**: Owned `impress.js` v2.0.0 extended with `all`, `active`, `neighbors`, and `hops` (`N`) undirected graph masking powered by `graph_mask.wasm` (with pure-JS fallback) and lazy media pausing/unmounting.
- **Portable Air-Gapped Single-File HTML**: Embeds CSS, JS, WASM (base64), KaTeX fonts, images, SVGs, CSV data, and Collada `.dae` XML models into a single `.html` file usable offline via `file://`, while keeping video files external in `assets/media/` by default (`--embed-videos` optional).

## Quick Start

```bash
# Install dependencies with uv
uv sync

# Run tests
uv run pytest

# Scaffold, validate, build, and preview a presentation
uv run impress-again init demo-deck
uv run impress-again validate demo-deck
uv run impress-again build demo-deck -o build/demo-deck --single-file
uv run impress-again serve build/demo-deck --port 8080

# Build standalone Linux binary
uv run python scripts/build_binary.py

# Build mkdocs-kit documentation
./tools/mkdocs-kit build
```

## Automated Build Helpers

Self-documented Linux helper scripts in [`helpers/`](helpers/README.md) automate prerequisite detection, virtual environment setup (`uv` or standard `python3 -m venv` + `pip`), dependency installation, testing, PyInstaller binary packaging, and documentation builds:

```bash
./helpers/check-prereqs.sh      # Detect system prerequisites & distro-specific fixes
./helpers/setup-venv.sh         # Prepare or verify .venv
./helpers/setup-deps.sh         # Install & verify Python dependencies
./helpers/build.sh              # Full build: tests + standalone binary + smoke tests + docs
```

## Third-Party Components, Licenses & Acknowledgments

**impress-again** is built upon and bundles several outstanding open-source projects so that generated presentations remain fully autonomous and usable in air-gapped environments.

**Many thanks to all the authors, maintainers, and contributors** of the projects listed below for their remarkable work and generosity in sharing it with the open-source community. Every third-party component remains the property of its respective copyright holders and is used and redistributed in accordance with its original license terms (with full vendored license texts preserved under `src/impress_again/vendor/`).

### Included / Vendored Client-Side Libraries

| Component | Role | Owner / Authors | License | Project Home |
| :--- | :--- | :--- | :--- | :--- |
| **impress.js** *(modified)* | 3D spatial presentation engine + dynamic graph masking | Bartek Szopka & contributors | MIT | [impress.js.org](https://impress.js.org) · [GitHub](https://github.com/impress/impress.js) |
| **D3.js** | Bar/line charts & custom data visualizations | Mike Bostock | ISC | [d3js.org](https://d3js.org) · [GitHub](https://github.com/d3/d3) |
| **d3-cloud** | Word-cloud layout engine | Jason Davies | BSD-3-Clause | [GitHub](https://github.com/jasondavies/d3-cloud) |
| **Mermaid** | Client-side diagram & flowchart rendering | Knut Sveidqvist & contributors | MIT | [mermaid.js.org](https://mermaid.js.org) · [GitHub](https://github.com/mermaid-js/mermaid) |
| **@hpcc-js/wasm-graphviz** | WebAssembly Graphviz DOT rendering | HPCC Systems & Graphviz contributors | Apache-2.0 *(Graphviz: EPL-2.0)* | [GitHub](https://github.com/hpcc-systems/hpcc-js-wasm) · [graphviz.org](https://graphviz.org) |
| **Three.js** *(+ ColladaLoader & OrbitControls)* | Interactive 3D Collada (`.dae`) model viewer | Mr.doob & Three.js authors | MIT | [threejs.org](https://threejs.org) · [GitHub](https://github.com/mrdoob/three.js) |
| **pako** | Zlib/deflate compression for PlantUML encoding | Vitaly Puzrin & Andrei Tuputcyn | MIT | [GitHub](https://github.com/nodeca/pako) |
| **KaTeX** *(with inlined `.woff2` fonts)* | Offline LaTeX math rendering | Khan Academy & contributors | MIT | [katex.org](https://katex.org) · [GitHub](https://github.com/KaTeX/KaTeX) |

### Python Runtime Dependencies

| Component | Role | Owner / Authors | License | Project Home |
| :--- | :--- | :--- | :--- | :--- |
| **Click** | CLI framework | Pallets Projects | BSD-3-Clause | [click.palletsprojects.com](https://click.palletsprojects.com/) |
| **Jinja2** *(+ MarkupSafe)* | HTML presentation & slide templating | Pallets Projects | BSD-3-Clause | [jinja.palletsprojects.com](https://jinja.palletsprojects.com/) |
| **Python-Markdown** | Markdown parsing & extensions | Manfred Stienstra, Yuri Takhteyev & Waylan Limberg | BSD-3-Clause | [python-markdown.github.io](https://python-markdown.github.io/) |
| **pydot** *(+ pyparsing)* | DOT graph parsing & 3D position persistence | Ero Carrera, Peter Nowee & contributors *(pyparsing: Paul McGuire)* | MIT | [GitHub](https://github.com/pydot/pydot) |
| **Pygments** | Build-time code syntax highlighting | Georg Brandl & Pygments team | BSD-2-Clause | [pygments.org](https://pygments.org/) |
| **PyYAML** | YAML configuration & widget option parsing | Kirill Simonov & contributors | MIT | [pyyaml.org](https://pyyaml.org/) |

### Build, Packaging, Testing, Docs & Optional Integrations

| Component | Role | Owner / Authors | License | Project Home |
| :--- | :--- | :--- | :--- | :--- |
| **Hatchling** | PEP 517 Python build backend | Ofek Lev & PyPA | MIT | [hatch.pypa.io](https://hatch.pypa.io/) |
| **PyInstaller** | Standalone single-file executable packaging | Hartmut Goebel, Giovanni Bajo, David Vierra, David Cortesi, Martin Zibricky & contributors | GPL-2.0-or-later *(with bootloader exception)* | [pyinstaller.org](https://pyinstaller.org/) |
| **pytest** | Automated test runner | Holger Krekel & pytest-dev team | MIT | [docs.pytest.org](https://docs.pytest.org/) |
| **Beautiful Soup 4** | HTML verification in tests | Leonard Richardson | MIT | [crummy.com/software/BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/) |
| **uv** *(optional)* | Python environment & dependency manager | Astral Software Inc. | Apache-2.0 / MIT | [docs.astral.sh/uv](https://docs.astral.sh/uv/) |
| **MkDocs** & **Material for MkDocs** | Documentation site generation | Tom Christie / Martin Donath & contributors | BSD-2-Clause / MIT | [mkdocs.org](https://www.mkdocs.org/) · [squidfunk.github.io/mkdocs-material](https://squidfunk.github.io/mkdocs-material/) |
| **PlantUML** *(optional)* | Offline local CLI (`--offline-plantuml`) or remote SVG diagram server | Arnaud Roques & contributors | GPL-3.0-or-later *(other editions available)* | [plantuml.com](https://plantuml.com/) |

For additional details, see [docs/third-party-licenses.md](docs/third-party-licenses.md).
