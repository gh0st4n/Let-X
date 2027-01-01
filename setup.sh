#!/bin/sh
################################################################################
# Let-X installer bootstrap
#
# Local use:
#   ./setup.sh
#   ./setup.sh --uninstall [--clean-config]
#
# One-line use:
#   curl -fsSL https://raw.githubusercontent.com/gh0st4n/Let-X/main/setup.sh | sudo sh
#
# When piped, this script downloads the Let-X source archive, extracts it to a
# temporary directory, and runs the Python installer from that archive.
################################################################################
set -eu

APP_NAME="letx"
REPO_SLUG="${LETX_REPO_SLUG:-gh0st4n/Let-X}"
REF="${LETX_REF:-main}"
BOOTSTRAP_ROOT=""
SRC_DIR=""

log_info() {
    printf '[INFO] %s\n' "$1"
}

log_error() {
    printf '[ERROR] %s\n' "$1" >&2
}

cleanup() {
    if [ -n "${BOOTSTRAP_ROOT:-}" ] && [ -d "$BOOTSTRAP_ROOT" ]; then
        rm -rf -- "$BOOTSTRAP_ROOT"
    fi
}
trap cleanup EXIT HUP INT TERM

resolve_local_source() {
    local self="$0"
    local script_dir=""
    if [ -f "$self" ]; then
        script_dir=$(CDPATH= cd -- "$(dirname -- "$self")" && pwd)
    fi
    if [ -n "$script_dir" ] &&
        [ -f "$script_dir/pyproject.toml" ] &&
        [ -f "$script_dir/setup" ] &&
        [ -d "$script_dir/letx" ]; then
        SRC_DIR="$script_dir"
        return 0
    fi
    return 1
}

download_source() {
    local archive_url="${LETX_ARCHIVE_URL:-https://github.com/${REPO_SLUG}/archive/refs/heads/${REF}.tar.gz}"
    local tmpdir archive extracted

    tmpdir=$(mktemp -d "${TMPDIR:-/tmp}/letx-setup.XXXXXX")
    BOOTSTRAP_ROOT="$tmpdir"
    archive="$tmpdir/source.tar.gz"

    log_info "Downloading Let-X source from $archive_url"
    if command -v curl >/dev/null 2>&1; then
        if ! curl -fsSL --retry 3 -o "$archive" "$archive_url"; then
            log_error "Failed to download Let-X source."
            exit 1
        fi
    elif command -v wget >/dev/null 2>&1; then
        if ! wget -q -O "$archive" "$archive_url"; then
            log_error "Failed to download Let-X source."
            exit 1
        fi
    else
        log_error "curl or wget is required to download Let-X source."
        exit 1
    fi

    mkdir -p "$tmpdir/src"
    if ! tar -xzf "$archive" -C "$tmpdir/src" --no-same-owner 2>/dev/null; then
        rm -rf -- "$tmpdir/src"
        mkdir -p "$tmpdir/src"
        if ! tar -xzf "$archive" -C "$tmpdir/src"; then
            log_error "Failed to extract the Let-X source archive."
            exit 1
        fi
    fi

    extracted=$(find "$tmpdir/src" -mindepth 1 -maxdepth 1 -type d | head -n 1)
    if [ -z "$extracted" ] || [ ! -f "$extracted/pyproject.toml" ] || [ ! -f "$extracted/setup" ]; then
        log_error "Downloaded archive does not contain a valid Let-X source tree."
        exit 1
    fi
    if [ ! -f "$extracted/letx/backend/xbps-src" ]; then
        log_error "Downloaded Let-X source does not contain letx/backend/xbps-src."
        exit 1
    fi
    SRC_DIR="$extracted"
}

resolve_python() {
    if [ -n "${PYTHON:-}" ]; then
        if [ -x "$PYTHON" ] || command -v "$PYTHON" >/dev/null 2>&1; then
            printf '%s' "$PYTHON"
            return 0
        fi
        return 1
    fi
    if [ -x /usr/bin/python3 ]; then
        printf '%s' /usr/bin/python3
        return 0
    fi
    command -v python3 2>/dev/null || return 1
}

main() {
    if ! resolve_local_source; then
        download_source
    fi

    PYTHON_BIN=$(resolve_python || true)
    if [ -z "$PYTHON_BIN" ]; then
        log_error "Python 3.11 or newer is required, but python3 was not found."
        exit 1
    fi

    "$PYTHON_BIN" "$SRC_DIR/setup" "$@"
}

main "$@"
