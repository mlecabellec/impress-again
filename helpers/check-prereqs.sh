#!/usr/bin/env bash
# ==============================================================================
# helpers/check-prereqs.sh — System prerequisite detection for impress-again
# ==============================================================================
# Verifies that the host Linux system has the required tools and libraries
# for developing, testing, packaging (PyInstaller), and building docs.
#
# Exit codes:
#   0  All required checks passed
#   1  One or more required checks failed (or warnings failed under --strict)
#   2  Invalid command-line arguments
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

TARGET="all"
STRICT=0
JSON_OUTPUT=0
REQUESTED_PYTHON=""

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Detect and validate system prerequisites for impress-again on Linux.

Options:
  --target <MODE>    Check scope: all (default), dev, binary, docs
  --python <BIN>     Check a specific Python interpreter (e.g. python3.13)
  --strict           Treat optional/recommended warnings as failures
  --json             Output machine-readable JSON report to stdout
  --no-color         Disable ANSI color output
  -q, --quiet        Suppress informational output (errors/warnings still shown)
  -v, --verbose      Show detailed diagnostic output
  -h, --help         Show this help message and exit

Targets:
  all      Run all checks (dev + binary + docs)
  dev      Python >= ${IA_MIN_PYTHON_MAJOR}.${IA_MIN_PYTHON_MINOR}, uv or venv/pip, optional Node.js
  binary   dev + PyInstaller Linux prerequisites (libpython shared lib, objdump)
  docs     Vendored tools/mkdocs-kit binary (and Git LFS integrity check)

Exit codes:
  0        All required prerequisites satisfied
  1        Missing required prerequisite(s) (or warning under --strict)
  2        Invalid CLI usage

Examples:
  ./helpers/check-prereqs.sh
  ./helpers/check-prereqs.sh --target binary
  ./helpers/check-prereqs.sh --target docs --json
EOF
}

parse_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --target)
                [[ $# -lt 2 ]] && die_usage "--target requires a value (all|dev|binary|docs)"
                TARGET="$2"
                shift 2
                ;;
            --target=*)
                TARGET="${1#*=}"
                shift
                ;;
            --python)
                [[ $# -lt 2 ]] && die_usage "--python requires a Python binary path or name"
                REQUESTED_PYTHON="$2"
                shift 2
                ;;
            --python=*)
                REQUESTED_PYTHON="${1#*=}"
                shift
                ;;
            --strict)
                STRICT=1
                shift
                ;;
            --json)
                JSON_OUTPUT=1
                IA_QUIET=1
                IA_NO_COLOR=1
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

    case "$TARGET" in
        all|dev|binary|docs) ;;
        *) die_usage "Invalid --target '$TARGET'. Expected one of: all, dev, binary, docs" ;;
    esac

    ia_refresh_colors
}

# Accumulators for summary and JSON output
PASS_COUNT=0
WARN_COUNT=0
FAIL_COUNT=0
CHECKS_JSON=()
REMEDIATIONS=()

_json_escape() {
    local s="$1"
    s="${s//\\/\\\\}"
    s="${s//\"/\\\"}"
    s="${s//$'\n'/\\n}"
    s="${s//$'\r'/}"
    s="${s//$'\t'/\\t}"
    printf '%s' "$s"
}

record_check() {
    local name="$1"
    local status="$2"     # ok | warn | fail
    local detail="$3"
    local hint="${4:-}"

    case "$status" in
        ok)
            PASS_COUNT=$((PASS_COUNT + 1))
            if [[ "$JSON_OUTPUT" == "0" ]]; then
                log_ok "$(printf '%-22s %s' "$name" "$detail")"
            fi
            ;;
        warn)
            WARN_COUNT=$((WARN_COUNT + 1))
            if [[ "$JSON_OUTPUT" == "0" ]]; then
                log_warn "$(printf '%-22s %s' "$name" "$detail")"
                [[ -n "$hint" ]] && printf "        %sHint:%s %s\n" "$C_DIM" "$C_RESET" "$hint" >&2
            fi
            [[ -n "$hint" ]] && REMEDIATIONS+=("$name: $hint")
            ;;
        fail)
            FAIL_COUNT=$((FAIL_COUNT + 1))
            if [[ "$JSON_OUTPUT" == "0" ]]; then
                log_error "$(printf '%-22s %s' "$name" "$detail")"
                [[ -n "$hint" ]] && printf "        %sFix:%s  %s\n" "$C_YELLOW" "$C_RESET" "$hint" >&2
            fi
            [[ -n "$hint" ]] && REMEDIATIONS+=("$name: $hint")
            ;;
    esac

    CHECKS_JSON+=("{\"name\":\"$(_json_escape "$name")\",\"status\":\"$status\",\"detail\":\"$(_json_escape "$detail")\",\"hint\":\"$(_json_escape "$hint")\"}")
}

# ------------------------------------------------------------------------------
# Individual Checks
# ------------------------------------------------------------------------------
FOUND_UV=""
FOUND_PYTHON=""
FOUND_PYTHON_VER=""

check_os_info() {
    ia_detect_os
    if [[ "$IA_OS_NAME" != "Linux" ]]; then
        record_check "os" "warn" "Detected $IA_OS_NAME ($IA_DISTRO_PRETTY); helpers target Linux" ""
    else
        record_check "os" "ok" "$IA_DISTRO_PRETTY (pkg: $IA_PKG_MANAGER, libc: $IA_LIBC)"
    fi
}

check_uv() {
    if FOUND_UV="$(ia_find_uv)"; then
        local uv_ver
        uv_ver="$("$FOUND_UV" --version 2>/dev/null | head -n 1 || echo "uv")"
        record_check "uv" "ok" "$uv_ver ($FOUND_UV)"
    else
        record_check "uv" "warn" "Not installed (optional; will fall back to python3 -m venv + pip)" "$(ia_install_hint uv)"
    fi
}

check_python() {
    if FOUND_PYTHON="$(ia_find_python "$REQUESTED_PYTHON")"; then
        FOUND_PYTHON_VER="$(ia_python_version "$FOUND_PYTHON")"
        record_check "python" "ok" "Python $FOUND_PYTHON_VER ($FOUND_PYTHON)"
    else
        if [[ -n "$FOUND_UV" ]]; then
            record_check "python" "warn" "No system Python >= ${IA_MIN_PYTHON_MAJOR}.${IA_MIN_PYTHON_MINOR} found (uv can download one automatically)" "$(ia_install_hint python)"
        else
            record_check "python" "fail" "Python >= ${IA_MIN_PYTHON_MAJOR}.${IA_MIN_PYTHON_MINOR} not found (required when uv is not installed)" "$(ia_install_hint python)"
        fi
    fi
}

check_venv_and_pip() {
    # If uv is available, standard venv/ensurepip is not strictly required
    if [[ -z "$FOUND_PYTHON" ]]; then
        return 0
    fi

    if "$FOUND_PYTHON" -c "import venv, ensurepip" >/dev/null 2>&1; then
        record_check "python-venv" "ok" "venv and ensurepip modules available"
    else
        if [[ -n "$FOUND_UV" ]]; then
            record_check "python-venv" "warn" "python3 venv/ensurepip missing (uv will be used instead)" "$(ia_install_hint venv)"
        else
            record_check "python-venv" "fail" "python3 venv/ensurepip module missing (required for venv creation without uv)" "$(ia_install_hint venv)"
        fi
    fi
}

check_node_optional() {
    if command -v node >/dev/null 2>&1; then
        local node_ver
        node_ver="$(node --version 2>/dev/null || echo "unknown")"
        record_check "nodejs (optional)" "ok" "Node.js $node_ver (enables JS/WASM masking unit tests)"
    else
        record_check "nodejs (optional)" "warn" "Not installed (WASM/JS masking unit tests will be skipped)" "$(ia_install_hint node)"
    fi
}

check_binary_prereqs() {
    # 1. Shared libpython check (required by PyInstaller on Linux)
    local py_to_check=""
    if ia_venv_python "$VENV_DIR" >/dev/null 2>&1; then
        py_to_check="$(ia_venv_python "$VENV_DIR")"
    elif [[ -n "$FOUND_PYTHON" ]]; then
        py_to_check="$FOUND_PYTHON"
    fi

    if [[ -n "$py_to_check" ]]; then
        local shared_flag ldlib
        shared_flag="$("$py_to_check" -c "import sysconfig; print(sysconfig.get_config_var('Py_ENABLE_SHARED') or 0)" 2>/dev/null || echo 0)"
        ldlib="$("$py_to_check" -c "import sysconfig; print(sysconfig.get_config_var('LDLIBRARY') or '')" 2>/dev/null || echo "")"
        if [[ "$shared_flag" == "1" ]] && [[ -n "$ldlib" ]]; then
            record_check "libpython" "ok" "Shared Python library enabled ($ldlib)"
        else
            if [[ -n "$FOUND_UV" ]]; then
                record_check "libpython" "warn" "System Python lacks shared libpython (uv-managed Python includes it)" "$(ia_install_hint libpython)"
            else
                record_check "libpython" "fail" "Python lacks shared libpython (required by PyInstaller --onefile)" "$(ia_install_hint libpython)"
            fi
        fi
    fi

    # 2. binutils (objdump) used by PyInstaller on Linux to inspect ELF binaries
    if command -v objdump >/dev/null 2>&1; then
        record_check "binutils (objdump)" "ok" "$(command -v objdump)"
    else
        record_check "binutils (objdump)" "fail" "objdump not found (required by PyInstaller on Linux)" "$(ia_install_hint binutils)"
    fi

    # 3. C library compatibility note for PyInstaller
    if [[ "$IA_LIBC" == "musl" ]]; then
        record_check "libc (musl)" "warn" "musl libc detected (Alpine); PyInstaller may need gcc/musl-dev to compile bootloader" "sudo apk add build-base zlib-dev"
    fi
}

check_docs_prereqs() {
    local mkdocs_bin="$PROJECT_ROOT/tools/mkdocs-kit"
    if [[ ! -e "$mkdocs_bin" ]]; then
        record_check "mkdocs-kit" "fail" "Missing $mkdocs_bin" "Restore tools/mkdocs-kit from Git / Git LFS"
        return 0
    fi

    if ia_is_lfs_pointer "$mkdocs_bin"; then
        record_check "mkdocs-kit" "fail" "tools/mkdocs-kit is an un-pulled Git LFS pointer file" "$(ia_install_hint git-lfs)"
        return 0
    fi

    if [[ ! -x "$mkdocs_bin" ]]; then
        record_check "mkdocs-kit" "warn" "tools/mkdocs-kit exists but is not executable" "chmod +x \"$mkdocs_bin\""
    else
        record_check "mkdocs-kit" "ok" "Executable binary ready ($mkdocs_bin)"
    fi
}

emit_json() {
    local overall="ok"
    if (( FAIL_COUNT > 0 )) || { [[ "$STRICT" == "1" ]] && (( WARN_COUNT > 0 )); }; then
        overall="fail"
    fi

    local joined=""
    local i
    for (( i = 0; i < ${#CHECKS_JSON[@]}; i++ )); do
        [[ $i -gt 0 ]] && joined+=","
        joined+="${CHECKS_JSON[$i]}"
    done

    printf '{"status":"%s","target":"%s","os":"%s","distro":"%s","pkg_manager":"%s","libc":"%s","passed":%d,"warnings":%d,"failed":%d,"checks":[%s]}\n' \
        "$overall" \
        "$(_json_escape "$TARGET")" \
        "$(_json_escape "$IA_OS_NAME")" \
        "$(_json_escape "$IA_DISTRO_PRETTY")" \
        "$(_json_escape "$IA_PKG_MANAGER")" \
        "$(_json_escape "$IA_LIBC")" \
        "$PASS_COUNT" \
        "$WARN_COUNT" \
        "$FAIL_COUNT" \
        "$joined"
}

main() {
    parse_args "$@"

    if [[ "$JSON_OUTPUT" == "0" ]]; then
        log_step "Checking system prerequisites (target: $TARGET)"
    fi

    check_os_info

    case "$TARGET" in
        dev)
            check_uv
            check_python
            check_venv_and_pip
            check_node_optional
            ;;
        binary)
            check_uv
            check_python
            check_venv_and_pip
            check_node_optional
            check_binary_prereqs
            ;;
        docs)
            check_docs_prereqs
            ;;
        all)
            check_uv
            check_python
            check_venv_and_pip
            check_node_optional
            check_binary_prereqs
            check_docs_prereqs
            ;;
    esac

    if [[ "$JSON_OUTPUT" == "1" ]]; then
        emit_json
    else
        printf "\n"
        if (( FAIL_COUNT > 0 )); then
            log_error "Prerequisite check failed: $PASS_COUNT passed, $WARN_COUNT warning(s), $FAIL_COUNT failed."
        elif [[ "$STRICT" == "1" ]] && (( WARN_COUNT > 0 )); then
            log_error "Prerequisite check failed (--strict): $PASS_COUNT passed, $WARN_COUNT warning(s)."
        else
            log_ok "Prerequisite check passed: $PASS_COUNT passed, $WARN_COUNT warning(s), $FAIL_COUNT failed."
        fi
    fi

    if (( FAIL_COUNT > 0 )); then
        exit 1
    fi
    if [[ "$STRICT" == "1" ]] && (( WARN_COUNT > 0 )); then
        exit 1
    fi
    exit 0
}

main "$@"
