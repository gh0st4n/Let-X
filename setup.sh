#!/bin/bash
################################################################################
# Let-X Installation & Uninstallation Script
#
# Installation method: build_style=python3-pep517
# Reference: letx/backend/common/build-style/python3-pep517.sh
#   do_build:   python3 -m build --no-isolation --wheel
#   do_install: python3 -m installer --destdir ${DESTDIR} --no-compile-bytecode dist/*.whl
#
# This script requires root. When started as a normal user, it re-runs itself
# through sudo and asks for the password.
################################################################################
set -euo pipefail

APP_NAME="letx"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_PATH="$REPO_DIR/$(basename "${BASH_SOURCE[0]}")"
DESTDIR="${DESTDIR:-/}"
MIN_PYTHON_VERSION="3.11"
PYTHON_BIN=""
BUILD_PACKAGES=(python3-build python3-installer python3-setuptools python3-wheel)

BUILD_WORKDIR=""
EGG_INFO_EXISTED=1
BUILD_DIR_EXISTED=1

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1" >&2; }

print_banner() {
    echo -e "${BLUE}"
    echo "╔═══════════════════════════════════════════════════════╗"
    echo "║          Let-X - VUR Helper Tool                      ║"
    echo "║       Installation/Uninstallation Script              ║"
    echo "║       Method: build_style=python3-pep517              ║"
    echo "╚═══════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

print_help() {
    cat <<EOF
Usage: $0 [OPTION]

Install or uninstall Let-X using the python3-pep517 build style.

Options:
  -i, --install       Build a wheel and install Let-X system-wide (default)
  -u, --uninstall     Remove installed Let-X files
  -c, --clean-config  Also remove ~/.config/letx when uninstalling
  -h, --help          Show this help message

Environment:
  DESTDIR             Target root directory for install/uninstall (default: /)
  PYTHON              Python interpreter to use (default: /usr/bin/python3)
EOF
}

resolve_python() {
    if [ -n "${PYTHON:-}" ]; then
        if command -v "$PYTHON" >/dev/null 2>&1; then
            PYTHON_BIN="$(command -v "$PYTHON")"
        else
            PYTHON_BIN="$PYTHON"
        fi
    elif [ -x /usr/bin/python3 ]; then
        PYTHON_BIN="/usr/bin/python3"
    else
        PYTHON_BIN="$(command -v python3 || true)"
    fi
}

require_root() {
    local uid
    uid="$(id -u)"
    if [ "$uid" -eq 0 ]; then
        return 0
    fi

    log_info "Root access is required. Asking for password to run with sudo..."
    if ! command -v sudo >/dev/null 2>&1; then
        log_error "sudo is not available. Run this script as root."
        exit 1
    fi
    exec sudo -- bash "$SCRIPT_PATH" "$@"
}

check_python() {
    if [ -z "${PYTHON_BIN:-}" ] || [ ! -x "$PYTHON_BIN" ]; then
        log_error "Python 3.11 or newer is required, but python3 was not found."
        exit 1
    fi

    local version
    if ! version="$("$PYTHON_BIN" -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')"; then
        log_error "Failed to run Python interpreter: $PYTHON_BIN"
        exit 1
    fi

    if [ "$(printf '%s\n' "$MIN_PYTHON_VERSION" "$version" | sort -V | head -n1)" != "$MIN_PYTHON_VERSION" ]; then
        log_error "Python $MIN_PYTHON_VERSION or newer is required. Found Python $version."
        exit 1
    fi
    log_info "Python $version found ($PYTHON_BIN)."
}

module_available() {
    "$PYTHON_BIN" -c "import $1" >/dev/null 2>&1
}

build_tools_ready() {
    module_available build &&
        module_available installer &&
        module_available setuptools &&
        module_available wheel
}

ensure_build_tools() {
    if build_tools_ready; then
        return 0
    fi

    log_info "Missing PEP 517 build tools. Installing: ${BUILD_PACKAGES[*]}"
    if command -v xbps-install >/dev/null 2>&1; then
        xbps-install -Sy "${BUILD_PACKAGES[@]}"
    else
        log_error "Missing Python modules: build, installer, setuptools, wheel."
        log_error "Install the PEP 517 build tools, then run this script again."
        exit 1
    fi

    if ! build_tools_ready; then
        log_error "Build tools are still missing after installation."
        exit 1
    fi
}

get_real_home() {
    local home=""
    if [ -n "${SUDO_USER:-}" ] && [ "${SUDO_USER}" != "root" ]; then
        home="$(getent passwd "$SUDO_USER" 2>/dev/null | cut -d: -f6 || true)"
    fi
    if [ -z "$home" ]; then
        home="${HOME:-/root}"
    fi
    printf '%s' "$home"
}

cleanup_build() {
    if [ -n "${BUILD_WORKDIR:-}" ] && [ -d "$BUILD_WORKDIR" ]; then
        rm -rf -- "$BUILD_WORKDIR"
    fi
    if [ "${EGG_INFO_EXISTED:-1}" -eq 0 ] && [ -e "$REPO_DIR/letx.egg-info" ]; then
        rm -rf -- "$REPO_DIR/letx.egg-info"
    fi
    if [ "${BUILD_DIR_EXISTED:-1}" -eq 0 ] && [ -e "$REPO_DIR/build" ]; then
        rm -rf -- "$REPO_DIR/build"
    fi
    BUILD_WORKDIR=""
}

remove_legacy_install() {
    local real_home="$1"

    if [ -f "/usr/local/bin/$APP_NAME" ] &&
        grep -q "from letx.main import main" "/usr/local/bin/$APP_NAME" 2>/dev/null; then
        rm -f -- "/usr/local/bin/$APP_NAME"
        log_info "Removed legacy system launcher /usr/local/bin/$APP_NAME"
    fi
    if [ -f "/usr/local/lib/$APP_NAME/main.py" ]; then
        rm -rf -- "/usr/local/lib/$APP_NAME"
        log_info "Removed legacy system package /usr/local/lib/$APP_NAME"
    fi

    if [ -n "$real_home" ] && [ "$real_home" != "/" ] && [ -d "$real_home" ]; then
        if [ -f "$real_home/.local/bin/$APP_NAME" ] &&
            grep -q "from letx.main import main" "$real_home/.local/bin/$APP_NAME" 2>/dev/null; then
            rm -f -- "$real_home/.local/bin/$APP_NAME"
            log_info "Removed legacy user launcher $real_home/.local/bin/$APP_NAME"
        fi
        if [ -f "$real_home/.local/lib/$APP_NAME/main.py" ]; then
            rm -rf -- "$real_home/.local/lib/$APP_NAME"
            log_info "Removed legacy user package $real_home/.local/lib/$APP_NAME"
        fi
    fi
}

install_letx() {
    log_info "Starting Let-X installation (build_style=python3-pep517)..."
    check_python
    ensure_build_tools

    if [ -e "$REPO_DIR/letx.egg-info" ]; then
        EGG_INFO_EXISTED=1
    else
        EGG_INFO_EXISTED=0
    fi
    if [ -e "$REPO_DIR/build" ]; then
        BUILD_DIR_EXISTED=1
    else
        BUILD_DIR_EXISTED=0
    fi

    BUILD_WORKDIR="$(mktemp -d)"
    trap cleanup_build EXIT

    log_info "Building wheel: python3 -m build --no-isolation --wheel"
    if ! (cd "$REPO_DIR" && "$PYTHON_BIN" -m build --no-isolation --wheel --outdir "$BUILD_WORKDIR" .); then
        log_error "Wheel build failed."
        exit 1
    fi

    local -a wheels=()
    shopt -s nullglob
    wheels=("$BUILD_WORKDIR"/*.whl)
    shopt -u nullglob
    if [ "${#wheels[@]}" -eq 0 ]; then
        log_error "No wheel file was produced."
        exit 1
    fi

    log_info "Installing wheel: python3 -m installer --destdir $DESTDIR --no-compile-bytecode"
    if ! "$PYTHON_BIN" -m installer --destdir "$DESTDIR" --no-compile-bytecode "${wheels[@]}"; then
        log_error "Wheel installation failed."
        exit 1
    fi

    cleanup_build
    trap - EXIT
    remove_legacy_install "$(get_real_home)"

    if [ "$DESTDIR" = "/" ]; then
        if command -v "$APP_NAME" >/dev/null 2>&1 && "$APP_NAME" --version >/dev/null 2>&1; then
            log_info "Let-X installed successfully: $(command -v "$APP_NAME")"
        else
            log_error "Installation verification failed: '$APP_NAME' was not found or cannot run."
            exit 1
        fi
    else
        log_info "Let-X installed into $DESTDIR."
    fi
}

uninstall_letx() {
    local clean_config="$1"
    check_python

    log_info "Removing Let-X installed with python3-pep517..."
    "$PYTHON_BIN" - "$DESTDIR" <<'PY'
import csv
import pathlib
import sys
import sysconfig

destdir = pathlib.Path(sys.argv[1])
purelib = sysconfig.get_path("purelib")
site = destdir / purelib.lstrip("/")
base = destdir.resolve()
root = site.resolve()

dist_infos = sorted(site.glob("letx-*.dist-info"))
if not dist_infos:
    print("[INFO] Let-X is not installed.")
    raise SystemExit(0)

removed = 0
parents = set()
for info in dist_infos:
    record = info / "RECORD"
    if not record.is_file():
        continue
    with record.open(newline="", encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if not row:
                continue
            target = (site / row[0]).resolve()
            try:
                target.relative_to(base)
            except ValueError:
                continue
            if target.is_file() or target.is_symlink():
                target.unlink()
                removed += 1
            parents.add(target.parent)

for directory in sorted(parents, key=lambda item: len(item.parts), reverse=True):
    while directory not in (base, root) and directory.is_dir():
        try:
            directory.rmdir()
        except OSError:
            break
        directory = directory.parent

print(f"[INFO] Removed {removed} installed file(s).")
PY

    local real_home config_dir
    real_home="$(get_real_home)"
    config_dir="$real_home/.config/$APP_NAME"

    remove_legacy_install "$real_home"

    if [ "$clean_config" = true ]; then
        if [ -n "$real_home" ] && [ "$real_home" != "/" ] && [ -d "$config_dir" ]; then
            log_info "Removing configuration directory $config_dir..."
            rm -rf -- "$config_dir"
        else
            log_info "Configuration directory not found: $config_dir"
        fi
    else
        log_info "Configuration preserved at $config_dir"
    fi

    log_info "Let-X uninstalled successfully."
}

main() {
    local action=""
    local clean_config=false
    local -a original_args=("$@")

    if [ "${#original_args[@]}" -eq 0 ]; then
        action="install"
    else
        while [ "$#" -gt 0 ]; do
            case "$1" in
                -i|--install)
                    action="install"
                    shift
                    ;;
                -u|--uninstall)
                    action="uninstall"
                    shift
                    ;;
                -c|--clean-config)
                    clean_config=true
                    shift
                    ;;
                -h|--help)
                    print_banner
                    print_help
                    exit 0
                    ;;
                *)
                    log_error "Unknown option: $1"
                    print_help
                    exit 1
                    ;;
            esac
        done
    fi

    if [ -z "$action" ]; then
        action="install"
    fi
    if [ "$clean_config" = true ] && [ "$action" != "uninstall" ]; then
        log_error "--clean-config can only be used with --uninstall."
        exit 1
    fi

    print_banner
    resolve_python
    require_root "${original_args[@]}"
    check_python

    case "$action" in
        install)
            install_letx
            ;;
        uninstall)
            uninstall_letx "$clean_config"
            ;;
    esac
}

main "$@"
