"""Business logic for Let-X commands. Output is rendered by output.py."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from letx.src import backend
from letx.src.config import (
    Config,
    ConfigError,
    append_external_repository,
    load_config,
    parse_external_repository_spec,
)
from letx.src.errors import CommandError, LetxError, UsageError
from letx.src.repositories import (
    KIND_BINARY,
    KIND_SOURCE,
    ORIGIN_EXTERNAL,
    ORIGIN_VUR,
    PackageRecord,
    RepositoryManager,
    SyncReport,
)
from letx.src.utility import parse_template, safe_join, safe_relative_path


@dataclass(frozen=True)
class DownloadedPackage:
    package: dict
    directory: Path
    record: PackageRecord | None = None


@dataclass(frozen=True)
class PackageInfo:
    package: dict
    template: dict
    template_path: Path | None
    downloaded: bool
    record: PackageRecord | None = None
    alternatives: tuple[str, ...] = ()
    binary_available: bool = False


@dataclass(frozen=True)
class RepositoryInfo:
    name: str
    kind: str
    enabled: bool
    priority: int | None
    url: str


def _record_to_package_dict(record: PackageRecord) -> dict:
    metadata = record.metadata
    archs = metadata.get("archs", [])
    if isinstance(archs, str):
        archs = archs.split()
    if not isinstance(archs, list):
        archs = []
    return {
        "name": record.name,
        "version": record.version or "N/A",
        "archs": [str(arch) for arch in archs],
        "description": record.description,
        "maintainer": metadata.get("maintainer", ""),
        "distributor": metadata.get("distributor", ""),
        "homepage": metadata.get("homepage", ""),
        "category": record.category or "",
        "kind": record.kind,
        "origin": record.origin_label,
        "repository": record.repository,
    }


def _local_source_location(
    config: Config, record: PackageRecord
) -> tuple[Path, str]:
    if record.origin == ORIGIN_VUR:
        if not record.path:
            raise CommandError(
                f"Package '{record.name}' has no source path in the database."
            )
        relative_path = safe_relative_path(record.path)
        directory = safe_join(
            config.paths.template_dir, relative_path.as_posix()
        )
        return directory, "template"
    if record.origin == ORIGIN_EXTERNAL:
        relative = f"{record.repository}/{record.name}"
        directory = safe_join(config.paths.external_dir, relative)
        template_name = record.metadata.get("template_file", "template")
        if (
            not isinstance(template_name, str)
            or Path(template_name).name != template_name
            or template_name in {".", ".."}
        ):
            template_name = "template"
        return directory, template_name
    raise CommandError(
        f"Package '{record.name}' from origin '{record.origin}' has no source template."
    )


def _retrieve_record(
    manager: RepositoryManager, config: Config, record: PackageRecord
) -> Path:
    directory, _ = _local_source_location(config, record)
    return manager.retrieve(record, directory)


def sync_database() -> SyncReport:
    """Fetch and atomically cache configured repository metadata."""
    config = load_config()
    manager = RepositoryManager(config)
    return manager.sync()


def _configured_source_repositories(config: Config) -> list[str]:
    names: list[str] = []
    vur = getattr(config, "vur", None)
    if vur is not None and getattr(vur, "enabled", False):
        names.append("vur")
    externals = getattr(config, "external_repositories", ()) or ()
    for repo in sorted(
        externals, key=lambda item: getattr(item, "priority", 0)
    ):
        if getattr(repo, "enabled", False):
            names.append(repo.name)
    return names


def _resolve_repository_selection(config: Config, repository: str) -> str:
    requested = repository.strip()
    if requested.startswith("external:"):
        requested = requested.split(":", 1)[1]
    available = _configured_source_repositories(config)
    if requested in available:
        return requested
    for candidate in available:
        if candidate.casefold() == requested.casefold():
            return candidate
    allowed = ", ".join(available) if available else "none"
    raise UsageError(
        f"unknown or disabled repository '{repository}'. "
        f"Available source repositories: {allowed}."
    )


def update_package(
    pkg_name: str, repository: str | None = None
) -> DownloadedPackage:
    """Download template, files, and patches for one source package."""
    config = load_config()
    manager = RepositoryManager(config)
    selected_repo: str | None = None
    if repository is not None:
        selected_repo = _resolve_repository_selection(config, repository)
        record = manager.find_source(pkg_name, repository=selected_repo)
    else:
        record = manager.find_source(pkg_name)
    if record is None:
        if selected_repo is not None:
            binary = manager.find_binary(pkg_name, repository=selected_repo)
            if binary is not None:
                raise CommandError(
                    f"Package '{pkg_name}' in repository '{selected_repo}' is a "
                    "binary package; no source template is available."
                )
            other = manager.find_source(pkg_name)
            if other is not None:
                raise CommandError(
                    f"Package '{pkg_name}' was not found in repository "
                    f"'{selected_repo}'. It is available in repository "
                    f"'{other.repository}'."
                )
            raise CommandError(
                f"Package '{pkg_name}' not found in repository '{selected_repo}'."
            )
        binary = manager.find_binary(pkg_name)
        if binary is not None:
            raise CommandError(
                f"Package '{pkg_name}' is available as a binary package in the "
                "official Void repository, but no source template was found."
            )
        raise CommandError(
            f"Package '{pkg_name}' not found in configured repositories."
        )

    directory = _retrieve_record(manager, config, record)
    return DownloadedPackage(
        package=_record_to_package_dict(record),
        directory=directory,
        record=record,
    )


def get_package(
    pkg_name: str, repository: str | None = None
) -> DownloadedPackage:
    """Retrieve package template and files (alias of update_package)."""
    return update_package(pkg_name, repository=repository)



def search_packages(query: str) -> list[PackageRecord]:
    """Search cached repository metadata by name, description, or category."""
    config = load_config()
    manager = RepositoryManager(config)
    return manager.search(query)


def list_packages(selector: str | None = None) -> list[PackageRecord]:
    """List all packages or only packages in one configured category."""
    config = load_config()
    manager = RepositoryManager(config)
    if selector is not None and selector != "all":
        if selector not in config.categories:
            allowed = ", ".join(config.categories)
            raise UsageError(
                f"unknown list category '{selector}'. Use one of: {allowed}; "
                "use 'repos' for repositories."
            )
        return manager.list_packages(selector)
    return manager.list_packages(None)


def add_repository(spec: str) -> RepositoryInfo:
    """Validate and add an external GitHub repository to the configuration."""
    config = load_config()
    try:
        name, url = parse_external_repository_spec(spec)
    except ConfigError as exc:
        raise UsageError(str(exc)) from exc
    added = append_external_repository(
        name, url, config_path=config.path
    )
    return RepositoryInfo(
        name=added.name,
        kind="external",
        enabled=added.enabled,
        priority=added.priority,
        url=added.url,
    )


def list_repositories() -> list[RepositoryInfo]:
    """Return configured VUR, official, and external repositories."""
    config = load_config()
    repositories = [
        RepositoryInfo(
            name="vur",
            kind="source",
            enabled=config.vur.enabled,
            priority=None,
            url=config.vur.base_url,
        ),
        RepositoryInfo(
            name="void_repo",
            kind="binary",
            enabled=config.void_repo.enabled,
            priority=None,
            url=config.void_repo.url,
        ),
    ]
    for repo in sorted(config.external_repositories, key=lambda item: item.priority):
        repositories.append(
            RepositoryInfo(
                name=repo.name,
                kind="external",
                enabled=repo.enabled,
                priority=repo.priority,
                url=repo.url,
            )
        )
    return repositories


def get_package_info(pkg_name: str) -> PackageInfo:
    """Return package metadata and parsed template fields, if a template exists."""
    config = load_config()
    manager = RepositoryManager(config)
    matches = manager.exact_matches(pkg_name)
    if not matches:
        raise CommandError(f"Package '{pkg_name}' not found in configured repositories.")

    source = next((record for record in matches if record.kind == KIND_SOURCE), None)
    binary = next((record for record in matches if record.kind == KIND_BINARY), None)

    if source is None:
        assert binary is not None
        metadata = binary.metadata
        run_depends = metadata.get("run_depends", [])
        if isinstance(run_depends, list):
            depends = " ".join(str(entry) for entry in run_depends)
        else:
            depends = "N/A"
        template_data = {
            "revision": "N/A",
            "build_style": "N/A",
            "hostmakedepends": "N/A",
            "makedepends": "N/A",
            "license": metadata.get("license", "N/A") or "N/A",
            "depends": depends or "N/A",
        }
        return PackageInfo(
            package=_record_to_package_dict(binary),
            template=template_data,
            template_path=None,
            downloaded=False,
            record=binary,
            alternatives=binary.alternatives,
            binary_available=True,
        )

    local_dir, template_name = _local_source_location(config, source)
    local_template = local_dir / template_name
    downloaded = False
    if not local_dir.exists() or not local_template.exists():
        _retrieve_record(manager, config, source)
        downloaded = True
    try:
        content = local_template.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CommandError(
            f"Failed to read template at {local_template}: {exc}"
        ) from exc

    return PackageInfo(
        package=_record_to_package_dict(source),
        template=parse_template(content),
        template_path=local_template,
        downloaded=downloaded,
        record=source,
        alternatives=source.alternatives,
        binary_available=binary is not None,
    )


def _ensure_build_template(config: Config, args: Sequence[str]) -> None:
    """Materialize a locally downloaded template before a build operation."""
    if len(args) < 2 or args[0] not in backend.BUILD_TARGETS:
        return
    package_name = args[1]
    if not backend.PACKAGE_TARGET_RE.fullmatch(package_name):
        return
    location = backend.validate_backend(config)
    target = location.directory / "srcpkgs" / package_name
    if (target / "template").is_file() or (target / ".template").is_file():
        return
    try:
        manager = RepositoryManager(config)
        record = manager.find_source(package_name)
        if record is None:
            return
        source_dir, template_name = _local_source_location(config, record)
        if not (source_dir / template_name).is_file():
            return
    except (LetxError, OSError):
        return
    backend.materialize_template(
        config,
        package_name=record.name,
        source_dir=source_dir,
        origin=record.origin_label,
    )


def forward_xbps_src(args: Sequence[str]) -> int:
    """Forward supported arguments to the configured xbps-src backend."""
    config = load_config()
    _ensure_build_template(config, args)
    return backend.run_xbps_src(config, args)


def built_package(args: Sequence[str]) -> Path | None:
    """Return the newest built .xbps file after a successful pkg operation."""
    if len(args) < 2 or args[0] != "pkg":
        return None
    package_name = args[1]
    if not backend.PACKAGE_TARGET_RE.fullmatch(package_name):
        return None
    config = load_config()
    return backend.find_built_package(config, package_name)


def materialize_package(
    pkg_name: str, *, overwrite: bool = False
) -> backend.MaterializationResult:
    """Download a source template and materialize it into the backend."""
    config = load_config()
    manager = RepositoryManager(config)
    record = manager.find_source(pkg_name)
    if record is None:
        binary = manager.find_binary(pkg_name)
        if binary is not None:
            raise CommandError(
                f"Package '{pkg_name}' is available as a binary package in the "
                "official Void repository, but no source template was found."
            )
        raise CommandError(
            f"Package '{pkg_name}' not found in configured repositories."
        )

    source_dir = _retrieve_record(manager, config, record)
    return backend.materialize_template(
        config,
        package_name=record.name,
        source_dir=source_dir,
        origin=record.origin_label,
        overwrite=overwrite,
    )


# Compatibility aliases for Phase 5 callers.
prepare_backend_template = materialize_package
stage_backend_template = materialize_package


def resolve_dependencies(pkg_name: str, **kwargs: Any) -> Any:
    """Resolve and report dependencies for a source package without building it."""
    config = load_config()
    manager = RepositoryManager(config)
    record = manager.find_source(pkg_name)
    if record is None and manager.find_binary(pkg_name) is None:
        raise CommandError(
            f"Package '{pkg_name}' not found in configured repositories."
        )
    root = record.name if record is not None else pkg_name
    from letx.src import resolver

    return resolver.resolve_dependencies(config, root, manager=manager, **kwargs)


def dependency_plan(pkg_name: str, **kwargs: Any) -> Any:
    return resolve_dependencies(pkg_name, **kwargs)
