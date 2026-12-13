# Third-Party Components, Licenses & Acknowledgments

**impress-again** is built upon the shoulders of outstanding open-source projects. To ensure fully autonomous, air-gapped operation and single-file portability, several client-side JavaScript, CSS, font, and WebAssembly libraries are vendored directly inside `src/impress_again/vendor/` alongside Python runtime and build dependencies.

## Statement on Third-Party Usage & Acknowledgments

We extend our **sincere and heartfelt thanks** to all authors, maintainers, and contributors of the open-source libraries, frameworks, and tools listed below. Without their remarkable engineering, creativity, and generosity in sharing their work under open-source licenses, **impress-again** would not be possible.

Each third-party component remains the intellectual property of its respective copyright holders and is used, redistributed, and embedded in strict accordance with its original license terms. Complete license texts for all vendored client-side assets are preserved under `src/impress_again/vendor/`. Where modifications have been made (such as dynamic graph-distance slide masking in our bundled copy of `impress.js`), original copyright notices and license headers are retained intact.

---

## 1. Included / Vendored Client-Side Components

These libraries are bundled directly in `src/impress_again/vendor/` and embedded into generated presentations so decks run 100% offline in air-gapped environments.

| Component | Role in impress-again | Copyright Owner / Authors | License | Project Home |
| :--- | :--- | :--- | :--- | :--- |
| **impress.js** *(modified)* | Core 3D spatial presentation engine (extended with dynamic graph masking) | Bartek Szopka & impress.js contributors | MIT License | [impress.js.org](https://impress.js.org) · [GitHub](https://github.com/impress/impress.js) |
| **D3.js** | Data-driven bar/line charts and custom interactive visualizations | Mike Bostock | ISC License | [d3js.org](https://d3js.org) · [GitHub](https://github.com/d3/d3) |
| **d3-cloud** | Word-cloud layout engine for `d3-wordcloud` blocks | Jason Davies | BSD-3-Clause License | [GitHub](https://github.com/jasondavies/d3-cloud) |
| **Mermaid** | Client-side diagram and flowchart rendering (`mermaid` blocks & slides) | Knut Sveidqvist & Mermaid contributors | MIT License | [mermaid.js.org](https://mermaid.js.org) · [GitHub](https://github.com/mermaid-js/mermaid) |
| **@hpcc-js/wasm-graphviz** | WebAssembly Graphviz DOT renderer (`dot` / `graphviz` blocks & slides) | HPCC Systems (LexisNexis Risk Solutions) & Graphviz contributors | Apache-2.0 License *(Graphviz: EPL-2.0)* | [GitHub](https://github.com/hpcc-systems/hpcc-js-wasm) · [graphviz.org](https://graphviz.org) |
| **Three.js** *(+ ColladaLoader & OrbitControls)* | Interactive 3D Collada (`.dae`) model viewer | Mr.doob & Three.js authors | MIT License | [threejs.org](https://threejs.org) · [GitHub](https://github.com/mrdoob/three.js) |
| **pako** | Client-side zlib/deflate compression for PlantUML URL encoding | Vitaly Puzrin & Andrei Tuputcyn | MIT License | [GitHub](https://github.com/nodeca/pako) |
| **KaTeX** *(with inlined `.woff2` fonts)* | Offline LaTeX math typesetting (`$...$` and `$$...$$`) | Khan Academy & KaTeX contributors | MIT License | [katex.org](https://katex.org) · [GitHub](https://github.com/KaTeX/KaTeX) |

---

## 2. Python Runtime Dependencies

These Python packages are declared in `pyproject.toml` and packaged into the standalone binary.

| Component | Role in impress-again | Copyright Owner / Authors | License | Project Home |
| :--- | :--- | :--- | :--- | :--- |
| **Click** | Command-line interface (`init`, `validate`, `build`, `serve`, `help`) | Pallets Projects | BSD-3-Clause License | [click.palletsprojects.com](https://click.palletsprojects.com/) · [GitHub](https://github.com/pallets/click) |
| **Jinja2** *(+ MarkupSafe)* | Presentation and slide HTML template rendering & override hierarchy | Pallets Projects | BSD-3-Clause License | [jinja.palletsprojects.com](https://jinja.palletsprojects.com/) · [GitHub](https://github.com/pallets/jinja) |
| **Python-Markdown** | Markdown parsing and extension pipeline (`tables`, `attr_list`, `admonition`, etc.) | Manfred Stienstra, Yuri Takhteyev & Waylan Limberg | BSD-3-Clause License | [python-markdown.github.io](https://python-markdown.github.io/) · [GitHub](https://github.com/Python-Markdown/markdown) |
| **pydot** *(+ pyparsing)* | Multi-file Graphviz `.dot` parsing, merging, and 3D auto-position persistence | Ero Carrera, Peter Nowee & pydot contributors *(pyparsing: Paul McGuire)* | MIT License | [GitHub (pydot)](https://github.com/pydot/pydot) · [GitHub (pyparsing)](https://github.com/pyparsing/pyparsing) |
| **Pygments** | Build-time syntax highlighting and line-focus rendering for fenced code blocks | Georg Brandl & Pygments team | BSD-2-Clause License | [pygments.org](https://pygments.org/) · [GitHub](https://github.com/pygments/pygments) |
| **PyYAML** | Parsing `presentation.yaml` and YAML options in Markdown widgets | Kirill Simonov & PyYAML contributors | MIT License | [pyyaml.org](https://pyyaml.org/) · [GitHub](https://github.com/yaml/pyyaml) |

---

## 3. Build, Packaging, Testing & Documentation Tools

These tools are used to build, package, test, and document **impress-again**.

| Component | Role | Copyright Owner / Authors | License | Project Home |
| :--- | :--- | :--- | :--- | :--- |
| **Hatchling** | PEP 517 Python package build backend | Ofek Lev & PyPA | MIT License | [hatch.pypa.io](https://hatch.pypa.io/) · [GitHub](https://github.com/pypa/hatch) |
| **PyInstaller** | Single-file standalone executable packaging | Hartmut Goebel, Giovanni Bajo, David Vierra, David Cortesi, Martin Zibricky & contributors | GPL-2.0-or-later *(with bootloader exception)* | [pyinstaller.org](https://pyinstaller.org/) · [GitHub](https://github.com/pyinstaller/pyinstaller) |
| **pytest** | Automated unit and integration test suite | Holger Krekel & pytest-dev team | MIT License | [docs.pytest.org](https://docs.pytest.org/) · [GitHub](https://github.com/pytest-dev/pytest) |
| **Beautiful Soup 4** | HTML verification in integration tests | Leonard Richardson | MIT License | [crummy.com/software/BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/) |
| **uv** *(optional)* | Fast Python environment and dependency manager | Astral Software Inc. | Apache-2.0 / MIT Dual License | [docs.astral.sh/uv](https://docs.astral.sh/uv/) · [GitHub](https://github.com/astral-sh/uv) |
| **MkDocs** & **Material for MkDocs** | Static documentation site generation (via `mkdocs-kit`) | Tom Christie (MkDocs) / Martin Donath (Material) & contributors | BSD-2-Clause / MIT License | [mkdocs.org](https://www.mkdocs.org/) · [squidfunk.github.io/mkdocs-material](https://squidfunk.github.io/mkdocs-material/) |

---

## 4. Optional External Integrations

| Component | Role | Copyright Owner / Authors | License | Project Home |
| :--- | :--- | :--- | :--- | :--- |
| **PlantUML** *(optional)* | Offline local CLI (`--offline-plantuml`) or remote server for PlantUML SVG diagrams | Arnaud Roques & PlantUML contributors | GPL-3.0-or-later *(EPL/MIT/Apache/LGPL editions also available)* | [plantuml.com](https://plantuml.com/) · [GitHub](https://github.com/plantuml/plantuml) |
| **MDN CC0 Sample Video** *(tests/samples)* | Short 5s H.264/AAC MP4 clip (`flower.mp4`) used in sample presentations | MDN Web Docs / Mozilla contributors | CC0 1.0 Public Domain | [MDN Interactive Examples](https://github.com/mdn/interactive-examples) |
