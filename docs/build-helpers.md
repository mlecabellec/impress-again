# Build & Environment Helpers

`impress-again` provides a self-documented suite of Bash helper scripts in `helpers/` to automate system prerequisite detection, virtual environment preparation, Python dependency setup, test execution, PyInstaller standalone binary packaging, and `mkdocs-kit` documentation builds across all common Linux distributions.

## Directory Layout

```text
helpers/
├── README.md          # Local quick reference
├── check-prereqs.sh   # System & toolchain prerequisite detector
├── setup-venv.sh      # Idempotent virtual environment preparation (uv or python3 -m venv)
├── setup-deps.sh      # Python dependency installation & import verification (uv or pip)
├── build.sh           # End-to-end build orchestrator (tests, binary, smoke test, docs)
└── lib/
    └── common.sh      # Shared logging, OS/distro detection, Python & uv discovery
```

All scripts resolve the repository root automatically (so they can be invoked from any working directory) and support `-h`/`--help`, `--no-color` (plus `NO_COLOR`), `-q`/`--quiet`, and `-v`/`--verbose`.

---

## Helper Quick Start

```bash
# Run the complete pipeline (prereqs -> venv -> deps -> pytest -> binary -> smoke -> docs)
./helpers/build.sh

# Individual stages
./helpers/check-prereqs.sh             # Detect system prerequisites & distro-specific fixes
./helpers/setup-venv.sh                # Create or verify .venv
./helpers/setup-deps.sh                # Install & verify Python dependencies
./helpers/build.sh test                # Run pytest suite
./helpers/build.sh binary              # Build & smoke-test dist/impress-again
./helpers/build.sh docs                # Build mkdocs-kit documentation site -> site/
./helpers/build.sh presentations       # Validate & build all tests/presentations/*
./helpers/build.sh clean               # Clean build artifacts (add --clean-venv for .venv)
```

---

## 1. System Prerequisite Detection (`helpers/check-prereqs.sh`)

Inspects the host Linux system and prints actionable, distro-tailored install commands (`apt`, `dnf`, `yum`, `pacman`, `zypper`, `apk`, `xbps`, `emerge`, `nix`) for any missing requirement.

| Option | Description |
| :--- | :--- |
| `--target <all\|dev\|binary\|docs>` | Scope of checks (default: `all`). |
| `--python <BIN>` | Validate a specific Python interpreter (e.g. `python3.13`). |
| `--strict` | Fail if any optional/recommended warnings are reported. |
| `--json` | Emit a machine-readable JSON report to stdout for CI pipelines. |

**Checks performed:**
- **OS, package manager, and C library**: Detects `/etc/os-release`, system package manager, and `glibc` vs `musl`.
- **Python runtime**: Verifies Python `>= 3.11` (or `uv`, which can provision Python automatically).
- **Virtual environment support**: Verifies `venv` and `ensurepip` modules when `uv` is absent.
- **`uv` (recommended)**: Detects `uv` in `PATH`, `~/.local/bin`, or `~/.cargo/bin`; falls back seamlessly to `python3 -m venv` + `pip` if absent.
- **PyInstaller prerequisites (`binary`/`all`)**: Verifies shared `libpython` (`Py_ENABLE_SHARED`) and `binutils` (`objdump`).
- **Documentation prerequisites (`docs`/`all`)**: Verifies `tools/mkdocs-kit` exists, is executable, and is a real ELF binary rather than an un-pulled Git LFS pointer.
- **Optional tooling**: Detects `node` (enables the JS/WASM masking unit tests in `tests/test_navigation_and_masking.py`).

---

## 2. Virtual Environment Preparation (`helpers/setup-venv.sh`)

Idempotently creates or validates the Python virtual environment (default: `.venv`).

| Option | Description |
| :--- | :--- |
| `--venv <PATH>` | Target virtual environment directory (default: `.venv`, or `$VENV_DIR`). |
| `--python <SPEC>` | Python binary or version (e.g. `python3.13`, `3.12`). |
| `--backend <auto\|uv\|venv>` | Choose `uv` or standard `python3 -m venv` (default: `auto`). |
| `--install-uv` | Opt-in installation of `uv` via the official installer if missing. |
| `--recreate`, `-f` | Delete and rebuild an existing virtual environment. |
| `--dry-run` | Print commands without making changes. |

---

## 3. Dependency Setup (`helpers/setup-deps.sh`)

Ensures the virtual environment exists (invoking `setup-venv.sh` automatically if missing), installs runtime and development dependencies, and verifies core module imports.

- **`uv` backend**: Runs `uv sync --frozen` against `uv.lock` with `UV_PROJECT_ENVIRONMENT=$VENV_DIR`.
- **`pip` backend**: Installs the project in editable mode (`pip install -e .`) and reads `[dependency-groups].dev` directly from `pyproject.toml` via Python's stdlib `tomllib`.

| Option | Description |
| :--- | :--- |
| `--venv <PATH>` | Virtual environment directory (default: `.venv`). |
| `--backend <auto\|uv\|pip>` | Installer backend (default: `auto`). |
| `--no-dev` | Install runtime dependencies only (skip `pytest`, `pyinstaller`, `beautifulsoup4`). |
| `--upgrade` | Upgrade packages within `pyproject.toml` version bounds. |
| `--offline` | Offline installation using local caches only. |
| `--verify-only` | Verify imports without modifying the environment. |
| `--dry-run` | Print planned commands without executing them. |

---

## 4. End-to-End Build Orchestrator (`helpers/build.sh`)

| Target | Pipeline Stages |
| :--- | :--- |
| `all` *(default)* | `prereqs` → `setup` → `pytest` → PyInstaller binary → smoke tests → `mkdocs-kit` docs |
| `setup` | `prereqs (dev)` → `setup-venv` → `setup-deps` |
| `test` | `prereqs (dev)` → `setup` → `pytest` |
| `binary` | `prereqs (binary)` → `setup` → `pytest` → `scripts/build_binary.py` → smoke tests |
| `docs` | `prereqs (docs)` → `./tools/mkdocs-kit build` + output verification |
| `presentations` | `prereqs (dev)` → `setup` → validate & build all `tests/presentations/*` |
| `clean` | Remove `build/`, `dist/`, `site/`, `documentation.pdf`, `documentation.docx`, `man/`, `*.spec`, `.pytest_cache/` (plus `.venv/` with `--clean-venv`) |

Common flags: `--skip-prereqs`, `--skip-setup`, `--skip-tests`, `--skip-smoke`, `--clean`, `--clean-venv`, `--offline`, `--single-file`, `--multi-file`, `--dry-run`.

---

## Environment Variables & Exit Codes

- **`VENV_DIR`**: Overrides default virtual environment directory (`<repo>/.venv`).
- **`PYTHON`**: Preferred Python binary path or command name.
- **`NO_COLOR`**: Disables ANSI colors when non-empty.
- **Exit codes**: `0` (success), `1` (prerequisite/setup/test/build failure), `2` (invalid CLI usage).
