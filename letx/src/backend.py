"""Safe xbps-src backend validation, execution, and template materialization."""

import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from letx.src.config import Config
from letx.src.errors import BackendError, UsageError

# Operations that Let-X exposes through `letx -xs` in Phase 3. Destructive or
# state-changing maintenance targets stay out until a later phase adds an
# explicit policy for them.
SUPPORTED_XBPS_TARGETS = frozenset(
    {
        "build",
        "check",
        "chroot",
        "configure",
        "consistency-check",
        "extract",
        "fetch",
        "install",
        "list",
        "patch",
        "pkg",
        "show",
        "show-avail",
        "show-build-deps",
        "show-check-deps",
        "show-deps",
        "show-files",
        "show-hostmakedepends",
        "show-local-updates",
        "show-makedepends",
        "show-options",
        "show-repo-updates",
        "show-shlib-provides",
        "show-shlib-requires",
        "show-sys-updates",
        "show-var",
        "sort-dependencies",
        "update-check",
    }
)

TARGETS_WITHOUT_ARGUMENTS = frozenset(
    {
        "chroot",
        "consistency-check",
        "list",
        "show-local-updates",
        "show-repo-updates",
        "show-sys-updates",
    }
)

# Operations that can change build state or run build phases.
BUILD_TARGETS = frozenset(
    {
        "build",
        "check",
        "configure",
        "extract",
        "fetch",
        "install",
        "patch",
        "pkg",
    }
)

# Operations that only inspect templates or repository state.
INSPECTION_TARGETS = frozenset(
    {
        "list",
        "show",
        "show-avail",
        "show-build-deps",
        "show-check-deps",
        "show-deps",
        "show-files",
        "show-hostmakedepends",
        "show-local-updates",
        "show-makedepends",
        "show-options",
        "show-repo-updates",
        "show-shlib-provides",
        "show-shlib-requires",
        "show-sys-updates",
        "show-var",
        "consistency-check",
        "sort-dependencies",
        "update-check",
    }
)

# Core backend files/directories that xbps-src needs at runtime.
REQUIRED_BACKEND_COMPONENTS = (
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

PACKAGE_TARGET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")


@dataclass(frozen=True)
class BackendLocation:
    """Validated backend directory and executable."""

    directory: Path
    executable: Path


@dataclass(frozen=True)
class MaterializationResult:
    """Result of a safe template materialization."""

    package: str
    backend_directory: Path
    target: Path
    manifest_path: Path
    files: tuple[str, ...]
    origin: str | None = None
    replaced: bool = False


@dataclass
class BackendManager:
    """Convenience facade for backend validation and materialization."""

    config: Config

    def validate(self) -> BackendLocation:
        return validate_backend(self.config)

    def validate_components(self) -> list[str]:
        return validate_backend_components(self.config)

    def run(self, args: Sequence[str], **kwargs: Any) -> int:
        return run_xbps_src(self.config, args, **kwargs)

    def materialize(self, *args: Any, **kwargs: Any) -> MaterializationResult:
        return materialize_template(self.config, *args, **kwargs)

    # Common aliases used by callers that prefer other verbs.
    prepare = materialize
    stage = materialize
    copy_template = materialize
    install_template = materialize


def validate_backend(config: Config) -> BackendLocation:
    """Return a validated backend location or raise BackendError."""
    if not config.xbps_src.enabled:
        raise BackendError(
            "xbps-src backend is disabled in configuration (xbps_src.enabled = false)"
        )

    backend_dir = config.xbps_src.path
    if backend_dir is None:
        raise BackendError("xbps-src backend path is not configured")
    if not backend_dir.is_dir():
        raise BackendError(f"backend directory does not exist: {backend_dir}")

    command = config.xbps_src.command
    if (
        not isinstance(command, str)
        or not command
        or command in {".", ".."}
        or "/" in command
        or "\\" in command
    ):
        raise BackendError(f"invalid backend command name: {command!r}")

    executable = backend_dir / command
    if not executable.is_file():
        raise BackendError(f"xbps-src command not found in backend: {executable}")
    if not os.access(executable, os.X_OK):
        raise BackendError(f"xbps-src command is not executable: {executable}")

    return BackendLocation(directory=backend_dir, executable=executable)


def _missing_components(location: BackendLocation) -> list[str]:
    missing: list[str] = []
    for relative in REQUIRED_BACKEND_COMPONENTS:
        path = location.directory / relative
        if not path.exists():
            missing.append(relative)
    return missing


def validate_backend_components(
    config_or_location: Config | BackendLocation,
) -> list[str]:
    """Return missing core backend components without changing validation behavior."""
    location = (
        config_or_location
        if isinstance(config_or_location, BackendLocation)
        else validate_backend(config_or_location)
    )
    return _missing_components(location)


def validate_backend_runtime(
    config_or_location: Config | BackendLocation,
) -> list[str]:
    """Alias for component completeness validation."""
    return validate_backend_components(config_or_location)


def audit_backend(config_or_location: Config | BackendLocation) -> dict[str, Any]:
    """Return a small audit report for the backend."""
    location = (
        config_or_location
        if isinstance(config_or_location, BackendLocation)
        else validate_backend(config_or_location)
    )
    missing = _missing_components(location)
    return {
        "directory": str(location.directory),
        "executable": str(location.executable),
        "valid": not missing,
        "missing": missing,
        "required": list(REQUIRED_BACKEND_COMPONENTS),
    }


def check_backend(config: Config) -> tuple[bool, list[str]]:
    """Return whether the backend passes path and component checks."""
    try:
        location = validate_backend(config)
    except BackendError as exc:
        return False, [str(exc)]
    missing = _missing_components(location)
    return not missing, missing


def validate_xbps_args(args: Sequence[str]) -> tuple[str, ...]:
    """Validate forwarded xbps-src arguments without interpreting shell syntax."""
    if isinstance(args, (str, bytes)):
        raise UsageError("xbps-src arguments must be supplied as an argument list")

    items = tuple(args)
    if not items:
        raise UsageError("xbps-src operation is required after -xs/--xbps-src")

    for item in items:
        if not isinstance(item, str):
            raise UsageError("xbps-src arguments must be strings")
        if item == "":
            raise UsageError("xbps-src arguments must not be empty")
        if "\x00" in item:
            raise UsageError("xbps-src arguments must not contain NUL bytes")

    target = items[0]
    if target.startswith("-"):
        raise UsageError(
            f"first xbps-src argument must be an operation or package, not an option: {target!r}; "
            "place xbps-src options after the operation"
        )
    if target not in SUPPORTED_XBPS_TARGETS:
        if PACKAGE_TARGET_RE.fullmatch(target):
            # Shorthand: `letx -xs <package>` builds the package with xbps-src.
            return ("pkg", *items)
        supported = ", ".join(sorted(SUPPORTED_XBPS_TARGETS))
        raise UsageError(
            f"unsupported xbps-src operation or package '{target}'. "
            f"Supported operations: {supported}"
        )
    if target not in TARGETS_WITHOUT_ARGUMENTS and len(items) < 2:
        raise UsageError(
            f"xbps-src operation '{target}' requires at least one argument"
        )

    return items


def is_build_operation(target: str) -> bool:
    """Return true when an xbps-src operation can run build phases."""
    return target in BUILD_TARGETS


def is_inspection_operation(target: str) -> bool:
    """Return true when an xbps-src operation only inspects state."""
    return target in INSPECTION_TARGETS


def runtime_paths(config: Config) -> tuple[Path, Path]:
    """Return user runtime (hostdir, masterdir) paths under the config directory."""
    config_path = getattr(config, "path", None)
    if config_path is not None:
        base = Path(config_path).expanduser().resolve(strict=False).parent
    else:
        base = Path.home() / ".config" / "letx" / "conf"
    main = getattr(config, "main", None)
    architecture = getattr(main, "architecture", None) or platform.machine()
    return base / "hostdir", base / f"masterdir-{architecture}"


def _binpkg_name(path: Path) -> str | None:
    stem = path.name[:-5] if path.name.endswith(".xbps") else path.name
    if "." in stem:
        stem = stem.rsplit(".", 1)[0]
    helper = shutil.which("xbps-uhelper")
    if helper is not None:
        try:
            result = subprocess.run(
                [helper, "getpkgname", stem],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError:
            result = None
        if result is not None and result.returncode == 0:
            name = result.stdout.strip()
            if name:
                return name
    match = re.match(r"^(.*)-[^-]+_\d+$", stem)
    return match.group(1) if match else None


def find_built_package(config: Config, package_name: str) -> Path | None:
    """Return the newest built .xbps file for package_name under user hostdir."""
    hostdir, _ = runtime_paths(config)
    binpkgs = hostdir / "binpkgs"
    if not binpkgs.is_dir():
        return None
    candidates: list[Path] = []
    for path in binpkgs.rglob(f"{package_name}-*.xbps"):
        if not path.is_file():
            continue
        if _binpkg_name(path) != package_name:
            continue
        candidates.append(path)
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.stat().st_mtime)


def run_xbps_src(
    config: Config,
    args: Sequence[str],
    *,
    runner: Callable[..., Any] | None = None,
    env: dict[str, str] | None = None,
    timeout: float | None = None,
    stdout: Any = None,
    stderr: Any = None,
    text: bool = True,
    capture_output: bool = False,
) -> int:
    """Run xbps-src with an argument list and return its exit code."""
    arguments = validate_xbps_args(args)
    location = validate_backend(config)
    hostdir, masterdir = runtime_paths(config)
    try:
        hostdir.mkdir(parents=True, exist_ok=True)
        masterdir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise BackendError(
            f"failed to create backend runtime directory: {exc}"
        ) from exc

    command = [
        str(location.executable),
        "-m",
        str(masterdir),
        "-H",
        str(hostdir),
        *arguments,
    ]
    run = subprocess.run if runner is None else runner

    kwargs: dict[str, Any] = {
        "cwd": str(location.directory),
        "shell": False,
        "check": False,
    }
    if env is not None:
        kwargs["env"] = env
    if timeout is not None:
        kwargs["timeout"] = timeout
    if stdout is not None:
        kwargs["stdout"] = stdout
    if stderr is not None:
        kwargs["stderr"] = stderr
    if capture_output:
        kwargs["capture_output"] = True
    if text:
        kwargs["text"] = True

    try:
        result = run(command, **kwargs)
    except FileNotFoundError as exc:
        raise BackendError(
            f"backend executable could not be started: {location.executable}"
        ) from exc
    except PermissionError as exc:
        raise BackendError(
            f"backend executable is not executable: {location.executable}"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise BackendError(f"backend operation timed out: {exc}") from exc
    except OSError as exc:
        raise BackendError(f"failed to start backend executable: {exc}") from exc

    returncode = getattr(result, "returncode", None)
    if returncode is None:
        raise BackendError("backend process did not return an exit code")
    if returncode < 0:
        return 128 + abs(returncode)
    return int(returncode)


def manifest_path_for(config: Config) -> Path:
    """Return the default backend ownership manifest path."""
    return config.paths.config_dir / "backend-manifest.json"


def load_manifest(path: str | Path) -> dict[str, Any]:
    """Load a backend ownership manifest, returning an empty manifest on absence."""
    manifest_path = Path(path).expanduser()
    if not manifest_path.is_file():
        return {"schema_version": 1, "managed": {}}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BackendError(f"invalid backend manifest: {manifest_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise BackendError(f"invalid backend manifest: {manifest_path}")
    data.setdefault("schema_version", 1)
    if not isinstance(data.get("managed", {}), dict):
        raise BackendError(f"invalid backend manifest: {manifest_path}")
    data.setdefault("managed", {})
    return data


def save_manifest(path: str | Path, manifest: dict[str, Any]) -> None:
    """Atomically write a backend ownership manifest."""
    manifest_path = Path(path).expanduser()
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = manifest_path.with_suffix(manifest_path.suffix + ".tmp")
    try:
        temp_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(temp_path, manifest_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def read_manifest(path: str | Path) -> dict[str, Any]:
    """Alias for load_manifest."""
    return load_manifest(path)


def write_manifest(path: str | Path, manifest: dict[str, Any]) -> None:
    """Alias for save_manifest."""
    save_manifest(path, manifest)


def _validate_package_name(name: str) -> str:
    if not isinstance(name, str) or not name or not name.strip():
        raise BackendError("package name must not be empty")
    if (
        name in {".", ".."}
        or "/" in name
        or "\\" in name
        or "\x00" in name
        or any(ch.isspace() for ch in name)
    ):
        raise BackendError(f"invalid package name '{name}'")
    return name


def _validate_source_tree(source: Path) -> None:
    resolved_source = source.resolve()
    for root, dirs, files in os.walk(source, followlinks=False):
        for entry_name in [*dirs, *files]:
            entry = Path(root) / entry_name
            if entry.is_symlink():
                target = entry.resolve(strict=False)
                if not target.is_relative_to(resolved_source):
                    raise BackendError(
                        f"symlink escapes source tree: {entry}"
                    )


def _copy_source_tree(source: Path, destination: Path) -> list[str]:
    _validate_source_tree(source)
    destination.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for item in source.iterdir():
        target = destination / item.name
        if item.is_dir() and not item.is_symlink():
            shutil.copytree(
                item,
                target,
                symlinks=True,
                copy_function=shutil.copy2,
                dirs_exist_ok=False,
            )
        else:
            shutil.copy2(item, target, follow_symlinks=False)
        if target.is_dir() and not target.is_symlink():
            for path in target.rglob("*"):
                if path.is_file() or path.is_symlink():
                    copied.append(str(path.relative_to(destination)))
        else:
            copied.append(item.name)
    if not copied:
        copied.append(".")
    return sorted(set(copied))


def _normalize_materialize_args(
    args: tuple[Any, ...], kwargs: dict[str, Any]
) -> tuple[Config, str, Path, dict[str, Any]]:
    config = kwargs.pop("config", None)
    package_name = (
        kwargs.pop("package_name", None)
        or kwargs.pop("package", None)
        or kwargs.pop("name", None)
        or kwargs.pop("pkgname", None)
    )
    source_dir = (
        kwargs.pop("source_dir", None)
        or kwargs.pop("source", None)
        or kwargs.pop("src_dir", None)
        or kwargs.pop("template_dir", None)
        or kwargs.pop("path", None)
    )
    origin = kwargs.pop("origin", None)
    overwrite = kwargs.pop("overwrite", None)
    if overwrite is None:
        overwrite = kwargs.pop("force", False)
    if overwrite is None:
        overwrite = False
    manifest_path = kwargs.pop("manifest_path", None)
    backend_location = kwargs.pop("backend_location", None)
    backend_dir = kwargs.pop("backend_dir", None)

    for arg in args:
        if isinstance(arg, Config):
            config = arg
        elif isinstance(arg, BackendLocation):
            backend_location = arg
        elif isinstance(arg, (str, os.PathLike)):
            candidate = Path(arg)
            if package_name is None and not candidate.exists():
                package_name = str(arg)
            elif source_dir is None:
                source_dir = candidate
            elif package_name is None:
                package_name = str(arg)
            else:
                if source_dir is None:
                    source_dir = candidate
        else:
            # Unknown positional; ignore.
            pass

    if config is None:
        raise BackendError("configuration is required for template materialization")
    if package_name is None:
        raise BackendError("package name is required for template materialization")
    if source_dir is None:
        raise BackendError("source directory is required for template materialization")

    package_name = _validate_package_name(package_name)
    source_path = Path(source_dir).expanduser()
    if not source_path.is_dir():
        raise BackendError(f"source directory does not exist: {source_path}")

    extra = {
        "origin": origin,
        "overwrite": bool(overwrite),
        "manifest_path": manifest_path,
        "backend_location": backend_location,
        "backend_dir": backend_dir,
    }
    extra.update(kwargs)
    return config, package_name, source_path, extra


def materialize_template(*args: Any, **kwargs: Any) -> MaterializationResult:
    """Safely materialize a source template into the backend srcpkgs tree."""
    config, package_name, source_dir, extra = _normalize_materialize_args(args, kwargs)
    origin = extra.get("origin")
    overwrite = bool(extra.get("overwrite", False))
    manifest_path = extra.get("manifest_path")
    backend_location = extra.get("backend_location")
    backend_dir_override = extra.get("backend_dir")

    location = (
        backend_location
        if isinstance(backend_location, BackendLocation)
        else validate_backend(config)
    )
    if backend_dir_override is not None:
        location = BackendLocation(
            directory=Path(backend_dir_override).expanduser(),
            executable=location.executable,
        )

    backend_dir = location.directory
    srcpkgs_dir = backend_dir / "srcpkgs"
    srcpkgs_dir.mkdir(parents=True, exist_ok=True)
    target = srcpkgs_dir / package_name

    if manifest_path is None:
        manifest_path = manifest_path_for(config)
    manifest_path = Path(manifest_path).expanduser()
    manifest = load_manifest(manifest_path)
    managed_entries = manifest.setdefault("managed", {})
    managed = package_name in managed_entries

    if target.exists() and not managed and not overwrite:
        raise BackendError(
            f"template already exists and is not managed by Let-X: {target}"
        )

    replaced = target.exists()
    stage = Path(
        tempfile.mkdtemp(prefix=f".{package_name}.stage.", dir=str(srcpkgs_dir))
    )
    backup: Path | None = None
    try:
        copied = _copy_source_tree(source_dir, stage)

        template_candidates = [stage / "template", stage / ".template"]
        if not any(candidate.is_file() for candidate in template_candidates):
            raise BackendError(
                f"source template is missing a template file: {source_dir}"
            )

        if target.exists():
            backup = srcpkgs_dir / f".{package_name}.backup"
            if backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
            target.rename(backup)

        stage.rename(target)
        stage = None  # ownership moved

        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
            backup = None

        managed_entries[package_name] = {
            "package": package_name,
            "origin": origin,
            "source": str(source_dir),
            "files": copied,
            "managed": True,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if "created_at" not in managed_entries[package_name]:
            managed_entries[package_name]["created_at"] = managed_entries[
                package_name
            ]["updated_at"]
        save_manifest(manifest_path, manifest)

        return MaterializationResult(
            package=package_name,
            backend_directory=backend_dir,
            target=target,
            manifest_path=manifest_path,
            files=tuple(copied),
            origin=origin,
            replaced=replaced,
        )
    except Exception as exc:
        # Roll back: restore backup if target move failed.
        if backup is not None and not target.exists():
            try:
                backup.rename(target)
            except OSError:
                pass
        if backup is not None and target.exists():
            shutil.rmtree(backup, ignore_errors=True)
        if stage is not None and stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
        if isinstance(exc, BackendError):
            raise
        raise BackendError(f"failed to materialize template '{package_name}': {exc}") from exc
    finally:
        if stage is not None and Path(stage).exists():
            shutil.rmtree(stage, ignore_errors=True)


def remove_materialized_template(
    config: Config,
    package_name: str,
    *,
    manifest_path: str | Path | None = None,
) -> bool:
    """Remove a template only when Let-X owns it according to the manifest."""
    _validate_package_name(package_name)
    if manifest_path is None:
        manifest_path = manifest_path_for(config)
    manifest_path = Path(manifest_path).expanduser()
    manifest = load_manifest(manifest_path)
    managed_entries = manifest.get("managed", {})
    if package_name not in managed_entries:
        return False

    location = validate_backend(config)
    target = location.directory / "srcpkgs" / package_name
    if target.exists():
        shutil.rmtree(target)
    del managed_entries[package_name]
    save_manifest(manifest_path, manifest)
    return True


# Backwards/alternative names.
prepare_template = materialize_template
stage_template = materialize_template
install_template = materialize_template
copy_template_to_backend = materialize_template
materialize_package = materialize_template
materialize_source_template = materialize_template

# Enhanced subprocess aliases expected by some callers.
def run_backend(config: Config, args: Sequence[str], **kwargs: Any) -> int:
    return run_xbps_src(config, args, **kwargs)


def execute_backend(config: Config, args: Sequence[str], **kwargs: Any) -> int:
    return run_xbps_src(config, args, **kwargs)


__all__ = [
    "BUILD_TARGETS",
    "BackendLocation",
    "BackendManager",
    "INSPECTION_TARGETS",
    "MaterializationResult",
    "PACKAGE_TARGET_RE",
    "REQUIRED_BACKEND_COMPONENTS",
    "SUPPORTED_XBPS_TARGETS",
    "TARGETS_WITHOUT_ARGUMENTS",
    "audit_backend",
    "check_backend",
    "copy_template_to_backend",
    "execute_backend",
    "find_built_package",
    "install_template",
    "is_build_operation",
    "is_inspection_operation",
    "load_manifest",
    "manifest_path_for",
    "materialize_package",
    "materialize_source_template",
    "materialize_template",
    "prepare_template",
    "read_manifest",
    "remove_materialized_template",
    "run_backend",
    "run_xbps_src",
    "runtime_paths",
    "save_manifest",
    "stage_template",
    "validate_backend",
    "validate_backend_components",
    "validate_backend_runtime",
    "validate_xbps_args",
    "write_manifest",
]
