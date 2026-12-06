#!/usr/bin/env bash
# ==============================================================================
# helpers/lib/common.sh — Shared utilities for impress-again helper scripts
# ==============================================================================
# Sourced by scripts in helpers/. Provides:
#   - Project root resolution (independent of caller working directory)
#   - Consistent colorized logging respecting NO_COLOR and non-TTY streams
#   - Linux distribution and package manager detection
#   - Python (>= 3.11) and uv discovery
#   - Virtual environment path resolution
#   - Duration formatting and safe command execution helpers
# ==============================================================================

# Guard against multiple sourcing
if [[ -n "${_IA_COMMON_SH_LOADED:-}" ]]; then
    return 0
fi
readonly _IA_COMMON_SH_LOADED=1

# Minimum required Python version (matches pyproject.toml requires-python)
readonly IA_MIN_PYTHON_MAJOR=3
readonly IA_MIN_PYTHON_MINOR=11

# Resolve repository root robustly (follows symlinks)
_ia_resolve_project_root() {
    local source_path="${BASH_SOURCE[0]}"
    local dir
    while [[ -L "$source_path" ]]; do
        dir="$(cd -P "$(dirname "$source_path")" >/dev/null 2>&1 && pwd)"
        source_path="$(readlink "$source_path")"
        [[ "$source_path" != /* ]] && source_path="$dir/$source_path"
    done
    dir="$(cd -P "$(dirname "$source_path")" >/dev/null 2>&1 && pwd)"
    # helpers/lib -> helpers -> repo root
    cd -P "$dir/../.." >/dev/null 2>&1 && pwd
}

export PROJECT_ROOT="${PROJECT_ROOT:-$(_ia_resolve_project_root)}"
export HELPERS_DIR="$PROJECT_ROOT/helpers"
export VENV_DIR="${VENV_DIR:-$PROJECT_ROOT/.venv}"

# Global runtime flags (can be overridden by CLI flags in callers)
export IA_VERBOSE="${IA_VERBOSE:-0}"
export IA_QUIET="${IA_QUIET:-0}"
export IA_NO_COLOR="${IA_NO_COLOR:-0}"
export IA_DRY_RUN="${IA_DRY_RUN:-0}"

# ------------------------------------------------------------------------------
# Color & Output Formatting
# ------------------------------------------------------------------------------
_ia_init_colors() {
    if [[ "$IA_NO_COLOR" == "1" ]] || [[ -n "${NO_COLOR:-}" ]] || [[ "${TERM:-}" == "dumb" ]] || [[ ! -t 1 ]]; then
        C_RESET=""
        C_BOLD=""
        C_DIM=""
        C_RED=""
        C_GREEN=""
        C_YELLOW=""
        C_BLUE=""
        C_CYAN=""
    else
        C_RESET=$'\033[0m'
        C_BOLD=$'\033[1m'
        C_DIM=$'\033[2m'
        C_RED=$'\033[31m'
        C_GREEN=$'\033[32m'
        C_YELLOW=$'\033[33m'
        C_BLUE=$'\033[34m'
        C_CYAN=$'\033[36m'
    fi
}
_ia_init_colors

# Re-evaluate colors after CLI flag parsing
ia_refresh_colors() {
    _ia_init_colors
}

log_step() {
    [[ "$IA_QUIET" == "1" ]] && return 0
    printf "\n%s==>%s %s%s%s\n" "$C_CYAN" "$C_RESET" "$C_BOLD" "$*" "$C_RESET"
}

log_info() {
    [[ "$IA_QUIET" == "1" ]] && return 0
    printf "%s[INFO]%s  %s\n" "$C_BLUE" "$C_RESET" "$*"
}

log_ok() {
    [[ "$IA_QUIET" == "1" ]] && return 0
    printf "%s[OK]%s    %s\n" "$C_GREEN" "$C_RESET" "$*"
}

log_warn() {
    printf "%s[WARN]%s  %s\n" "$C_YELLOW" "$C_RESET" "$*" >&2
}

log_error() {
    printf "%s[ERROR]%s %s\n" "$C_RED" "$C_RESET" "$*" >&2
}

log_debug() {
    [[ "$IA_VERBOSE" != "1" ]] && return 0
    printf "%s[DEBUG]%s %s\n" "$C_DIM" "$C_RESET" "$*" >&2
}

die() {
    log_error "$*"
    exit 1
}

die_usage() {
    log_error "$*"
    log_error "Run with --help for usage information."
    exit 2
}

# Run a command, printing it in verbose/dry-run modes
ia_run() {
    if [[ "$IA_DRY_RUN" == "1" ]]; then
        printf "%s[DRY-RUN]%s %s\n" "$C_YELLOW" "$C_RESET" "$(printf '%q ' "$@")"
        return 0
    fi
    log_debug "Executing: $(printf '%q ' "$@")"
    "$@"
}

# Format elapsed seconds as human-readable string (e.g. 1m 23s or 4s)
ia_format_duration() {
    local total="${1:-0}"
    local mins=$(( total / 60 ))
    local secs=$(( total % 60 ))
    if (( mins > 0 )); then
        printf "%dm %ds" "$mins" "$secs"
    else
        printf "%ds" "$secs"
    fi
}

# ------------------------------------------------------------------------------
# Linux OS & Package Manager Detection
# ------------------------------------------------------------------------------
export IA_OS_NAME=""
export IA_DISTRO_ID="unknown"
export IA_DISTRO_LIKE=""
export IA_DISTRO_PRETTY="Unknown Linux"
export IA_PKG_MANAGER="unknown"
export IA_LIBC="unknown"

ia_detect_os() {
    IA_OS_NAME="$(uname -s 2>/dev/null || echo unknown)"

    if [[ -r /etc/os-release ]]; then
        # Parse safely without sourcing untrusted shell constructs
        local line key val
        while IFS= read -r line || [[ -n "$line" ]]; do
            [[ "$line" =~ ^[[:space:]]*# ]] && continue
            [[ "$line" != *=* ]] && continue
            key="${line%%=*}"
            val="${line#*=}"
            val="${val%\"}"
            val="${val#\"}"
            val="${val%\'}"
            val="${val#\'}"
            case "$key" in
                ID)          IA_DISTRO_ID="$val" ;;
                ID_LIKE)     IA_DISTRO_LIKE="$val" ;;
                PRETTY_NAME) IA_DISTRO_PRETTY="$val" ;;
            esac
        done < /etc/os-release
    elif [[ "$IA_OS_NAME" == "Darwin" ]]; then
        IA_DISTRO_ID="macos"
        IA_DISTRO_PRETTY="macOS $(sw_vers -productVersion 2>/dev/null || true)"
    fi

    # Detect system package manager
    if command -v apt-get >/dev/null 2>&1; then
        IA_PKG_MANAGER="apt"
    elif command -v dnf >/dev/null 2>&1; then
        IA_PKG_MANAGER="dnf"
    elif command -v yum >/dev/null 2>&1; then
        IA_PKG_MANAGER="yum"
    elif command -v pacman >/dev/null 2>&1; then
        IA_PKG_MANAGER="pacman"
    elif command -v zypper >/dev/null 2>&1; then
        IA_PKG_MANAGER="zypper"
    elif command -v apk >/dev/null 2>&1; then
        IA_PKG_MANAGER="apk"
    elif command -v xbps-install >/dev/null 2>&1; then
        IA_PKG_MANAGER="xbps"
    elif command -v emerge >/dev/null 2>&1; then
        IA_PKG_MANAGER="emerge"
    elif command -v nix-env >/dev/null 2>&1; then
        IA_PKG_MANAGER="nix"
    elif command -v brew >/dev/null 2>&1; then
        IA_PKG_MANAGER="brew"
    fi

    # Detect C library (glibc vs musl) on Linux
    if [[ "$IA_OS_NAME" == "Linux" ]]; then
        local ldd_out=""
        ldd_out="$(ldd --version 2>&1 || true)"
        if grep -qiE "glibc|gnu libc" <<<"$ldd_out"; then
            IA_LIBC="glibc"
        elif grep -qi "musl" <<<"$ldd_out"; then
            IA_LIBC="musl"
        fi
    fi
}

# Return distro-specific install command hint for a logical prerequisite name
ia_install_hint() {
    local feature="$1"
    case "$feature:$IA_PKG_MANAGER" in
        python:apt)      echo "sudo apt-get update && sudo apt-get install -y python3 python3-venv python3-pip" ;;
        python:dnf)      echo "sudo dnf install -y python3 python3-pip" ;;
        python:yum)      echo "sudo yum install -y python3 python3-pip" ;;
        python:pacman)   echo "sudo pacman -S --needed python python-pip" ;;
        python:zypper)   echo "sudo zypper install -y python311 python311-pip" ;;
        python:apk)      echo "sudo apk add python3 py3-pip" ;;
        python:xbps)     echo "sudo xbps-install -Sy python3 python3-pip" ;;
        python:*)        echo "Install Python >= ${IA_MIN_PYTHON_MAJOR}.${IA_MIN_PYTHON_MINOR} via your distribution package manager or https://www.python.org/" ;;

        venv:apt)        echo "sudo apt-get update && sudo apt-get install -y python3-venv" ;;
        venv:dnf)        echo "sudo dnf install -y python3-libs" ;;
        venv:pacman)     echo "sudo pacman -S --needed python" ;;
        venv:zypper)     echo "sudo zypper install -y python3-virtualenv" ;;
        venv:apk)        echo "sudo apk add python3 py3-virtualenv" ;;
        venv:*)          echo "Install your distribution's python3-venv package (or install uv)" ;;

        libpython:apt)   echo "sudo apt-get update && sudo apt-get install -y python3-dev libpython3-dev" ;;
        libpython:dnf)   echo "sudo dnf install -y python3-devel" ;;
        libpython:yum)   echo "sudo yum install -y python3-devel" ;;
        libpython:pacman) echo "sudo pacman -S --needed python" ;;
        libpython:zypper) echo "sudo zypper install -y python3-devel" ;;
        libpython:apk)   echo "sudo apk add python3-dev" ;;
        libpython:*)     echo "Install Python shared libraries (python3-dev / python3-devel) or use uv-managed Python" ;;

        binutils:apt)    echo "sudo apt-get update && sudo apt-get install -y binutils" ;;
        binutils:dnf)    echo "sudo dnf install -y binutils" ;;
        binutils:yum)    echo "sudo yum install -y binutils" ;;
        binutils:pacman) echo "sudo pacman -S --needed binutils" ;;
        binutils:zypper) echo "sudo zypper install -y binutils" ;;
        binutils:apk)    echo "sudo apk add binutils" ;;
        binutils:xbps)   echo "sudo xbps-install -Sy binutils" ;;
        binutils:*)      echo "Install binutils (provides objdump and strip required by PyInstaller)" ;;

        git-lfs:apt)     echo "sudo apt-get update && sudo apt-get install -y git-lfs && git lfs install && git lfs pull" ;;
        git-lfs:dnf)     echo "sudo dnf install -y git-lfs && git lfs install && git lfs pull" ;;
        git-lfs:pacman)  echo "sudo pacman -S --needed git-lfs && git lfs install && git lfs pull" ;;
        git-lfs:zypper)  echo "sudo zypper install -y git-lfs && git lfs install && git lfs pull" ;;
        git-lfs:apk)     echo "sudo apk add git-lfs && git lfs install && git lfs pull" ;;
        git-lfs:*)       echo "Install git-lfs and run: git lfs install && git lfs pull" ;;

        node:apt)        echo "sudo apt-get update && sudo apt-get install -y nodejs" ;;
        node:dnf)        echo "sudo dnf install -y nodejs" ;;
        node:pacman)     echo "sudo pacman -S --needed nodejs" ;;
        node:zypper)     echo "sudo zypper install -y nodejs" ;;
        node:apk)        echo "sudo apk add nodejs" ;;
        node:*)          echo "Install Node.js (optional, used for JS/WASM masking unit tests)" ;;

        uv:*)            echo "curl -LsSf https://astral.sh/uv/install.sh | sh" ;;
        *)               echo "Install '$feature' using your system package manager" ;;
    esac
}

# ------------------------------------------------------------------------------
# Tool & Python Discovery
# ------------------------------------------------------------------------------

# Locate uv binary (PATH, ~/.local/bin, ~/.cargo/bin)
ia_find_uv() {
    if command -v uv >/dev/null 2>&1; then
        command -v uv
        return 0
    fi
    local candidate
    for candidate in "$HOME/.local/bin/uv" "$HOME/.cargo/bin/uv"; do
        if [[ -x "$candidate" ]]; then
            echo "$candidate"
            return 0
        fi
    done
    return 1
}

# Return "major.minor.patch" for a given Python executable
ia_python_version() {
    local py="$1"
    "$py" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")' 2>/dev/null
}

# Return 0 if given Python executable meets >= IA_MIN_PYTHON_MAJOR.IA_MIN_PYTHON_MINOR
ia_python_meets_min() {
    local py="$1"
    "$py" -c "import sys; sys.exit(0 if sys.version_info >= (${IA_MIN_PYTHON_MAJOR}, ${IA_MIN_PYTHON_MINOR}) else 1)" 2>/dev/null
}

# Find a suitable Python executable (>= 3.11). Optional arg: user-requested Python binary/path.
ia_find_python() {
    local requested="${1:-${PYTHON:-}}"
    if [[ -n "$requested" ]]; then
        if command -v "$requested" >/dev/null 2>&1; then
            local resolved
            resolved="$(command -v "$requested")"
            if ia_python_meets_min "$resolved"; then
                echo "$resolved"
                return 0
            fi
        elif [[ -x "$requested" ]] && ia_python_meets_min "$requested"; then
            echo "$requested"
            return 0
        fi
        return 1
    fi

    local candidate resolved
    for candidate in python3 python3.13 python3.12 python3.11 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            resolved="$(command -v "$candidate")"
            if ia_python_meets_min "$resolved"; then
                echo "$resolved"
                return 0
            fi
        fi
    done
    return 1
}

# Return path to python inside a venv directory
ia_venv_python() {
    local vdir="${1:-$VENV_DIR}"
    if [[ -x "$vdir/bin/python" ]]; then
        echo "$vdir/bin/python"
        return 0
    elif [[ -x "$vdir/bin/python3" ]]; then
        echo "$vdir/bin/python3"
        return 0
    fi
    return 1
}

# Check if a file looks like a Git LFS pointer rather than the actual binary
ia_is_lfs_pointer() {
    local file="$1"
    [[ -f "$file" ]] || return 1
    # LFS pointer files are small text files starting with "version https://git-lfs.github.com/spec/"
    local size
    size="$(wc -c < "$file" 2>/dev/null || echo 0)"
    if (( size < 512 )) && head -n 1 "$file" 2>/dev/null | grep -q "^version https://git-lfs.github.com/spec/"; then
        return 0
    fi
    return 1
}
