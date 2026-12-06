# Build & Environment Helpers

Self-documented Bash helper scripts that automate prerequisite detection, virtual environment preparation, Python dependency installation, testing, PyInstaller binary packaging, and MkDocs-Kit documentation builds for **impress-again** across all common Linux distributions.

## Directory Layout

```text
helpers/
├── README.md          # This documentation
├── check-prereqs.sh   # System & toolchain prerequisite detector
├── setup-venv.sh      # Idempotent virtual environment preparation (uv or python3 -m venv)
├── setup-deps.sh      # Python dependency installation & import verification (uv or pip)
├── build.sh           # End-to-end build orchestrator (tests, binary, smoke test, docs)
└── lib/
    └── common.sh      # Shared logging, OS/distro detection, Python & uv discovery
```

## Quick Start

```bash
# Run the complete build pipeline (prereqs -> venv -> deps -> pytest -> binary -> smoke -> docs)
./helpers/build.sh

# Or run individual stages:
./helpers/check-prereqs.sh             # Verify host Linux prerequisites
./helpers/setup-venv.sh                # Create or verify .venv
./helpers/setup-deps.sh                # Install & verify Python dependencies
./helpers/build.sh test                # Run pytest suite
./helpers/build.sh binary              # Build & smoke-test dist/impress-again
./helpers/build.sh docs                # Build documentation site into site/
./helpers/build.sh presentations       # Build all sample decks in tests/presentations/
./helpers/build.sh clean               # Remove build/, dist/, site/, *.spec
```

Every script can be invoked from **any working directory** (it resolves the repository root automatically) and supports `-h` / `--help`, `--no-color` (plus standard `NO_COLOR`), `-q` / `--quiet`, and `-v` / `--verbose`.

---

## Script Reference

### 1. `check-prereqs.sh` — System Prerequisite Detection

Inspects the host Linux environment and validates requirements according to the requested target scope. When a requirement is missing, it prints an exact install command tailored to the detected distribution (`apt`, `dnf`, `yum`, `pacman`, `zypper`, `apk`, `xbps`, `emerge`, `nix`).

| Option | Description |
| :--- | :--- |
| `--target <all\|dev\|binary\|docs>` | Scope of checks (default: `all`). |
| `--python <BIN>` | Validate a specific Python interpreter (e.g. `python3.13`). |
| `--strict` | Exit non-zero if any optional/recommended warnings are reported. |
| `--json` | Emit a machine-readable JSON report to stdout (ideal for CI). |

**What it checks:**
- **OS & C library**: Distro ID, package manager, and `glibc` vs `musl` detection.
- **Python runtime**: Python `>= 3.11` (or `uv`, which can provision Python automatically).
- **Virtual environment support**: `venv` and `ensurepip` modules (required when `uv` is not installed).
- **`uv` (recommended)**: Fast lockfile-based package manager (`uv.lock`). Falls back cleanly to `python3 -m venv` + `pip` if absent.
- **PyInstaller binary prerequisites (`binary` / `all`)**: Shared `libpython` (`Py_ENABLE_SHARED`) and `binutils` (`objdump`).
- **Documentation prerequisites (`docs` / `all`)**: Verifies `tools/mkdocs-kit` exists, is executable, and is a real binary rather than an un-pulled Git LFS pointer file.
- **Optional tooling**: `node` (enables the JS/WASM masking unit tests in `tests/test_navigation_and_masking.py`).

---

### 2. `setup-venv.sh` — Virtual Environment Preparation

Idempotently creates (or validates) the project virtual environment (default: `.venv`).

| Option | Description |
| :--- | :--- |
| `--venv <PATH>` | Target virtual environment path (default: `.venv`, or `$VENV_DIR`). |
| `--python <SPEC>` | Python binary or version (e.g. `python3.13`, `3.12`). |
| `--backend <auto\|uv\|venv>` | Choose `uv` or standard `python3 -m venv` (default: `auto`). |
| `--install-uv` | Opt-in automatic installation of `uv` via the official installer if missing. |
| `--recreate`, `-f` | Delete and recreate an existing virtual environment. |
| `--dry-run` | Show commands without modifying the filesystem. |

---

### 3. `setup-deps.sh` — Python Dependency Setup

Automatically calls `setup-venv.sh` if the virtual environment does not exist yet, installs project and development dependencies, and verifies that all core modules import cleanly.

- With **`uv`**: runs `uv sync --frozen` against `uv.lock` targeting `UV_PROJECT_ENVIRONMENT=$VENV_DIR`.
- With **`pip`**: installs the package in editable mode (`pip install -e .`) and reads `[dependency-groups].dev` directly from `pyproject.toml` via Python's stdlib `tomllib` (no duplicated requirements lists).

| Option | Description |
| :--- | :--- |
| `--venv <PATH>` | Virtual environment directory (default: `.venv`). |
| `--backend <auto\|uv\|pip>` | Package installer backend (default: `auto`). |
| `--no-dev` | Install runtime dependencies only (skip `pytest`, `pyinstaller`, `beautifulsoup4`). |
| `--upgrade` | Upgrade dependencies within `pyproject.toml` constraints. |
| `--offline` | Offline installation using local caches only. |
| `--verify-only` | Verify imports without modifying the virtual environment. |
| `--dry-run` | Print planned commands without executing them. |

---

### 4. `build.sh` — Full Build Orchestrator

Runs the full or partial build pipeline and prints a summary with elapsed time and generated artifact paths.

| Target | Stages Executed |
| :--- | :--- |
| `all` *(default)* | `prereqs` → `setup` → `pytest` → PyInstaller binary → binary smoke tests → `mkdocs-kit` docs |
| `setup` | `prereqs (dev)` → `setup-venv` → `setup-deps` |
| `test` | `prereqs (dev)` → `setup` → `pytest` |
| `binary` | `prereqs (binary)` → `setup` → `pytest` → `scripts/build_binary.py` → smoke tests |
| `docs` | `prereqs (docs)` → `./tools/mkdocs-kit build` + output verification |
| `presentations` | `prereqs (dev)` → `setup` → validate & build all `tests/presentations/*` |
| `clean` | Remove `build/`, `dist/`, `site/`, `*.spec`, `.pytest_cache/` (and `.venv` with `--clean-venv`) |

Key flags: `--skip-prereqs`, `--skip-setup`, `--skip-tests`, `--skip-smoke`, `--clean`, `--clean-venv`, `--offline`, `--single-file`, `--multi-file`, `--dry-run`.

---

## Environment Variables

| Variable | Effect |
| :--- | :--- |
| `VENV_DIR` | Default virtual environment directory (default: `<repo>/.venv`). |
| `PYTHON` | Preferred Python interpreter path or command name. |
| `NO_COLOR` | Disables ANSI color output when set to any non-empty value. |

## Exit Codes

All helper scripts follow consistent exit code conventions:
- `0` — Success.
- `1` — Runtime, prerequisite, installation, test, or build failure.
- `2` — Invalid CLI arguments or usage error.

## Troubleshooting

- **`python3-venv` missing on Debian/Ubuntu**: Install with `sudo apt-get install -y python3-venv` or install `uv` (`./helpers/setup-venv.sh --install-uv`).
- **PyInstaller fails due to missing `libpython` or `objdump`**: Install `python3-dev` / `python3-devel` and `binutils` (exact command is printed by `./helpers/check-prereqs.sh --target binary`).
- **`tools/mkdocs-kit` is an LFS pointer**: Install `git-lfs` and run `git lfs install && git lfs pull`.
- **Alpine Linux (musl)**: PyInstaller may need `apk add build-base zlib-dev` to compile its bootloader if no musl wheel is available.
