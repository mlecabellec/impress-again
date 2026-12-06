# impress-again

Autonomous Python presentation generator producing interactive 3D **impress.js** presentations from `presentation.yaml`, Graphviz `.dot` topology graphs, and rich slide sources.

## Highlights

- **Single Autonomous Binary**: Packaged with PyInstaller (`scripts/build_binary.py`) including all templates and vendored JavaScript/WebAssembly libraries.
- **Multi-DOT Graph Layout**: Combines all `dots/*.dot` files into a unified 3D navigation graph with absolute (`x, y, z, rx, ry, rz`) and relative (`dx, dy, dz, drx, dry, drz`) positioning plus deterministic grid fallback.
- **Rich Slide Types**:
  - `markdown`: PlantUML (SVG), Mermaid, Graphviz DOT, dynamic CSV tables (paging, filtering, sorting), custom D3.js scripts, pre-configured D3 bar/line/word-cloud charts, images/SVG/video embedding, internal slide links.
  - `svg`, `html`, `collada` (Three.js + ColladaLoader + OrbitControls), `plantuml`, `dot`, `mermaid`, and auto-generated `navigation` slides.
- **Dynamic Masking in `impress.js`**: Owned `impress.js` v2.0.0 extended with `all`, `active`, `neighbors`, and `hops` (`N`) undirected graph masking powered by `graph_mask.wasm` (with pure-JS fallback) and lazy media pausing/unmounting.
- **Single-File Portable HTML**: Embeds CSS, JS, WASM (base64), images, SVGs, videos, CSV data, and Collada `.dae` XML models into a single `.html` file usable offline via `file://`.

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
