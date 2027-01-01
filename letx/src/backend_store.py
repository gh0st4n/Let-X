"""Install the static xbps-src backend and prepare a per-user writable copy."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

SYSTEM_BACKEND_DIRS = (
    Path("/usr/share/letx/backend"),
    Path("/usr/local/share/letx/backend"),
    Path("/usr/libexec/letx/backend"),
)
SYSTEM_BACKEND_INSTALL_REL = Path("usr/share/letx/backend")
BACKEND_VERSION_MARKER = ".letx-version"

BACKEND_STATIC_FILES = ("xbps-src", "COPYING")
BACKEND_STATIC_DIRS = ("common", "etc")
BACKEND_CORE_SRCPKGS = ("base-chroot", "base-files", "xbps-triggers")
BACKEND_REQUIRED = (
    "xbps-src",
    "common",
    "common/shlibs",
    "common/options.description",
    "common/repo-keys",
    "common/scripts/parse-py-metadata.py",
    "common/xbps-src",
    "etc",
    "etc/defaults.conf",
    "etc/defaults.virtual",
    "etc/xbps.d",
    "srcpkgs",
    "srcpkgs/base-chroot",
    "srcpkgs/base-files",
    "srcpkgs/xbps-triggers",
)


def has_backend_executable(directory: str | Path) -> bool:
    """Return true when the directory contains the xbps-src executable file."""
    return (Path(directory) / "xbps-src").is_file()


def validate_backend_source(source: str | Path) -> list[str]:
    """Return missing required components in a backend source tree."""
    root = Path(source)
    return [relative for relative in BACKEND_REQUIRED if not (root / relative).exists()]


def _ignore_runtime(_directory: str, names: list[str]) -> set[str]:
    ignored: set[str] = set()
    for name in names:
        if (
            name in {"__pycache__", ".git"}
            or name.endswith(".pyc")
            or name.startswith(".xbps-checkvers-")
        ):
            ignored.add(name)
    return ignored


def _remove_existing(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _copy_static_payload(source: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)

    for name in BACKEND_STATIC_FILES:
        item = source / name
        if item.is_file() or item.is_symlink():
            target = destination / name
            _remove_existing(target)
            shutil.copy2(item, target, follow_symlinks=False)

    for name in BACKEND_STATIC_DIRS:
        item = source / name
        if item.is_dir() and not item.is_symlink():
            target = destination / name
            _remove_existing(target)
            shutil.copytree(
                item,
                target,
                symlinks=True,
                copy_function=shutil.copy2,
                ignore=_ignore_runtime,
            )

    srcpkgs = destination / "srcpkgs"
    if srcpkgs.is_symlink() or srcpkgs.is_file():
        _remove_existing(srcpkgs)
    srcpkgs.mkdir(parents=True, exist_ok=True)
    for name in BACKEND_CORE_SRCPKGS:
        item = source / "srcpkgs" / name
        if item.is_dir() and not item.is_symlink():
            target = srcpkgs / name
            _remove_existing(target)
            shutil.copytree(
                item,
                target,
                symlinks=True,
                copy_function=shutil.copy2,
                ignore=_ignore_runtime,
            )


def _read_marker(directory: Path) -> str | None:
    marker = directory / BACKEND_VERSION_MARKER
    try:
        return marker.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def install_system_backend(
    source: str | Path,
    destdir: str | Path,
    version: str,
) -> Path:
    """Install only static backend files into the system data path."""
    source_path = Path(source)
    missing = validate_backend_source(source_path)
    if missing:
        raise ValueError(
            "backend source is incomplete; missing: " + ", ".join(missing)
        )

    destination = Path(destdir) / SYSTEM_BACKEND_INSTALL_REL
    destination.parent.mkdir(parents=True, exist_ok=True)

    stage = Path(
        tempfile.mkdtemp(
            prefix=f".{destination.name}.stage.",
            dir=str(destination.parent),
        )
    )
    os.chmod(stage, 0o755)
    backup: Path | None = None
    try:
        _copy_static_payload(source_path, stage)
        (stage / BACKEND_VERSION_MARKER).write_text(
            f"{version}\n", encoding="utf-8"
        )

        if destination.is_symlink() or destination.is_file():
            destination.unlink()
        elif destination.exists():
            backup = destination.with_name(
                f".{destination.name}.backup.{os.getpid()}"
            )
            if backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
            destination.rename(backup)

        stage.rename(destination)
        stage = None  # type: ignore[assignment]
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
            backup = None
        return destination
    except Exception:
        if stage is not None and stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
        if backup is not None and backup.exists() and not destination.exists():
            backup.rename(destination)
        raise


def uninstall_system_backend(destdir: str | Path) -> bool:
    """Remove the system backend only when the Let-X marker exists."""
    destination = Path(destdir) / SYSTEM_BACKEND_INSTALL_REL
    if not destination.exists() and not destination.is_symlink():
        return False
    if destination.is_symlink():
        raise ValueError(f"refusing to remove symlink backend path: {destination}")
    if not (destination / BACKEND_VERSION_MARKER).is_file():
        raise ValueError(
            f"backend directory is not managed by Let-X: {destination}"
        )
    shutil.rmtree(destination)
    try:
        destination.parent.rmdir()
    except OSError:
        pass
    return True


def user_backend_dir(home: str | Path | None = None) -> Path:
    """Return the per-user writable backend workspace path."""
    home_path = Path.home() if home is None else Path(home)
    return home_path / ".local" / "share" / "letx" / "backend"


def ensure_user_backend(
    system_source: str | Path,
    home: str | Path | None = None,
) -> Path:
    """Create or refresh a writable user copy of the static system backend."""
    source = Path(system_source)
    target = user_backend_dir(home)
    if target.is_symlink():
        raise OSError(f"refusing to use symlink backend workspace: {target}")

    source_marker = _read_marker(source)
    target_marker = _read_marker(target)
    if has_backend_executable(target) and source_marker == target_marker:
        return target

    target.parent.mkdir(parents=True, exist_ok=True)
    _copy_static_payload(source, target)
    if source_marker is not None:
        (target / BACKEND_VERSION_MARKER).write_text(
            f"{source_marker}\n", encoding="utf-8"
        )
    return target


__all__ = [
    "BACKEND_CORE_SRCPKGS",
    "BACKEND_REQUIRED",
    "BACKEND_STATIC_DIRS",
    "BACKEND_STATIC_FILES",
    "BACKEND_VERSION_MARKER",
    "SYSTEM_BACKEND_DIRS",
    "SYSTEM_BACKEND_INSTALL_REL",
    "ensure_user_backend",
    "has_backend_executable",
    "install_system_backend",
    "uninstall_system_backend",
    "user_backend_dir",
    "validate_backend_source",
]
