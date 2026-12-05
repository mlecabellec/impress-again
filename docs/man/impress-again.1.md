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
**impress-again** [*command*] [*options*] [*args*]

## DESCRIPTION
**impress-again** generates interactive 3D spatial presentations powered by **impress.js** from a declarative directory containing `presentation.yaml`, Graphviz `.dot` topology graphs in `dots/`, and slide sources in `slides/`.

## COMMANDS
- **init** *directory*
  Scaffold a starter presentation project with `presentation.yaml`, `dots/`, and `slides/`.

- **validate** *presentation_dir*
  Validate `presentation.yaml`, parse and merge all `.dot` files, verify referenced slide assets, and report broken internal links.

- **build** *presentation_dir* [**-o** *output_dir*] [**--single-file**] [**--wasm** | **--no-wasm**]
  Render the presentation into either a multi-file directory or a single self-contained HTML5 file.

- **serve** *output_dir* [**--host** *127.0.0.1*] [**--port** *8080*]
  Start a local HTTP preview server for a built presentation.

## AUTHOR
impress-again contributors.
