#!/usr/bin/env bash
# ==============================================================================
# helpers/setup-venv.sh — Prepare Python virtual environment for impress-again
# ==============================================================================
# Idempotently creates and validates the project's Python virtual environment.
# Supports both `uv` (recommended) and standard `python3 -m venv` backends so
# it works across all common Linux distributions out of the box.
#
# Exit codes:
#   0  Virtual environment is ready
#   1  Creation or validation failed
#   2  Invalid command-line arguments
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

BACKEND="auto"          # auto | uv | venv
REQUESTED_PYTHON=""
RECREATE=0
INSTALL_UV=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Prepare (or verify) the Python virtual environment for impress-again.

Options:
  --venv <PATH>       Target virtual environment directory (default: .venv)
  --python <SPEC>     Python binary or version (e.g. python3.13, /usr/bin/python3, 3.12)
  --backend <MODE>    Environment backend: auto (default), uv, venv
  --install-uv        Install uv automatically if missing (uses astral.sh installer)
  --recreate, -f      Remove and recreate the virtual environment if it already exists
  --dry-run           Show commands that would run without making changes
  --no-color          Disable ANSI color output
  -q, --quiet         Suppress informational output
  -v, --verbose       Enable debug logging
  -h, --help          Show this help message and exit

Environment variables:
  VENV_DIR            Overrides default virtual environment directory
  PYTHON              Overrides default Python interpreter

Examples:
  ./helpers/setup-venv.sh
  ./helpers/setup-venv.sh --backend venv --python python3.13
  ./helpers/setup-venv.sh --install-uv --recreate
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
                [[ $# -lt 2 ]] && die_usage "--backend requires a value (auto|uv|venv)"
                BACKEND="$2"
                shift 2
                ;;
            --backend=*)
                BACKEND="${1#*=}"
                shift
                ;;
            --install-uv)
                INSTALL_UV=1
                shift
                ;;
            --recreate|-f|--force)
                RECREATE=1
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
        auto|uv|venv) ;;
        *) die_usage "Invalid --backend '$BACKEND'. Expected one of: auto, uv, venv" ;;
    esac

    # Normalize relative VENV_DIR against PROJECT_ROOT
    if [[ "$VENV_DIR" != /* ]]; then
        VENV_DIR="$PROJECT_ROOT/$VENV_DIR"
    fi

    ia_refresh_colors
}

install_uv_if_requested() {
    if ia_find_uv >/dev/null 2>&1; then
        return 0
    fi

    log_step "Installing uv package manager"
    if command -v curl >/dev/null 2>&1; then
        if [[ "$IA_DRY_RUN" == "1" ]]; then
            printf "%s[DRY-RUN]%s curl -LsSf https://astral.sh/uv/install.sh | sh\n" "$C_YELLOW" "$C_RESET"
            return 0
        fi
        curl -LsSf https://astral.sh/uv/install.sh | sh
    elif command -v wget >/dev/null 2>&1; then
        if [[ "$IA_DRY_RUN" == "1" ]]; then
            printf "%s[DRY-RUN]%s wget -qO- https://astral.sh/uv/install.sh | sh\n" "$C_YELLOW" "$C_RESET"
            return 0
        fi
        wget -qO- https://astral.sh/uv/install.sh | sh
    else
        die "Cannot install uv automatically: neither curl nor wget is available."
    fi

    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    ia_find_uv >/dev/null 2>&1 || die "uv installation completed, but uv binary was not found in PATH or ~/.local/bin."
    log_ok "Installed uv: $(ia_find_uv)"
}

safe_remove_venv() {
    local target="$1"
    if [[ -z "$target" || "$target" == "/" || "$target" == "$HOME" || "$target" == "$PROJECT_ROOT" ]]; then
        die "Refusing to remove unsafe VENV_DIR path: '$target'"
    fi
    if [[ -e "$target" ]]; then
        log_info "Removing existing virtual environment: $target"
        ia_run rm -rf "$target"
    fi
}

venv_is_healthy() {
    local vpy
    vpy="$(ia_venv_python "$VENV_DIR")" || return 1
    ia_python_meets_min "$vpy" || return 1

    # When using venv backend (without uv), pip must be available in the venv
    if [[ "$SELECTED_BACKEND" == "venv" ]]; then
        "$vpy" -m pip --version >/dev/null 2>&1 || return 1
    fi
    return 0
}

main() {
    parse_args "$@"
    ia_detect_os

    log_step "Preparing Python virtual environment ($VENV_DIR)"

    if [[ "$INSTALL_UV" == "1" ]]; then
        install_uv_if_requested
    fi

    # Resolve backend
    local uv_bin=""
    uv_bin="$(ia_find_uv || true)"
    SELECTED_BACKEND=""

    case "$BACKEND" in
        uv)
            if [[ -z "$uv_bin" ]]; then
                die "Backend 'uv' requested, but uv is not installed. Run with --install-uv or install it via: $(ia_install_hint uv)"
            fi
            SELECTED_BACKEND="uv"
            ;;
        venv)
            SELECTED_BACKEND="venv"
            ;;
        auto)
            if [[ -n "$uv_bin" ]]; then
                SELECTED_BACKEND="uv"
            else
                SELECTED_BACKEND="venv"
            fi
            ;;
    esac

    log_info "Selected backend: $SELECTED_BACKEND"

    # Check existing venv
    if [[ -d "$VENV_DIR" ]]; then
        if [[ "$RECREATE" == "1" ]]; then
            safe_remove_venv "$VENV_DIR"
        elif venv_is_healthy; then
            local existing_py existing_ver
            existing_py="$(ia_venv_python "$VENV_DIR")"
            existing_ver="$(ia_python_version "$existing_py")"
            log_ok "Existing virtual environment is healthy: Python $existing_ver ($VENV_DIR)"
            log_info "Tip: activate with 'source \"$VENV_DIR/bin/activate\"' (or pass --recreate to rebuild)."
            exit 0
        else
            log_warn "Existing virtual environment at $VENV_DIR is incomplete or uses Python < ${IA_MIN_PYTHON_MAJOR}.${IA_MIN_PYTHON_MINOR}; recreating..."
            safe_remove_venv "$VENV_DIR"
        fi
    fi

    # Create venv using selected backend
    if [[ "$SELECTED_BACKEND" == "uv" ]]; then
        local uv_args=(venv "$VENV_DIR")
        if [[ -n "$REQUESTED_PYTHON" ]]; then
            uv_args+=(--python "$REQUESTED_PYTHON")
        fi
        ia_run "$uv_bin" "${uv_args[@]}"
    else
        local sys_python=""
        if ! sys_python="$(ia_find_python "$REQUESTED_PYTHON")"; then
            die "No suitable Python >= ${IA_MIN_PYTHON_MAJOR}.${IA_MIN_PYTHON_MINOR} found. Fix: $(ia_install_hint python)"
        fi
        log_info "Using system Python: $sys_python ($(ia_python_version "$sys_python"))"

        if ! "$sys_python" -c "import venv, ensurepip" >/dev/null 2>&1; then
            die "Python venv/ensurepip module is missing. Fix: $(ia_install_hint venv)"
        fi

        ia_run "$sys_python" -m venv "$VENV_DIR"

        if [[ "$IA_DRY_RUN" == "0" ]]; then
            local vpy
            vpy="$(ia_venv_python "$VENV_DIR")" || die "Virtual environment created, but Python binary not found inside $VENV_DIR"
            # Ensure pip is present and reasonably up to date (best-effort if offline)
            if ! "$vpy" -m pip --version >/dev/null 2>&1; then
                ia_run "$vpy" -m ensurepip --upgrade
            fi
        fi
    fi

    if [[ "$IA_DRY_RUN" == "0" ]]; then
        local final_py final_ver
        final_py="$(ia_venv_python "$VENV_DIR")" || die "Virtual environment validation failed: missing Python binary in $VENV_DIR"
        final_ver="$(ia_python_version "$final_py")"
        ia_python_meets_min "$final_py" || die "Virtual environment Python $final_ver does not meet >= ${IA_MIN_PYTHON_MAJOR}.${IA_MIN_PYTHON_MINOR}"
        log_ok "Virtual environment ready: Python $final_ver ($VENV_DIR)"
        log_info "Activate manually with: source \"$VENV_DIR/bin/activate\""
    else
        log_ok "Dry-run complete."
    fi
}

main "$@"
