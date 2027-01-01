#!/usr/bin/env python3
"""TOML configuration loader, validation, defaults, and migration for Let-X."""
from __future__ import annotations

import os
import re
import shutil
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from letx import __version__
from letx.src.backend_store import (
    SYSTEM_BACKEND_DIRS,
    ensure_user_backend,
    has_backend_executable,
)

SCHEMA_VERSION = 1
AUTO_DETECT = "AUTO-DETECT"

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_JSON_FILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.json$")
_RESOLVER_PRIORITY = ("void_repo", "vur", "external")
_RESOLVER_DEPENDENCIES = (
    "depends",
    "makedepends",
    "hostmakedepends",
    "checkdepends",
)

DEFAULT_CONFIG_TEMPLATE = """# Let-X configuration (TOML, schema version 1)
[main]
schema_version = 1
name = "Let-X"
version = "@VERSION@"
architecture = "x86_64"

[paths]
config_dir = "~/.config/letx"
database_dir = "~/.config/letx/conf/db"
cache_dir = "~/.cache/letx"
template_dir = "~/.config/letx"
external_dir = "~/.config/letx/add-pkgs"

[vur]
enabled = true
base_url = "https://raw.githubusercontent.com/T4n-Labs/vur/main"
api_url = "https://api.github.com/repos/T4n-Labs/vur/contents"
json_files = ["packages.json", "search.json", "index.json", "categories.json"]

[void_repo]
enabled = true
url = "https://repo-default.voidlinux.org"

[xbps_src]
enabled = true
path = "AUTO-DETECT"
command = "xbps-src"

[categories]
enabled = ["core", "extra", "multilib"]

[[external.repositories]]
name = "osowoso"
url = "https://github.com/oSoWoSo/oco"
enabled = true
priority = 1

[resolver]
enabled = true
priority = ["void_repo", "vur", "external"]
dependencies = ["depends", "makedepends", "hostmakedepends", "checkdepends"]
"""


class ConfigError(ValueError):
    """Configuration error with a field name and a recovery hint."""

    def __init__(self, field: str, message: str, solution: str):
        self.field = field
        self.message = message
        self.solution = solution
        super().__init__(f"{field}: {message}. {solution}")


@dataclass(frozen=True)
class MainConfig:
    schema_version: int
    name: str
    version: str
    architecture: str


@dataclass(frozen=True)
class PathsConfig:
    config_dir: Path
    database_dir: Path
    cache_dir: Path
    template_dir: Path
    external_dir: Path


@dataclass(frozen=True)
class VurConfig:
    enabled: bool
    base_url: str
    api_url: str
    json_files: tuple[str, ...]


@dataclass(frozen=True)
class VoidRepoConfig:
    enabled: bool
    url: str


@dataclass(frozen=True)
class XbpsSrcConfig:
    enabled: bool
    path: Path | None
    command: str


@dataclass(frozen=True)
class ExternalRepositoryConfig:
    name: str
    url: str
    enabled: bool
    priority: int


@dataclass(frozen=True)
class ResolverConfig:
    enabled: bool
    priority: tuple[str, ...]
    dependencies: tuple[str, ...]


@dataclass(frozen=True)
class Config:
    path: Path
    main: MainConfig
    paths: PathsConfig
    vur: VurConfig
    void_repo: VoidRepoConfig
    xbps_src: XbpsSrcConfig
    categories: tuple[str, ...]
    external_repositories: tuple[ExternalRepositoryConfig, ...]
    resolver: ResolverConfig


def default_config_path() -> Path:
    """Return the default user configuration path."""
    return Path.home() / ".config" / "letx" / "conf" / "letx.conf"


def legacy_config_path() -> Path:
    """Return the old default configuration path kept for migration."""
    return Path.home() / ".config" / "letx" / "letx.conf"


def default_config_toml() -> str:
    """Return the complete default configuration as TOML text."""
    return DEFAULT_CONFIG_TEMPLATE.replace("@VERSION@", __version__)


def _default_data() -> dict[str, Any]:
    return {
        "main": {
            "schema_version": SCHEMA_VERSION,
            "name": "Let-X",
            "version": __version__,
            "architecture": "x86_64",
        },
        "paths": {
            "config_dir": "~/.config/letx",
            "database_dir": "~/.config/letx/conf/db",
            "cache_dir": "~/.cache/letx",
            "template_dir": "~/.config/letx",
            "external_dir": "~/.config/letx/add-pkgs",
        },
        "vur": {
            "enabled": True,
            "base_url": "https://raw.githubusercontent.com/T4n-Labs/vur/main",
            "api_url": "https://api.github.com/repos/T4n-Labs/vur/contents",
            "json_files": [
                "packages.json",
                "search.json",
                "index.json",
                "categories.json",
            ],
        },
        "void_repo": {
            "enabled": True,
            "url": "https://repo-default.voidlinux.org",
        },
        "xbps_src": {
            "enabled": True,
            "path": AUTO_DETECT,
            "command": "xbps-src",
        },
        "categories": {
            "enabled": ["core", "extra", "multilib"],
        },
        "external": {
            "repositories": [
                {
                    "name": "osowoso",
                    "url": "https://github.com/oSoWoSo/oco",
                    "enabled": True,
                    "priority": 1,
                },
            ],
        },
        "resolver": {
            "enabled": True,
            "priority": list(_RESOLVER_PRIORITY),
            "dependencies": list(_RESOLVER_DEPENDENCIES),
        },
    }


def _resolve_config_path(path: str | Path | None) -> Path:
    config_path = default_config_path() if path is None else Path(path).expanduser()
    if not config_path.is_absolute():
        config_path = Path.cwd() / config_path
    return config_path.resolve(strict=False)


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(temp_path, path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def write_default_config(
    path: str | Path | None = None, *, overwrite: bool = False
) -> Path:
    """Write the default configuration.

    When overwrite is false, an existing file is never changed.
    """
    config_path = _resolve_config_path(path)
    content = default_config_toml()
    if overwrite:
        try:
            _atomic_write(config_path, content)
        except OSError as exc:
            raise ConfigError(
                str(config_path),
                f"failed to write configuration: {exc.strerror or exc}",
                "check the parent directory permissions and disk space",
            ) from exc
        return config_path

    config_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(
            config_path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
    except FileExistsError as exc:
        raise ConfigError(
            str(config_path),
            "configuration file already exists",
            "use overwrite=True only with explicit user approval, or edit the file",
        ) from exc
    except OSError as exc:
        raise ConfigError(
            str(config_path),
            f"failed to create configuration: {exc.strerror or exc}",
            "check the parent directory permissions and disk space",
        ) from exc
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)
    return config_path


def migrate_legacy_config(path: str | Path | None = None) -> Path | None:
    """Move the old ~/.config/letx/letx.conf to the new conf directory.

    Existing files at the new path are never changed.
    """
    config_path = _resolve_config_path(path)
    default_path = default_config_path().resolve(strict=False)
    if config_path != default_path or config_path.exists():
        return None
    legacy = legacy_config_path().resolve(strict=False)
    if legacy == config_path or not legacy.is_file():
        return None
    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(legacy), str(config_path))
    except OSError as exc:
        raise ConfigError(
            str(config_path),
            f"failed to move legacy configuration {legacy}: {exc.strerror or exc}",
            f"move the file manually to {config_path}",
        ) from exc
    return config_path


def ensure_config(path: str | Path | None = None) -> Config:
    """Create a default config if missing, then load it without overwriting."""
    config_path = _resolve_config_path(path)
    migrate_legacy_config(config_path)
    if not config_path.exists():
        try:
            write_default_config(config_path, overwrite=False)
        except ConfigError:
            if not config_path.exists():
                raise
    return load_config(config_path)


def load_config(path: str | Path | None = None) -> Config:
    """Load and validate TOML configuration.

    A missing file uses internal defaults. Corrupt or invalid files raise
    ConfigError and are never overwritten.
    """
    config_path = _resolve_config_path(path)
    migrate_legacy_config(config_path)
    if not config_path.exists():
        data = _default_data()
    else:
        if not config_path.is_file():
            raise ConfigError(
                str(config_path),
                "configuration path is not a file",
                "set the configuration path to a readable TOML file",
            )
        try:
            text = config_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigError(
                str(config_path),
                f"cannot read configuration: {exc.strerror or exc}",
                "check file permissions and path",
            ) from exc
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(
                str(config_path),
                f"invalid TOML: {exc}",
                "fix the TOML syntax or restore a valid backup",
            ) from exc

    if not isinstance(data, dict):
        raise ConfigError(
            str(config_path),
            "configuration root must be a TOML table",
            "define configuration keys in [section] tables",
        )
    return _build_config(data, config_path)


def _check_unknown(mapping: dict[str, Any], allowed: set[str], prefix: str) -> None:
    for key in mapping:
        if key not in allowed:
            field = f"{prefix}.{key}" if prefix else key
            raise ConfigError(
                field,
                "unknown configuration field",
                f"remove it or use a supported field for schema version {SCHEMA_VERSION}",
            )


def _table(
    data: dict[str, Any],
    name: str,
    defaults: dict[str, Any],
) -> dict[str, Any]:
    value = data.get(name, defaults)
    if not isinstance(value, dict):
        raise ConfigError(
            name,
            "must be a TOML table",
            f"define [{name}] as a table",
        )
    _check_unknown(value, set(defaults), name)
    return value


def _expect_bool(section: dict[str, Any], key: str, default: bool, prefix: str) -> bool:
    value = section.get(key, default)
    if type(value) is not bool:
        raise ConfigError(
            f"{prefix}.{key}",
            "must be a boolean (true or false)",
            f"set {prefix}.{key} to true or false",
        )
    return value


def _expect_str(
    section: dict[str, Any],
    key: str,
    default: str,
    prefix: str,
) -> str:
    value = section.get(key, default)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(
            f"{prefix}.{key}",
            "must be a non-empty string",
            f"set {prefix}.{key} to a non-empty string",
        )
    return value


def _expect_int(
    section: dict[str, Any],
    key: str,
    default: int,
    prefix: str,
) -> int:
    value = section.get(key, default)
    if type(value) is not int:
        raise ConfigError(
            f"{prefix}.{key}",
            "must be an integer",
            f"set {prefix}.{key} to an integer",
        )
    return value


def _expect_list(
    section: dict[str, Any],
    key: str,
    default: list[str],
    prefix: str,
) -> list[str]:
    value = section.get(key, default)
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ConfigError(
            f"{prefix}.{key}",
            "must be a list of strings",
            f"set {prefix}.{key} to a list of strings",
        )
    if any(not item.strip() for item in value):
        raise ConfigError(
            f"{prefix}.{key}",
            "list items must be non-empty strings",
            f"remove empty values from {prefix}.{key}",
        )
    if len(set(value)) != len(value):
        raise ConfigError(
            f"{prefix}.{key}",
            "contains duplicate values",
            f"remove duplicate values from {prefix}.{key}",
        )
    return value


def _expect_url(section: dict[str, Any], key: str, default: str, prefix: str) -> str:
    value = _expect_str(section, key, default, prefix)
    field = f"{prefix}.{key}"
    if any(char.isspace() for char in value):
        raise ConfigError(
            field,
            "URL must not contain whitespace",
            f"set {field} to a valid http:// or https:// URL",
        )
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ConfigError(
            field,
            "must be a valid http:// or https:// URL",
            f"set {field} to a URL with http/https scheme and a host",
        )
    if parsed.username or parsed.password:
        raise ConfigError(
            field,
            "URL must not contain embedded credentials",
            "remove credentials; do not store secrets in plaintext configuration",
        )
    return value.rstrip("/")


def _resolve_path_value(value: str, base_dir: Path, field: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(
            field,
            "must be a non-empty path string",
            f"set {field} to an absolute path or a path relative to the configuration file",
        )
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = base_dir / path
    resolved = path.resolve(strict=False)
    if resolved.exists() and not resolved.is_dir():
        raise ConfigError(
            field,
            f"path is not a directory: {resolved}",
            f"set {field} to a directory path",
        )
    return resolved


def _local_backend_candidates() -> list[Path]:
    return [
        Path(__file__).resolve().parents[1] / "backend",
        Path.cwd() / "letx" / "backend",
    ]


def _detect_backend() -> Path | None:
    seen: set[Path] = set()
    for candidate in _local_backend_candidates():
        resolved = candidate.resolve(strict=False)
        if resolved in seen:
            continue
        seen.add(resolved)
        if has_backend_executable(resolved):
            return resolved

    for candidate in SYSTEM_BACKEND_DIRS:
        resolved = candidate.resolve(strict=False)
        if resolved in seen:
            continue
        seen.add(resolved)
        if has_backend_executable(resolved):
            try:
                return ensure_user_backend(resolved)
            except OSError as exc:
                raise ConfigError(
                    "xbps_src.path",
                    f"failed to prepare user backend workspace from {resolved}: {exc}",
                    "check permissions on ~/.local/share/letx/backend",
                ) from exc
    return None


def _build_config(data: dict[str, Any], config_path: Path) -> Config:
    defaults = _default_data()
    _check_unknown(
        data,
        {
            "main",
            "paths",
            "vur",
            "void_repo",
            "xbps_src",
            "categories",
            "external",
            "resolver",
        },
        "",
    )
    base_dir = config_path.parent

    main_t = _table(data, "main", defaults["main"])
    schema_version = _expect_int(
        main_t, "schema_version", SCHEMA_VERSION, "main"
    )
    if schema_version != SCHEMA_VERSION:
        raise ConfigError(
            "main.schema_version",
            f"unsupported schema version {schema_version}; this Let-X supports {SCHEMA_VERSION}",
            f"use schema_version = {SCHEMA_VERSION} or upgrade Let-X",
        )
    main = MainConfig(
        schema_version=schema_version,
        name=_expect_str(main_t, "name", defaults["main"]["name"], "main"),
        version=_expect_str(main_t, "version", defaults["main"]["version"], "main"),
        architecture=_expect_str(
            main_t, "architecture", defaults["main"]["architecture"], "main"
        ),
    )

    paths_t = _table(data, "paths", defaults["paths"])
    paths = PathsConfig(
        config_dir=_resolve_path_value(
            _expect_str(paths_t, "config_dir", defaults["paths"]["config_dir"], "paths"),
            base_dir,
            "paths.config_dir",
        ),
        database_dir=_resolve_path_value(
            _expect_str(
                paths_t, "database_dir", defaults["paths"]["database_dir"], "paths"
            ),
            base_dir,
            "paths.database_dir",
        ),
        cache_dir=_resolve_path_value(
            _expect_str(paths_t, "cache_dir", defaults["paths"]["cache_dir"], "paths"),
            base_dir,
            "paths.cache_dir",
        ),
        template_dir=_resolve_path_value(
            _expect_str(
                paths_t, "template_dir", defaults["paths"]["template_dir"], "paths"
            ),
            base_dir,
            "paths.template_dir",
        ),
        external_dir=_resolve_path_value(
            _expect_str(
                paths_t, "external_dir", defaults["paths"]["external_dir"], "paths"
            ),
            base_dir,
            "paths.external_dir",
        ),
    )

    vur_t = _table(data, "vur", defaults["vur"])
    vur_enabled = _expect_bool(vur_t, "enabled", defaults["vur"]["enabled"], "vur")
    json_files = _expect_list(
        vur_t, "json_files", defaults["vur"]["json_files"], "vur"
    )
    for filename in json_files:
        if not _JSON_FILE_RE.fullmatch(filename):
            raise ConfigError(
                "vur.json_files",
                f"invalid JSON file name '{filename}'",
                "use plain .json file names without path separators",
            )
    if "packages.json" not in json_files:
        raise ConfigError(
            "vur.json_files",
            "packages.json is required for package lookup and search",
            "include packages.json in vur.json_files",
        )
    vur = VurConfig(
        enabled=vur_enabled,
        base_url=_expect_url(
            vur_t, "base_url", defaults["vur"]["base_url"], "vur"
        ),
        api_url=_expect_url(vur_t, "api_url", defaults["vur"]["api_url"], "vur"),
        json_files=tuple(json_files),
    )

    void_t = _table(data, "void_repo", defaults["void_repo"])
    void_repo = VoidRepoConfig(
        enabled=_expect_bool(
            void_t, "enabled", defaults["void_repo"]["enabled"], "void_repo"
        ),
        url=_expect_url(void_t, "url", defaults["void_repo"]["url"], "void_repo"),
    )

    xbps_t = _table(data, "xbps_src", defaults["xbps_src"])
    xbps_enabled = _expect_bool(
        xbps_t, "enabled", defaults["xbps_src"]["enabled"], "xbps_src"
    )
    xbps_raw_path = _expect_str(
        xbps_t, "path", defaults["xbps_src"]["path"], "xbps_src"
    )
    xbps_command = _expect_str(
        xbps_t, "command", defaults["xbps_src"]["command"], "xbps_src"
    )
    if not _SAFE_NAME_RE.fullmatch(xbps_command):
        raise ConfigError(
            "xbps_src.command",
            "must be a plain command name without path separators",
            "set xbps_src.command to a file name inside the backend directory",
        )
    if xbps_raw_path == AUTO_DETECT:
        xbps_path = _detect_backend()
        if xbps_path is None:
            if xbps_enabled:
                raise ConfigError(
                    "xbps_src.path",
                    "AUTO-DETECT could not find a backend containing xbps-src",
                    "set xbps_src.path to the backend directory or set xbps_src.enabled = false",
                )
        elif xbps_enabled:
            executable = xbps_path / xbps_command
            if not executable.is_file():
                raise ConfigError(
                    "xbps_src.command",
                    f"command not found in backend: {executable}",
                    "set xbps_src.command to an executable inside the backend directory",
                )
            if not os.access(executable, os.X_OK):
                raise ConfigError(
                    "xbps_src.command",
                    f"command is not executable: {executable}",
                    "make the command executable or choose another backend command",
                )
    else:
        xbps_path = _resolve_path_value(
            xbps_raw_path, base_dir, "xbps_src.path"
        )
        if not xbps_path.is_dir():
            raise ConfigError(
                "xbps_src.path",
                f"backend directory does not exist: {xbps_path}",
                "set xbps_src.path to the actual backend directory",
            )
        if xbps_enabled:
            executable = xbps_path / xbps_command
            if not executable.is_file():
                raise ConfigError(
                    "xbps_src.command",
                    f"command not found in backend: {executable}",
                    "set xbps_src.command to an executable inside the backend directory",
                )
            if not os.access(executable, os.X_OK):
                raise ConfigError(
                    "xbps_src.command",
                    f"command is not executable: {executable}",
                    "make the command executable or choose another backend command",
                )
    xbps_src = XbpsSrcConfig(
        enabled=xbps_enabled,
        path=xbps_path,
        command=xbps_command,
    )

    categories_t = _table(data, "categories", defaults["categories"])
    categories = _expect_list(
        categories_t, "enabled", defaults["categories"]["enabled"], "categories"
    )
    for category in categories:
        if not _SAFE_NAME_RE.fullmatch(category):
            raise ConfigError(
                "categories.enabled",
                f"invalid category name '{category}'",
                "use category names without path separators",
            )

    external_t = data.get("external", defaults["external"])
    if not isinstance(external_t, dict):
        raise ConfigError(
            "external",
            "must be a TOML table",
            "use [[external.repositories]] entries",
        )
    _check_unknown(external_t, {"repositories"}, "external")
    repositories_raw = external_t.get(
        "repositories", defaults["external"]["repositories"]
    )
    if not isinstance(repositories_raw, list):
        raise ConfigError(
            "external.repositories",
            "must be an array of tables",
            "define repositories with [[external.repositories]]",
        )
    repositories: list[ExternalRepositoryConfig] = []
    names: set[str] = set()
    priorities: set[int] = set()
    for index, item in enumerate(repositories_raw):
        prefix = f"external.repositories[{index}]"
        if not isinstance(item, dict):
            raise ConfigError(
                prefix,
                "each repository must be a table",
                "define each repository with [[external.repositories]]",
            )
        _check_unknown(item, {"name", "url", "enabled", "priority"}, prefix)
        for required in ("name", "url", "enabled", "priority"):
            if required not in item:
                raise ConfigError(
                    f"{prefix}.{required}",
                    "missing required field",
                    f"add {required} to [[external.repositories]]",
                )
        name = _expect_str(item, "name", "", prefix)
        if not _SAFE_NAME_RE.fullmatch(name):
            raise ConfigError(
                f"{prefix}.name",
                "must contain only letters, digits, '.', '_' or '-'",
                f"set {prefix}.name to a safe repository name",
            )
        if name in names:
            raise ConfigError(
                f"{prefix}.name",
                f"duplicate repository name '{name}'",
                "use a unique name for each repository",
            )
        names.add(name)
        url = _expect_url(item, "url", "", prefix)
        enabled = _expect_bool(item, "enabled", True, prefix)
        priority = _expect_int(item, "priority", 0, prefix)
        if priority < 1:
            raise ConfigError(
                f"{prefix}.priority",
                "must be an integer greater than or equal to 1",
                f"set {prefix}.priority to a positive integer",
            )
        if priority in priorities:
            raise ConfigError(
                f"{prefix}.priority",
                f"duplicate repository priority {priority}",
                "use a unique priority for each external repository",
            )
        priorities.add(priority)
        repositories.append(
            ExternalRepositoryConfig(
                name=name, url=url, enabled=enabled, priority=priority
            )
        )

    resolver_t = _table(data, "resolver", defaults["resolver"])
    resolver_enabled = _expect_bool(
        resolver_t, "enabled", defaults["resolver"]["enabled"], "resolver"
    )
    resolver_priority = _expect_list(
        resolver_t, "priority", defaults["resolver"]["priority"], "resolver"
    )
    for source in resolver_priority:
        if source not in _RESOLVER_PRIORITY:
            raise ConfigError(
                "resolver.priority",
                f"invalid source '{source}'",
                f"use only: {', '.join(_RESOLVER_PRIORITY)}",
            )
    resolver_dependencies = _expect_list(
        resolver_t,
        "dependencies",
        defaults["resolver"]["dependencies"],
        "resolver",
    )
    for dependency in resolver_dependencies:
        if dependency not in _RESOLVER_DEPENDENCIES:
            raise ConfigError(
                "resolver.dependencies",
                f"invalid dependency type '{dependency}'",
                f"use only: {', '.join(_RESOLVER_DEPENDENCIES)}",
            )
    if resolver_enabled and not resolver_priority:
        raise ConfigError(
            "resolver.priority",
            "must not be empty when the resolver is enabled",
            "add at least one repository source to resolver.priority",
        )
    if resolver_enabled and not resolver_dependencies:
        raise ConfigError(
            "resolver.dependencies",
            "must not be empty when the resolver is enabled",
            "add at least one dependency type to resolver.dependencies",
        )
    resolver = ResolverConfig(
        enabled=resolver_enabled,
        priority=tuple(resolver_priority),
        dependencies=tuple(resolver_dependencies),
    )

    return Config(
        path=config_path,
        main=main,
        paths=paths,
        vur=vur,
        void_repo=void_repo,
        xbps_src=xbps_src,
        categories=tuple(categories),
        external_repositories=tuple(repositories),
        resolver=resolver,
    )


def parse_external_repository_spec(spec: str) -> tuple[str, str]:
    """Parse 'URL' or 'NAME=URL' into a repository name and GitHub URL."""
    if not isinstance(spec, str) or not spec.strip():
        raise ConfigError(
            "external.repositories",
            "repository must not be empty",
            "use a GitHub URL or NAME=URL",
        )
    raw = spec.strip()
    if "=" in raw:
        name, _, url = raw.partition("=")
        name = name.strip()
        url = url.strip()
    else:
        name = ""
        url = raw
    parsed = urlparse(url)
    if (
        parsed.scheme not in ("http", "https")
        or parsed.hostname not in {"github.com", "www.github.com"}
    ):
        raise ConfigError(
            "external.repositories",
            f"unsupported repository URL '{url}'",
            "use https://github.com/<owner>/<repository> or NAME=URL",
        )
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 2:
        raise ConfigError(
            "external.repositories",
            f"unsupported repository URL '{url}'",
            "use https://github.com/<owner>/<repository>",
        )
    owner, repository = parts
    if repository.endswith(".git"):
        repository = repository[: -len(".git")]
    if not _SAFE_NAME_RE.fullmatch(owner) or not _SAFE_NAME_RE.fullmatch(repository):
        raise ConfigError(
            "external.repositories",
            f"unsupported repository URL '{url}'",
            "use a valid GitHub owner and repository name",
        )
    if not name:
        name = repository.lower()
    if not _SAFE_NAME_RE.fullmatch(name):
        raise ConfigError(
            "external.repositories",
            f"invalid repository name '{name}'",
            "use only letters, digits, '.', '_' or '-'",
        )
    return name, f"https://github.com/{owner}/{repository}"


def append_external_repository(
    name: str,
    url: str,
    *,
    config_path: str | Path | None = None,
    priority: int | None = None,
) -> ExternalRepositoryConfig:
    """Append one external repository to the TOML configuration."""
    path = _resolve_config_path(config_path)
    validated_name, validated_url = parse_external_repository_spec(
        f"{name}={url}"
    )
    if validated_name in {"vur", "void_repo"}:
        raise ConfigError(
            "external.repositories",
            f"repository name '{validated_name}' is reserved",
            "choose another repository name",
        )
    if not path.exists():
        write_default_config(path, overwrite=False)
    config = load_config(path)
    for existing in config.external_repositories:
        if existing.name == validated_name:
            raise ConfigError(
                "external.repositories",
                f"duplicate repository name '{validated_name}'",
                "use a different name or remove the existing repository first",
            )
        if existing.url.rstrip("/") == validated_url.rstrip("/"):
            raise ConfigError(
                "external.repositories",
                f"repository URL already configured for '{existing.name}'",
                "use a different repository URL",
            )
    if priority is None:
        priority = max(
            (existing.priority for existing in config.external_repositories),
            default=0,
        ) + 1
    if type(priority) is not int or priority < 1:
        raise ConfigError(
            "external.repositories",
            "priority must be a positive integer",
            "use a positive integer for priority",
        )
    original_text = path.read_text(encoding="utf-8")
    prefix = original_text
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    if prefix and not prefix.endswith("\n\n"):
        prefix += "\n"
    block = (
        "[[external.repositories]]\n"
        f'name = "{validated_name}"\n'
        f'url = "{validated_url}"\n'
        "enabled = true\n"
        f"priority = {priority}\n"
    )
    try:
        _atomic_write(path, prefix + block)
        load_config(path)
    except Exception:
        _atomic_write(path, original_text)
        raise
    return ExternalRepositoryConfig(
        name=validated_name,
        url=validated_url,
        enabled=True,
        priority=priority,
    )


def migrate_legacy_database(config: Config) -> list[Path]:
    """Copy old ~/.config/letx/db files to the new database directory.

    Existing files in the new directory are never overwritten. The legacy
    directory is preserved.
    """
    legacy_dir = config.paths.config_dir / "db"
    target_dir = config.paths.database_dir
    try:
        same_dir = legacy_dir.resolve(strict=False) == target_dir.resolve(strict=False)
    except OSError:
        same_dir = False
    if same_dir or not legacy_dir.is_dir():
        return []

    names = set(config.vur.json_files)
    try:
        names.update(path.name for path in legacy_dir.glob("*.json"))
    except OSError as exc:
        raise ConfigError(
            "paths.database_dir",
            f"cannot inspect legacy database directory {legacy_dir}: {exc.strerror or exc}",
            "check permissions on the legacy database directory",
        ) from exc

    copied: list[Path] = []
    target_dir.mkdir(parents=True, exist_ok=True)
    for name in sorted(names):
        if Path(name).name != name:
            continue
        source = legacy_dir / name
        destination = target_dir / name
        if source.is_file() and not destination.exists():
            try:
                shutil.copy2(source, destination)
            except OSError as exc:
                raise ConfigError(
                    "paths.database_dir",
                    f"failed to migrate {source.name}: {exc.strerror or exc}",
                    "copy the database manually or fix directory permissions",
                ) from exc
            copied.append(destination)
    return copied


__all__ = [
    "AUTO_DETECT",
    "SCHEMA_VERSION",
    "Config",
    "ConfigError",
    "ExternalRepositoryConfig",
    "MainConfig",
    "PathsConfig",
    "ResolverConfig",
    "VoidRepoConfig",
    "VurConfig",
    "XbpsSrcConfig",
    "default_config_path",
    "default_config_toml",
    "ensure_config",
    "load_config",
    "append_external_repository",
    "legacy_config_path",
    "migrate_legacy_config",
    "migrate_legacy_database",
    "parse_external_repository_spec",
    "write_default_config",
]
