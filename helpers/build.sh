#!/usr/bin/env bash
# ==============================================================================
# helpers/build.sh — End-to-end build automation for impress-again
# ==============================================================================
# Orchestrates system prerequisite detection, virtual environment setup,
# Python dependency installation, test execution, standalone PyInstaller
# binary packaging + smoke testing, documentation generation (mkdocs-kit),
# and sample presentation rendering.
#
# Exit codes:
#   0  Build completed successfully
#   1  A build stage failed
#   2  Invalid command-line arguments
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

TARGET="all"
BACKEND="auto"
REQUESTED_PYTHON=""
SKIP_PREREQS=0
SKIP_SETUP=0
SKIP_TESTS=0
SKIP_SMOKE=0
CLEAN_FIRST=0
CLEAN_VENV=0
OFFLINE=0
SINGLE_FILE_FLAG=""     # "" | --single-file | --multi-file

usage() {
    cat <<EOF
Usage: $(basename "$0") [TARGET] [OPTIONS]

Automate the complete build lifecycle for impress-again.

Targets (default: all):
  all             Full pipeline: prereqs -> setup -> test -> binary -> smoke -> docs
  setup           Check prerequisites, prepare virtual environment, install dependencies
  test            Prepare environment and run pytest suite
  binary          Prepare environment, run tests, build & smoke-test dist/impress-again
  docs            Build documentation site via vendored tools/mkdocs-kit -> site/
  presentations   Validate and build all sample decks in tests/presentations/
  clean           Remove build artifacts (build/, dist/, site/, *.spec, .pytest_cache/)

Options:
  --target <NAME>     Alternative way to specify TARGET
  --venv <PATH>       Virtual environment directory (default: .venv)
  --python <SPEC>     Python binary or version to use
  --backend <MODE>    Python tooling backend: auto (default), uv, venv/pip
  --skip-prereqs      Skip system prerequisite checks
  --skip-setup        Skip venv and dependency installation (assume already ready)
  --skip-tests        Skip pytest test suite
  --skip-smoke        Skip standalone binary smoke tests on sample presentations
  --clean             Clean build artifacts before running the target
  --clean-venv        With 'clean' (or --clean), also delete the virtual environment
  --offline           Pass --offline to dependency installer
  --single-file       For 'presentations' target: force single-file HTML bundling
  --multi-file        For 'presentations' target: force multi-file HTML output
  --dry-run           Print planned commands without executing them
  --no-color          Disable ANSI color output
  -q, --quiet         Reduce informational output
  -v, --verbose       Enable verbose/debug output
  -h, --help          Show this help message and exit

Examples:
  ./helpers/build.sh                          # Full build (tests + binary + docs)
  ./helpers/build.sh binary --skip-tests      # Fast standalone binary rebuild
  ./helpers/build.sh docs                     # Build mkdocs-kit documentation only
  ./helpers/build.sh presentations --single-file
  ./helpers/build.sh clean --clean-venv       # Full clean including .venv
EOF
}

parse_args() {
    local positional_set=0

    while [[ $# -gt 0 ]]; do
        case "$1" in
            all|setup|test|binary|docs|presentations|clean)
                if [[ "$positional_set" == "1" ]]; then
                    die_usage "Multiple targets specified: '$TARGET' and '$1'"
                fi
                TARGET="$1"
                positional_set=1
                shift
                ;;
            --target)
                [[ $# -lt 2 ]] && die_usage "--target requires a value"
                TARGET="$2"
                shift 2
                ;;
            --target=*)
                TARGET="${1#*=}"
                shift
                ;;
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
                [[ $# -lt 2 ]] && die_usage "--backend requires a value (auto|uv|venv|pip)"
                BACKEND="$2"
                shift 2
                ;;
            --backend=*)
                BACKEND="${1#*=}"
                shift
                ;;
            --skip-prereqs)
                SKIP_PREREQS=1
                shift
                ;;
            --skip-setup)
                SKIP_SETUP=1
                shift
                ;;
            --skip-tests)
                SKIP_TESTS=1
                shift
                ;;
            --skip-smoke)
                SKIP_SMOKE=1
                shift
                ;;
            --clean)
                CLEAN_FIRST=1
                shift
                ;;
            --clean-venv)
                CLEAN_VENV=1
                shift
                ;;
            --offline)
                OFFLINE=1
                shift
                ;;
            --single-file)
                SINGLE_FILE_FLAG="--single-file"
                shift
                ;;
            --multi-file)
                SINGLE_FILE_FLAG="--multi-file"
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
                die_usage "Unknown argument: $1"
                ;;
        esac
    done

    case "$TARGET" in
        all|setup|test|binary|docs|presentations|clean) ;;
        *) die_usage "Invalid target '$TARGET'. Expected: all, setup, test, binary, docs, presentations, clean" ;;
    esac

    case "$BACKEND" in
        auto|uv|venv|pip) ;;
        *) die_usage "Invalid --backend '$BACKEND'. Expected: auto, uv, venv, pip" ;;
    esac

    if [[ "$VENV_DIR" != /* ]]; then
        VENV_DIR="$PROJECT_ROOT/$VENV_DIR"
    fi

    ia_refresh_colors
}

common_child_flags() {
    local -n _arr="$1"
    [[ "$IA_NO_COLOR" == "1" ]] && _arr+=(--no-color)
    [[ "$IA_QUIET" == "1" ]] && _arr+=(--quiet)
    [[ "$IA_VERBOSE" == "1" ]] && _arr+=(--verbose)
    return 0
}

stage_clean() {
    log_step "Cleaning build artifacts"
    local paths=(
        "$PROJECT_ROOT/build"
        "$PROJECT_ROOT/dist"
        "$PROJECT_ROOT/site"
        "$PROJECT_ROOT/.pytest_cache"
        "$PROJECT_ROOT/impress-again.spec"
        "$PROJECT_ROOT/mkdocs-kit.log"
        "$PROJECT_ROOT/documentation.pdf"
        "$PROJECT_ROOT/documentation.docx"
        "$PROJECT_ROOT/man"
    )
    local p
    for p in "${paths[@]}"; do
        if [[ -e "$p" ]]; then
            log_info "Removing $p"
            ia_run rm -rf "$p"
        fi
    done

    if [[ "$CLEAN_VENV" == "1" ]]; then
        if [[ -n "$VENV_DIR" && "$VENV_DIR" != "/" && "$VENV_DIR" != "$HOME" && "$VENV_DIR" != "$PROJECT_ROOT" && -e "$VENV_DIR" ]]; then
            log_info "Removing virtual environment $VENV_DIR"
            ia_run rm -rf "$VENV_DIR"
        fi
    fi
    log_ok "Clean complete."
}

stage_prereqs() {
    local scope="$1"
    if [[ "$SKIP_PREREQS" == "1" ]]; then
        log_info "Skipping prerequisite check (--skip-prereqs)."
        return 0
    fi
    local args=(--target "$scope")
    [[ -n "$REQUESTED_PYTHON" ]] && args+=(--python "$REQUESTED_PYTHON")
    common_child_flags args
    "$SCRIPT_DIR/check-prereqs.sh" "${args[@]}"
}

stage_setup() {
    if [[ "$SKIP_SETUP" == "1" ]]; then
        log_info "Skipping venv and dependency setup (--skip-setup)."
        return 0
    fi

    local venv_backend="$BACKEND"
    [[ "$venv_backend" == "pip" ]] && venv_backend="venv"
    local deps_backend="$BACKEND"
    [[ "$deps_backend" == "venv" ]] && deps_backend="pip"

    local venv_args=(--venv "$VENV_DIR" --backend "$venv_backend")
    [[ -n "$REQUESTED_PYTHON" ]] && venv_args+=(--python "$REQUESTED_PYTHON")
    [[ "$IA_DRY_RUN" == "1" ]] && venv_args+=(--dry-run)
    common_child_flags venv_args
    "$SCRIPT_DIR/setup-venv.sh" "${venv_args[@]}"

    local deps_args=(--venv "$VENV_DIR" --backend "$deps_backend")
    [[ -n "$REQUESTED_PYTHON" ]] && deps_args+=(--python "$REQUESTED_PYTHON")
    [[ "$OFFLINE" == "1" ]] && deps_args+=(--offline)
    [[ "$IA_DRY_RUN" == "1" ]] && deps_args+=(--dry-run)
    common_child_flags deps_args
    "$SCRIPT_DIR/setup-deps.sh" "${deps_args[@]}"
}

resolve_venv_python_or_die() {
    if [[ "$IA_DRY_RUN" == "1" ]]; then
        echo "$VENV_DIR/bin/python"
        return 0
    fi
    ia_venv_python "$VENV_DIR" || die "Virtual environment Python not found in $VENV_DIR. Run without --skip-setup or run ./helpers/setup-venv.sh first."
}

stage_tests() {
    if [[ "$SKIP_TESTS" == "1" ]]; then
        log_info "Skipping test suite (--skip-tests)."
        return 0
    fi
    log_step "Running unit and integration test suite (pytest)"
    local vpy
    vpy="$(resolve_venv_python_or_die)"

    local pytest_args=(-m pytest)
    if [[ "$IA_QUIET" == "1" ]]; then
        pytest_args+=(-q)
    else
        pytest_args+=(-v)
    fi

    (
        cd "$PROJECT_ROOT"
        ia_run "$vpy" "${pytest_args[@]}"
    )
    log_ok "Test suite passed."
}

stage_binary() {
    log_step "Building standalone Linux executable (PyInstaller)"
    local vpy
    vpy="$(resolve_venv_python_or_die)"

    (
        cd "$PROJECT_ROOT"
        ia_run "$vpy" "$PROJECT_ROOT/scripts/build_binary.py"
    )

    local binary="$PROJECT_ROOT/dist/impress-again"
    if [[ "$IA_DRY_RUN" == "0" ]]; then
        [[ -x "$binary" ]] || die "Expected binary was not produced at $binary"
        local size_h
        size_h="$(du -h "$binary" | awk '{print $1}')"
        log_ok "Standalone binary built: $binary ($size_h)"
    fi
}

stage_smoke_test() {
    if [[ "$SKIP_SMOKE" == "1" ]]; then
        log_info "Skipping standalone binary smoke tests (--skip-smoke)."
        return 0
    fi

    local binary="$PROJECT_ROOT/dist/impress-again"
    log_step "Smoke-testing standalone binary on sample presentations"

    if [[ "$IA_DRY_RUN" == "0" && ! -x "$binary" ]]; then
        die "Standalone binary not found at $binary"
    fi

    ia_run "$binary" --version

    local deck name out_dir
    for deck in "$PROJECT_ROOT"/tests/presentations/*; do
        [[ -d "$deck" ]] || continue
        name="$(basename "$deck")"
        out_dir="$PROJECT_ROOT/build/smoke/$name"
        log_info "Validating & building sample deck: $name"
        ia_run "$binary" validate "$deck"
        ia_run "$binary" build "$deck" -o "$out_dir"
        if [[ "$IA_DRY_RUN" == "0" ]]; then
            [[ -f "$out_dir/index.html" ]] || die "Smoke test failed: missing $out_dir/index.html"
        fi
    done
    log_ok "All binary smoke tests passed."
}

stage_docs() {
    log_step "Building documentation site with vendored mkdocs-kit"
    local mkdocs_bin="$PROJECT_ROOT/tools/mkdocs-kit"

    if [[ "$IA_DRY_RUN" == "0" ]]; then
        [[ -f "$mkdocs_bin" ]] || die "Missing $mkdocs_bin"
        if ia_is_lfs_pointer "$mkdocs_bin"; then
            die "tools/mkdocs-kit is a Git LFS pointer. Run: git lfs pull"
        fi
        if [[ ! -x "$mkdocs_bin" ]]; then
            log_info "Making tools/mkdocs-kit executable..."
            ia_run chmod +x "$mkdocs_bin"
        fi
    fi

    (
        cd "$PROJECT_ROOT"
        ia_run "$mkdocs_bin" build
    )

    if [[ "$IA_DRY_RUN" == "0" ]]; then
        local required_pages=(
            "$PROJECT_ROOT/site/index.html"
            "$PROJECT_ROOT/site/requirements/index.html"
            "$PROJECT_ROOT/site/use-cases/index.html"
            "$PROJECT_ROOT/site/feature-requests/index.html"
        )
        local page
        for page in "${required_pages[@]}"; do
            [[ -f "$page" ]] || die "Expected generated documentation page missing: $page"
        done
        log_ok "Documentation site generated: $PROJECT_ROOT/site/index.html"
    fi
}

stage_presentations() {
    log_step "Validating and building all sample presentations"
    local vpy
    vpy="$(resolve_venv_python_or_die)"

    local deck name out_dir
    for deck in "$PROJECT_ROOT"/tests/presentations/*; do
        [[ -d "$deck" ]] || continue
        name="$(basename "$deck")"
        out_dir="$PROJECT_ROOT/build/presentations/$name"
        log_info "Processing deck: $name"
        ia_run "$vpy" -m impress_again validate "$deck"
        if [[ -n "$SINGLE_FILE_FLAG" ]]; then
            ia_run "$vpy" -m impress_again build "$deck" -o "$out_dir" "$SINGLE_FILE_FLAG"
        else
            ia_run "$vpy" -m impress_again build "$deck" -o "$out_dir"
        fi
        if [[ "$IA_DRY_RUN" == "0" ]]; then
            [[ -f "$out_dir/index.html" ]] || die "Build failed: missing $out_dir/index.html"
        fi
    done
    log_ok "Sample presentations built under: $PROJECT_ROOT/build/presentations/"
}

print_summary() {
    local start_ts="$1"
    local end_ts elapsed
    end_ts="$(date +%s)"
    elapsed=$(( end_ts - start_ts ))

    [[ "$IA_QUIET" == "1" ]] && return 0

    printf "\n%s============================================================%s\n" "$C_CYAN" "$C_RESET"
    printf "%sBuild succeeded%s (target: %s, elapsed: %s)\n" "$C_GREEN$C_BOLD" "$C_RESET" "$TARGET" "$(ia_format_duration "$elapsed")"
    if [[ "$IA_DRY_RUN" == "0" ]]; then
        [[ -x "$PROJECT_ROOT/dist/impress-again" ]]  && printf "  • Binary:        %s\n" "$PROJECT_ROOT/dist/impress-again"
        [[ -f "$PROJECT_ROOT/site/index.html" ]]     && printf "  • Docs site:     %s\n" "$PROJECT_ROOT/site/index.html"
        [[ -f "$PROJECT_ROOT/documentation.pdf" ]]   && printf "  • Docs PDF:      %s\n" "$PROJECT_ROOT/documentation.pdf"
        [[ -d "$PROJECT_ROOT/build/presentations" ]] && printf "  • Presentations: %s\n" "$PROJECT_ROOT/build/presentations"
    fi
    printf "%s============================================================%s\n" "$C_CYAN" "$C_RESET"
}

main() {
    parse_args "$@"
    local start_ts
    start_ts="$(date +%s)"

    if [[ "$CLEAN_FIRST" == "1" && "$TARGET" != "clean" ]]; then
        stage_clean
    fi

    case "$TARGET" in
        clean)
            stage_clean
            ;;
        setup)
            stage_prereqs dev
            stage_setup
            ;;
        test)
            stage_prereqs dev
            stage_setup
            stage_tests
            ;;
        binary)
            stage_prereqs binary
            stage_setup
            stage_tests
            stage_binary
            stage_smoke_test
            ;;
        docs)
            stage_prereqs docs
            stage_docs
            ;;
        presentations)
            stage_prereqs dev
            stage_setup
            stage_presentations
            ;;
        all)
            stage_prereqs all
            stage_setup
            stage_tests
            stage_binary
            stage_smoke_test
            stage_docs
            ;;
    esac

    print_summary "$start_ts"
}

main "$@"
