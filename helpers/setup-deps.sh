#!/usr/bin/env bash
# ==============================================================================
# helpers/setup-deps.sh — Install and verify Python dependencies for impress-again
# ==============================================================================
# Ensures the virtual environment exists (via setup-venv.sh if needed), installs
# runtime and development dependencies from pyproject.toml / uv.lock using either
# `uv` (recommended) or `pip` (universal fallback), and verifies core imports.
#
# Exit codes:
#   0  Dependencies installed and verified
#   1  Installation or verification failed
#   2  Invalid command-line arguments
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

BACKEND="auto"          # auto | uv | pip
REQUESTED_PYTHON=""
NO_DEV=0
UPGRADE=0
OFFLINE=0
VERIFY_ONLY=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Install and verify Python dependencies for impress-again.
Automatically prepares the virtual environment if it does not yet exist.

Options:
  --venv <PATH>       Target virtual environment directory (default: .venv)
  --python <SPEC>     Python binary or version passed to setup-venv.sh if creating venv
  --backend <MODE>    Installer backend: auto (default), uv, pip
  --no-dev            Install runtime dependencies only (skip pytest/pyinstaller/bs4)
  --upgrade           Upgrade packages to newest versions matching pyproject.toml
  --offline           Do not access the network (uses local caches only)
  --verify-only       Only verify that required packages can be imported
  --dry-run           Show commands that would run without making changes
  --no-color          Disable ANSI color output
  -q, --quiet         Suppress informational output
  -v, --verbose       Enable debug logging
  -h, --help          Show this help message and exit

Examples:
  ./helpers/setup-deps.sh
  ./helpers/setup-deps.sh --no-dev
  ./helpers/setup-deps.sh --backend pip --offline
  ./helpers/setup-deps.sh --verify-only
EOF
}

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --venv)
                [[ $# -lt 2 ]] && die_usage "--venv requires a directory path"
                VENV_DIR="$2"
                shift 2
                ;;
            --venv=*)
                VENV_DIR="${1#*=}"
                shift
                ;;
            --python)
                [[ $# -lt 2 ]] && die_usage "--python requires a value"
                REQUESTED_PYTHON="$2"
                shift 2
                ;;
            --python=*)
                REQUESTED_PYTHON="${1#*=}"
                shift
                ;;
            --backend)
                [[ $# -lt 2 ]] && die_usage "--backend requires a value (auto|uv|pip)"
                BACKEND="$2"
                shift 2
                ;;
            --backend=*)
                BACKEND="${1#*=}"
                shift
                ;;
            --no-dev)
                NO_DEV=1
                shift
                ;;
            --upgrade)
                UPGRADE=1
                shift
                ;;
            --offline)
                OFFLINE=1
                shift
                ;;
            --verify-only)
                VERIFY_ONLY=1
                shift
                ;;
            --dry-run)
                IA_DRY_RUN=1
                shift
                ;;
            --no-color)
                IA_NO_COLOR=1
                shift
                ;;
            -q|--quiet)
                IA_QUIET=1
                shift
                ;;
            -v|--verbose)
                IA_VERBOSE=1
                shift
                ;;
            -h|--help)
                usage
                exit 0
                ;;
            *)
                die_usage "Unknown option: $1"
                ;;
        esac
    done

    case "$BACKEND" in
        auto|uv|pip) ;;
        *) die_usage "Invalid --backend '$BACKEND'. Expected one of: auto, uv, pip" ;;
    esac

    if [[ "$VENV_DIR" != /* ]]; then
        VENV_DIR="$PROJECT_ROOT/$VENV_DIR"
    fi

    ia_refresh_colors
}

verify_imports() {
    local vpy="$1"
    local check_dev="$2"

    log_info "Verifying installed Python packages..."
    if [[ "$IA_DRY_RUN" == "1" ]]; then
        printf "%s[DRY-RUN]%s %q -c '<verify imports>'\n" "$C_YELLOW" "$C_RESET" "$vpy"
        return 0
    fi

    local py_code='
import importlib, sys
required = ["impress_again", "click", "jinja2", "markdown", "pydot", "yaml"]
if sys.argv[1] == "1":
    required += ["pytest", "PyInstaller", "bs4"]
missing = []
for mod in required:
    try:
        importlib.import_module(mod)
    except Exception as exc:
        missing.append(f"{mod} ({exc})")
if missing:
    print("Missing or broken imports:", ", ".join(missing), file=sys.stderr)
    sys.exit(1)
print("Verified imports:", ", ".join(required))
'
    local include_dev="1"
    [[ "$check_dev" == "1" ]] && include_dev="0"

    local out
    if out="$("$vpy" -c "$py_code" "$include_dev" 2>&1)"; then
        log_ok "$out"
    else
        log_error "$out"
        return 1
    fi
}

install_with_uv() {
    local uv_bin="$1"
    local uv_args=(sync)

    if [[ -f "$PROJECT_ROOT/uv.lock" && "$UPGRADE" == "0" ]]; then
        uv_args+=(--frozen)
    fi
    if [[ "$NO_DEV" == "1" ]]; then
        uv_args+=(--no-dev)
    fi
    if [[ "$UPGRADE" == "1" ]]; then
        uv_args+=(--upgrade)
    fi
    if [[ "$OFFLINE" == "1" ]]; then
        uv_args+=(--offline)
    fi

    log_info "Syncing dependencies with uv (target venv: $VENV_DIR)..."
    if [[ "$IA_DRY_RUN" == "1" ]]; then
        printf "%s[DRY-RUN]%s UV_PROJECT_ENVIRONMENT=%q %q %s\n" \
            "$C_YELLOW" "$C_RESET" "$VENV_DIR" "$uv_bin" "$(printf '%q ' "${uv_args[@]}")"
        return 0
    fi

    (
        cd "$PROJECT_ROOT"
        UV_PROJECT_ENVIRONMENT="$VENV_DIR" "$uv_bin" "${uv_args[@]}"
    )
}

install_with_pip() {
    local vpy="$1"

    # Extract dev dependency group specs directly from pyproject.toml (single source of truth)
    local dev_deps=()
    if [[ "$NO_DEV" == "0" ]]; then
        if [[ "$IA_DRY_RUN" == "0" ]]; then
            while IFS= read -r spec; do
                [[ -n "$spec" ]] && dev_deps+=("$spec")
            done < <("$vpy" -c '
import pathlib, sys, tomllib
data = tomllib.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
for dep in data.get("dependency-groups", {}).get("dev", []):
    print(dep)
' "$PROJECT_ROOT/pyproject.toml")
        else
            dev_deps=("pytest>=8.3.0" "pyinstaller>=6.11.0" "beautifulsoup4>=4.12.3")
        fi
    fi

    local pip_flags=()
    [[ "$UPGRADE" == "1" ]] && pip_flags+=(--upgrade)
    [[ "$OFFLINE" == "1" ]] && pip_flags+=(--no-index)
    [[ "$IA_QUIET" == "1" ]] && pip_flags+=(--quiet)

    log_info "Installing impress-again (editable) and dependencies via pip..."
    local cmd=("$vpy" -m pip install "${pip_flags[@]}" -e "$PROJECT_ROOT")
    if (( ${#dev_deps[@]} > 0 )); then
        cmd+=("${dev_deps[@]}")
    fi
    ia_run "${cmd[@]}"
}

main() {
    parse_args "$@"

    log_step "Setting up Python dependencies ($VENV_DIR)"

    # Verify-only mode
    if [[ "$VERIFY_ONLY" == "1" ]]; then
        local vpy
        vpy="$(ia_venv_python "$VENV_DIR")" || die "Virtual environment not found at $VENV_DIR. Run ./helpers/setup-venv.sh first."
        verify_imports "$vpy" "$NO_DEV" || die "Dependency verification failed."
        exit 0
    fi

    # Determine backend
    local uv_bin=""
    uv_bin="$(ia_find_uv || true)"
    local selected_backend=""
    case "$BACKEND" in
        uv)
            [[ -z "$uv_bin" ]] && die "Backend 'uv' requested, but uv is not installed."
            selected_backend="uv"
            ;;
        pip)
            selected_backend="pip"
            ;;
        auto)
            if [[ -n "$uv_bin" ]]; then
                selected_backend="uv"
            else
                selected_backend="pip"
            fi
            ;;
    esac

    # Ensure venv exists first
    if ! ia_venv_python "$VENV_DIR" >/dev/null 2>&1; then
        log_info "Virtual environment missing at $VENV_DIR; invoking setup-venv.sh..."
        local venv_args=(--venv "$VENV_DIR")
        if [[ "$selected_backend" == "uv" ]]; then
            venv_args+=(--backend uv)
        else
            venv_args+=(--backend venv)
        fi
        [[ -n "$REQUESTED_PYTHON" ]] && venv_args+=(--python "$REQUESTED_PYTHON")
        [[ "$IA_DRY_RUN" == "1" ]] && venv_args+=(--dry-run)
        [[ "$IA_NO_COLOR" == "1" ]] && venv_args+=(--no-color)
        [[ "$IA_QUIET" == "1" ]] && venv_args+=(--quiet)
        [[ "$IA_VERBOSE" == "1" ]] && venv_args+=(--verbose)
        "$SCRIPT_DIR/setup-venv.sh" "${venv_args[@]}"
    fi

    if [[ "$selected_backend" == "uv" ]]; then
        install_with_uv "$uv_bin"
    else
        local vpy=""
        if [[ "$IA_DRY_RUN" == "1" ]]; then
            vpy="$VENV_DIR/bin/python"
        else
            vpy="$(ia_venv_python "$VENV_DIR")" || die "Python executable not found inside $VENV_DIR"
        fi
        install_with_pip "$vpy"
    fi

    if [[ "$IA_DRY_RUN" == "0" ]]; then
        local final_py
        final_py="$(ia_venv_python "$VENV_DIR")" || die "Python executable not found inside $VENV_DIR"
        verify_imports "$final_py" "$NO_DEV" || die "Installed dependencies failed verification."
        log_ok "Python dependencies are installed and verified."
    else
        log_ok "Dry-run complete."
    fi
}

main "$@"
