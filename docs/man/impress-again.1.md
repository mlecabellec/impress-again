---
title: impress-again
section: 1
date: December 2026
version: 0.1.0
manual: impress-again User Manual
description: Autonomous impress.js presentation generator from YAML, DOT graphs, and Markdown
---

# IMPRESS-AGAIN(1) - Autonomous impress.js presentation generator

## SYNOPSIS
**impress-again** [**-h** | **--help**] [**--version**] *command* [*options*] [*args*]

## DESCRIPTION
**impress-again** is an autonomous command-line presentation generator that transforms declarative presentation projects—composed of `presentation.yaml`, Graphviz `.dot` topology graphs in `dots/`, and rich slide sources in `slides/`—into interactive 3D HTML5 presentations powered by **impress.js**.

The standalone binary embeds all Jinja2 presentation/slide templates (`default` and `light` themes) and third-party JavaScript/WebAssembly libraries (`impress.js` v2.0.0 with dynamic slide masking, `graph_mask.wasm`, D3.js v7, `d3-cloud`, Mermaid v11, `@hpcc-js/wasm-graphviz`, Three.js + `ColladaLoader` + `OrbitControls`, Pako, KaTeX with inlined `.woff2` fonts, and build-time Pygments).

## COMMANDS

- **init** *directory* [**--title** *TEXT*]
  Scaffold a starter presentation project with `presentation.yaml`, `dots/main.dot`, and sample Markdown slides.

- **validate** *presentation_dir* [**--create-missing**] [**--auto-position**] [**--layout** *layered3d|helix|sphere|grid3d*] [**--overwrite-positions**]
  Validate `presentation.yaml`, parse and merge all `dots/*.dot` files, verify referenced slide source files, syntax-check Python HTML snippets via AST, and report broken internal `#slide-id` links. With `--create-missing`, creates starter stubs for missing slides. With `--auto-position`, computes collision-free 3D `(x, y, z, rx, ry, rz)` coordinates and persists them into `dots/*.dot`.

- **build** *presentation_dir* [**-o** | **--output** *DIR*] [**--single-file** | **--multi-file**] [**--wasm** | **--no-wasm**] [**--allow-python** | **--no-python**] [**--embed-videos** | **--external-videos**] [**--offline-plantuml** | **--remote-plantuml**]
  Render the presentation into either a multi-file directory or a portable single-file HTML5 presentation (`index.html`, keeping video files external in `assets/media/` by default) usable offline in air-gapped environments.

- **serve** *directory* [**--host** *127.0.0.1*] [**--port** *8080*] [**--watch**] [**-o** *DIR*]
  Start a local HTTP preview server with MIME mappings for `.wasm`, `.svg`, `.dae`, `.mp4`, `.webm`, and `.js`. With `--watch`, monitors a source presentation directory, auto-rebuilds on edits, and live-reloads browsers.

- **help** [*topic*]
  Display the built-in detailed reference manual. Supported topics: `all`, `yaml`, `dot`, `markdown`, `slides`, `masking`, `templates`, `examples`.

## SUPPORTED SLIDE TYPES
- **markdown** (`.md`): PlantUML (remote or offline local CLI), Mermaid, Graphviz DOT, dynamic CSV tables (paging/filtering/sorting), custom D3.js scripts, D3 bar/line/word-cloud charts, autonomous embedded HTML5 video player, build-time Python HTML snippets (`python-html`), 4-layer Markdown-native animations (`incremental`, `fragment`, `animate`, stepped code focus, `svg-steps`, WAAPI `timeline`), multi-column layouts, speaker notes (`::: notes`), offline KaTeX math, build-time Pygments highlighting, SVG/image media, and `#slide-id` links.
- **svg** (`.svg`), **html** (`.html`), **collada** (`.dae` via Three.js), **plantuml** (`.puml`), **dot** (`.dot`), **mermaid** (`.mmd`), **video** (`.mp4`/`.webm`/`.ogv`/`.mov`), **python** (`.py`), and **navigation** slides.

## DYNAMIC MASKING MODES
Configured in `presentation.yaml` under `masking.mode`:
- **all**: Show all slides.
- **active**: Show only the active slide.
- **neighbors**: Show active slide and directly connected slides (1 hop).
- **hops**: Show active slide and all slides within undirected distance `<= masking.hops`.

## EXAMPLES
```
impress-again init my-deck --title "Architecture Review"
impress-again validate my-deck --create-missing
impress-again build my-deck -o build/my-deck --single-file
impress-again serve build/my-deck --port 8080
impress-again help markdown
```

## EXIT STATUS
- **0**: Command succeeded.
- **1**: Validation error, missing file, or build failure.
- **2**: Invalid command-line syntax.

## AUTHOR
impress-again contributors.
