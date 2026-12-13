# impress-again

**impress-again** is an autonomous Python presentation generator that builds interactive 3D spatial presentations powered by **impress.js**.

It transforms declarative presentation projects—composed of a `presentation.yaml` configuration file, Graphviz `.dot` topology graphs, and rich slide source files—into standalone multi-file or single-file HTML5 presentations, packaged as an all-in-one Linux executable binary.

## Key Capabilities

- **Autonomous All-in-One Binary**: Packaged via PyInstaller with all templates and third-party JavaScript/WebAssembly libraries vendored directly in the source tree.
- **Graph-Driven 3D Slide Layout**: Define slides and navigation edges across one or more `.dot` files with absolute (`x, y, z, rx, ry, rz`) and relative (`dx, dy, dz, drx, dry, drz`) positioning.
- **Rich Slide Types**: Markdown (with embedded PlantUML, Mermaid, Graphviz, dynamic CSV tables, D3.js charts/word clouds, SVG/image/video media, internal slide links), SVG, HTML, Collada 3D (Three.js), direct PlantUML/DOT/Mermaid slides, and auto-generated Navigation slides.
- **Dynamic Slide Masking**: Modified `impress.js` v2.0.0 with configurable graph-distance masking (`all`, `active`, `neighbors`, `hops`) backed by a WebAssembly BFS engine (`graph_mask.wasm`) and lazy media lifecycle management.
- **Single-File Output**: Bundle HTML, CSS, JS, WASM modules, images, videos, SVGs, CSVs, and Collada `.dae` models into a single portable `.html` file that runs offline even over `file://`.
- **Extensible Jinja2 Templates**: Override presentation themes and per-slide-type templates cleanly.
- **Automated Linux Build Helpers**: Self-documented scripts in `helpers/` automate prerequisite detection, virtual environment setup (`uv` or `python3 -m venv`), dependency installation, testing, binary packaging, and documentation builds.

## Quick Start

```bash
# Initialize a new presentation scaffold
impress-again init my-deck

# Validate configuration, DOT graphs, and slide assets
# (add --create-missing to auto-generate starter stubs for missing slide files)
impress-again validate my-deck

# Build the presentation
impress-again build my-deck -o build/my-deck

# Preview locally in a browser
impress-again serve build/my-deck --port 8080
```

### Building from Source

```bash
# Detect prerequisites, prepare .venv, install dependencies, run tests, build binary & docs
./helpers/build.sh
```

## Third-Party Components & Acknowledgments

**impress-again** incorporates and relies on many remarkable open-source libraries (including `impress.js`, `D3.js`, `d3-cloud`, `Mermaid`, `@hpcc-js/wasm-graphviz`, `Three.js`, `pako`, `KaTeX`, `Click`, `Jinja2`, `Python-Markdown`, `pydot`, `Pygments`, `PyYAML`, `PyInstaller`, and optional `PlantUML`). Many thanks to all their authors and maintainers!

See [Third-Party Components, Licenses & Acknowledgments](third-party-licenses.md) for the complete inventory, license terms, copyright owners, and project links.
