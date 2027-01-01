"""Repository adapters, normalized metadata, cache storage, and priority search."""

from __future__ import annotations

import io
import json
import plistlib
import re
import shutil
import subprocess
import tarfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

from letx.src.config import Config, ExternalRepositoryConfig
from letx.src.errors import CommandError, HttpStatusError, LetxError
from letx.src.utility import (
    MAX_API_RESPONSE_BYTES,
    MAX_DOWNLOAD_BYTES,
    MAX_TEMPLATE_BYTES,
    atomic_write_many,
    download_github_dir,
    fetch_bytes,
    fetch_url,
    parse_template,
    safe_relative_path,
    validate_http_url,
)

INDEX_SCHEMA_VERSION = 1
KIND_BINARY = "binary"
KIND_SOURCE = "source"
ORIGIN_OFFICIAL = "official"
ORIGIN_VUR = "vur"
ORIGIN_EXTERNAL = "external"
DEFAULT_SOURCE_PRIORITY = ("void_repo", "vur", "external")

PACKAGE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
REPOSITORY_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
OWNER_REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
JSON_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.json$")

MAX_INDEX_BYTES = 64 * 1024 * 1024
MAX_REPODATA_COMPRESSED_BYTES = 64 * 1024 * 1024
MAX_REPODATA_DECOMPRESSED_BYTES = 256 * 1024 * 1024
MAX_PLIST_BYTES = 64 * 1024 * 1024
MAX_PACKAGES = 200_000
EXTERNAL_FETCH_WORKERS = 8


def validate_package_name(value: object) -> str:
    """Validate a package name from external metadata."""
    if not isinstance(value, str) or not PACKAGE_NAME_RE.fullmatch(value):
        raise CommandError(f"Invalid package name '{value}'.")
    return value


def _optional_string(item: dict[str, Any], key: str, context: str) -> str:
    value = item.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise CommandError(
            f"{context}: field '{key}' must be a string."
        )
    return value.strip()


def _optional_string_list(
    item: dict[str, Any], key: str, context: str
) -> list[str] | None:
    if key not in item:
        return None
    value = item[key]
    if value is None:
        return []
    if not isinstance(value, list) or any(
        not isinstance(entry, str) for entry in value
    ):
        raise CommandError(
            f"{context}: field '{key}' must be a list of strings."
        )
    return [entry.strip() for entry in value]


def _normalize_space(value: str) -> str:
    return " ".join(value.split())


def _clean_template_value(value: str) -> str:
    return "" if value == "N/A" else value.strip()


@dataclass(frozen=True)
class RepositoryDescriptor:
    id: str
    name: str
    kind: str
    origin: str
    adapter: str
    url: str
    enabled: bool
    priority: int

    @property
    def display_name(self) -> str:
        if self.origin == ORIGIN_EXTERNAL:
            return f"external:{self.name}"
        return self.name


@dataclass(frozen=True)
class PackageRecord:
    name: str
    kind: str
    origin: str
    repository: str
    priority: int
    version: str | None = None
    description: str = ""
    category: str | None = None
    path: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    alternatives: tuple[str, ...] = ()

    @property
    def origin_label(self) -> str:
        if self.origin == ORIGIN_EXTERNAL:
            return f"external:{self.repository}"
        return self.origin

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "origin": self.origin,
            "repository": self.repository,
            "priority": self.priority,
            "version": self.version,
            "description": self.description,
            "category": self.category,
            "path": self.path,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: object) -> "PackageRecord":
        if not isinstance(data, dict):
            raise CommandError("Invalid package record: expected an object.")
        try:
            name = validate_package_name(data.get("name"))
            kind = data.get("kind")
            origin = data.get("origin")
            repository = data.get("repository")
            priority = data.get("priority")
            version = data.get("version")
            description = data.get("description", "")
            category = data.get("category")
            path = data.get("path")
            metadata = data.get("metadata", {})
        except CommandError as exc:
            raise CommandError(f"Invalid package record: {exc}") from exc

        if kind not in {KIND_BINARY, KIND_SOURCE}:
            raise CommandError("Invalid package record: unknown package kind.")
        if origin not in {ORIGIN_OFFICIAL, ORIGIN_VUR, ORIGIN_EXTERNAL}:
            raise CommandError("Invalid package record: unknown package origin.")
        if not isinstance(repository, str) or not REPOSITORY_NAME_RE.fullmatch(repository):
            raise CommandError("Invalid package record: invalid repository name.")
        if type(priority) is not int or priority < 1:
            raise CommandError("Invalid package record: invalid priority.")
        if version is not None and not isinstance(version, str):
            raise CommandError("Invalid package record: version must be a string or null.")
        if not isinstance(description, str):
            raise CommandError("Invalid package record: description must be a string.")
        if category is not None and not isinstance(category, str):
            raise CommandError("Invalid package record: category must be a string or null.")
        if path is not None and not isinstance(path, str):
            raise CommandError("Invalid package record: path must be a string or null.")
        if path is not None:
            try:
                safe_relative_path(path)
            except CommandError as exc:
                raise CommandError(f"Invalid package record: {exc}") from exc
        if not isinstance(metadata, dict):
            raise CommandError("Invalid package record: metadata must be an object.")
        return cls(
            name=name,
            kind=kind,
            origin=origin,
            repository=repository,
            priority=priority,
            version=version,
            description=description,
            category=category,
            path=path,
            metadata=metadata,
        )


@dataclass(frozen=True)
class RepositorySnapshot:
    packages: tuple[PackageRecord, ...]
    files: dict[str, bytes] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class SyncFailure:
    repository: str
    message: str


@dataclass(frozen=True)
class SyncReport:
    updated: tuple[str, ...]
    failed: tuple[SyncFailure, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class CachedRepository:
    descriptor: RepositoryDescriptor
    packages: tuple[PackageRecord, ...]
    fetched_at: str
    warnings: tuple[str, ...] = ()


class RepositoryAdapter:
    """Common interface for configured package repositories."""

    def __init__(self, descriptor: RepositoryDescriptor):
        self.descriptor = descriptor

    def fetch(self) -> RepositorySnapshot:
        raise NotImplementedError

    def retrieve(self, record: PackageRecord, dest_dir: Path) -> Path:
        raise CommandError(
            f"Repository '{self.descriptor.name}' does not support retrieving source files."
        )


def _decompress_zstd(data: bytes) -> bytes:
    try:
        from compression import zstd  # type: ignore[import-not-found]
    except ImportError:
        zstd = None
    if zstd is not None:
        try:
            return zstd.decompress(data)
        except Exception as exc:
            raise CommandError(
                f"Failed to decompress official repository metadata: {exc}"
            ) from exc

    executable = shutil.which("zstd")
    if not executable:
        raise CommandError(
            "Cannot decompress zstd repository metadata: "
            "use Python 3.14+ or install the zstd command."
        )
    try:
        result = subprocess.run(
            [executable, "-d", "-c"],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            shell=False,
        )
    except OSError as exc:
        raise CommandError(
            f"Failed to run zstd for repository metadata: {exc}"
        ) from exc
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise CommandError(
            f"Failed to decompress official repository metadata: {message or 'zstd error'}"
        )
    return result.stdout


def parse_repodata(data: bytes) -> dict[str, Any]:
    """Parse an XBPS repodata archive and return its package index."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise CommandError("Official repository metadata is empty or invalid.")
    raw = bytes(data)
    if raw.startswith(b"\x28\xb5\x2f\xfd"):
        payload = _decompress_zstd(raw)
        if len(payload) > MAX_REPODATA_DECOMPRESSED_BYTES:
            raise CommandError(
                "Official repository metadata exceeds the decompressed size limit."
            )
        stream = io.BytesIO(payload)
        tar_mode = "r:"
    elif raw.startswith(b"\x1f\x8b"):
        stream = io.BytesIO(raw)
        tar_mode = "r:gz"
    else:
        stream = io.BytesIO(raw)
        tar_mode = "r:"

    try:
        with tarfile.open(fileobj=stream, mode=tar_mode) as archive:
            try:
                member = archive.getmember("index.plist")
            except KeyError as exc:
                raise CommandError(
                    "Official repository metadata has no index.plist."
                ) from exc
            if not member.isfile():
                raise CommandError(
                    "Official repository index.plist is not a regular file."
                )
            if member.size > MAX_PLIST_BYTES:
                raise CommandError(
                    "Official repository index.plist exceeds the size limit."
                )
            handle = archive.extractfile(member)
            if handle is None:
                raise CommandError("Cannot read official repository index.plist.")
            plist_bytes = handle.read(MAX_PLIST_BYTES + 1)
    except tarfile.TarError as exc:
        raise CommandError(
            f"Official repository metadata is not a valid tar archive: {exc}"
        ) from exc
    if len(plist_bytes) > MAX_PLIST_BYTES:
        raise CommandError(
            "Official repository index.plist exceeds the size limit."
        )
    try:
        index = plistlib.loads(plist_bytes)
    except Exception as exc:
        raise CommandError(
            f"Official repository index.plist is invalid: {exc}"
        ) from exc
    if not isinstance(index, dict) or not index:
        raise CommandError(
            "Official repository index is invalid or contains no packages."
        )
    if len(index) > MAX_PACKAGES:
        raise CommandError("Official repository index contains too many packages.")
    return index


class VoidOfficialAdapter(RepositoryAdapter):
    """Adapter for the official Void binary repository (xbps repodata)."""

    def __init__(self, config: Config, descriptor: RepositoryDescriptor):
        super().__init__(descriptor)
        self.config = config

    def repodata_url(self) -> str:
        architecture = self.config.main.architecture
        if not PACKAGE_NAME_RE.fullmatch(architecture):
            raise CommandError(
                f"Invalid architecture '{architecture}' for official repository."
            )
        base = self.config.void_repo.url.rstrip("/")
        return f"{base}/current/{quote(architecture, safe='')}-repodata"

    def fetch(self) -> RepositorySnapshot:
        url = self.repodata_url()
        data = fetch_bytes(url, max_bytes=MAX_REPODATA_COMPRESSED_BYTES)
        index = parse_repodata(data)
        records: list[PackageRecord] = []
        for name, info in index.items():
            records.append(self._record_from_index(name, info))
        return RepositorySnapshot(packages=tuple(records))

    def _record_from_index(self, name: object, info: object) -> PackageRecord:
        try:
            package_name = validate_package_name(name)
        except CommandError as exc:
            raise CommandError(f"Official repository: {exc}") from exc
        if not isinstance(info, dict):
            raise CommandError(
                f"Official repository: metadata for '{package_name}' is not an object."
            )
        context = f"Official repository package '{package_name}'"
        version = info.get("pkgver")
        if version is not None and not isinstance(version, str):
            raise CommandError(f"{context}: pkgver must be a string.")
        description = info.get("short_desc", "")
        if description is None:
            description = ""
        if not isinstance(description, str):
            raise CommandError(f"{context}: short_desc must be a string.")

        metadata: dict[str, Any] = {}
        for key in (
            "architecture",
            "homepage",
            "license",
            "maintainer",
            "sourcepkg",
            "pkgver",
            "filename-sha256",
        ):
            value = info.get(key)
            if value is not None:
                if not isinstance(value, str):
                    raise CommandError(f"{context}: {key} must be a string.")
                metadata[key] = value
        for key in ("run_depends", "provides", "shlib-provides", "shlib-requires"):
            value = info.get(key)
            if value is not None:
                if not isinstance(value, list) or any(
                    not isinstance(entry, str) for entry in value
                ):
                    raise CommandError(
                        f"{context}: {key} must be a list of strings."
                    )
                metadata[key] = value
        for key in ("filename-size", "installed_size"):
            value = info.get(key)
            if value is not None:
                if type(value) is not int or value < 0:
                    raise CommandError(f"{context}: {key} must be a non-negative integer.")
                metadata[key] = value

        return PackageRecord(
            name=package_name,
            kind=KIND_BINARY,
            origin=ORIGIN_OFFICIAL,
            repository=self.descriptor.name,
            priority=self.descriptor.priority,
            version=version,
            description=description.strip(),
            category=None,
            path=None,
            metadata=metadata,
        )

    def retrieve(self, record: PackageRecord, dest_dir: Path) -> Path:
        raise CommandError(
            f"Package '{record.name}' is a binary package in the official Void "
            "repository. Let-X does not download binary packages; use xbps to install it."
        )


class VurAdapter(RepositoryAdapter):
    """Adapter for VUR JSON metadata and GitHub-hosted source templates."""

    def __init__(self, config: Config, descriptor: RepositoryDescriptor):
        super().__init__(descriptor)
        self.config = config

    def _records_from_packages(
        self, packages: object, warnings: list[str] | None = None
    ) -> list[PackageRecord]:
        if not isinstance(packages, list):
            raise CommandError("VUR packages.json must contain a JSON list.")
        records: dict[str, PackageRecord] = {}
        for entry in packages:
            if not isinstance(entry, dict):
                raise CommandError("VUR package metadata entry is not an object.")
            name = validate_package_name(entry.get("name"))
            context = f"VUR package '{name}'"
            path_value = entry.get("path")
            if not isinstance(path_value, str):
                raise CommandError(f"{context}: path must be a string.")
            try:
                relative_path = safe_relative_path(path_value)
            except CommandError as exc:
                raise CommandError(f"{context}: {exc}") from exc

            category = entry.get("category")
            if not isinstance(category, str) or not PACKAGE_NAME_RE.fullmatch(category):
                raise CommandError(f"{context}: category is invalid.")
            if category not in self.config.categories:
                if warnings is not None:
                    warnings.append(
                        f"{name}: skipped because category '{category}' is disabled"
                    )
                continue

            version = _optional_string(entry, "version", context)
            description = _optional_string(entry, "description", context)
            homepage = _optional_string(entry, "homepage", context)
            maintainer = _optional_string(entry, "maintainer", context)
            distributor = _optional_string(entry, "distributor", context)

            metadata: dict[str, Any] = {
                "archs": _optional_string_list(entry, "archs", context) or [],
                "homepage": homepage,
                "maintainer": maintainer,
                "distributor": distributor,
            }
            for key in (
                "depends",
                "makedepends",
                "hostmakedepends",
                "checkdepends",
            ):
                metadata[key] = _optional_string_list(entry, key, context) or []

            if name in records:
                raise CommandError(
                    f"VUR metadata contains duplicate package name '{name}'."
                )
            records[name] = PackageRecord(
                name=name,
                kind=KIND_SOURCE,
                origin=ORIGIN_VUR,
                repository=self.descriptor.name,
                priority=self.descriptor.priority,
                version=version or None,
                description=description,
                category=category,
                path=relative_path.as_posix(),
                metadata=metadata,
            )
        return list(records.values())

    def records_from_legacy(self, packages: object) -> list[PackageRecord]:
        return self._records_from_packages(packages)

    def fetch(self) -> RepositorySnapshot:
        files: dict[str, bytes] = {}
        parsed: dict[str, object] = {}
        base_url = self.config.vur.base_url.rstrip("/")
        for filename in self.config.vur.json_files:
            url = f"{base_url}/{filename}"
            text = fetch_url(url, max_bytes=MAX_DOWNLOAD_BYTES)
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                raise CommandError(
                    f"VUR file '{filename}' is invalid JSON: {exc}"
                ) from exc
            if not isinstance(data, list):
                raise CommandError(
                    f"VUR file '{filename}' is invalid: expected a JSON list."
                )
            files[filename] = text.encode("utf-8")
            parsed[filename] = data

        warnings: list[str] = []
        records = self._records_from_packages(parsed["packages.json"], warnings)
        return RepositorySnapshot(
            packages=tuple(records),
            files=files,
            warnings=tuple(warnings),
        )

    def retrieve(self, record: PackageRecord, dest_dir: Path) -> Path:
        if record.origin != ORIGIN_VUR:
            raise CommandError(
                f"Package '{record.name}' is not from VUR."
            )
        if not record.path:
            raise CommandError(f"VUR package '{record.name}' has no source path.")
        relative_path = safe_relative_path(record.path)
        api_url = (
            f"{self.config.vur.api_url.rstrip('/')}/"
            f"{quote(relative_path.as_posix(), safe='/')}"
        )
        destination = Path(dest_dir)
        download_github_dir(api_url, destination)
        return destination


def parse_github_repository_url(url: str) -> tuple[str, str]:
    """Parse a GitHub repository URL into owner and repository name."""
    validate_http_url(url)
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in {
        "github.com",
        "www.github.com",
    }:
        raise CommandError(
            f"Unsupported external repository URL '{url}': "
            "only GitHub repositories are supported."
        )
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 2:
        raise CommandError(
            f"Unsupported external repository URL '{url}': "
            "use https://github.com/<owner>/<repository>."
        )
    owner, repository = parts
    if repository.endswith(".git"):
        repository = repository[: -len(".git")]
    if not OWNER_REPO_RE.fullmatch(owner) or not OWNER_REPO_RE.fullmatch(repository):
        raise CommandError(
            f"Unsupported external repository URL '{url}': invalid owner or repository name."
        )
    return owner, repository


class ExternalGithubAdapter(RepositoryAdapter):
    """Adapter for GitHub repositories with void-packages style srcpkgs."""

    def __init__(
        self,
        config: Config,
        repository: ExternalRepositoryConfig,
        descriptor: RepositoryDescriptor,
    ):
        super().__init__(descriptor)
        self.config = config
        self.repository = repository

    def _coordinates(self) -> tuple[str, str]:
        return parse_github_repository_url(self.repository.url)

    def _api_repo_url(self) -> str:
        owner, repository = self._coordinates()
        return f"https://api.github.com/repos/{owner}/{repository}"

    def _fetch_json(self, url: str) -> object:
        text = fetch_url(url, max_bytes=MAX_API_RESPONSE_BYTES)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise CommandError(
                f"Invalid JSON response from {url}: {exc}"
            ) from exc

    def _default_branch(self) -> str:
        data = self._fetch_json(self._api_repo_url())
        if not isinstance(data, dict):
            raise CommandError(
                f"External repository '{self.descriptor.name}' has invalid metadata."
            )
        branch = data.get("default_branch")
        if (
            not isinstance(branch, str)
            or not BRANCH_RE.fullmatch(branch)
            or ".." in branch
            or branch.endswith("/")
        ):
            raise CommandError(
                f"External repository '{self.descriptor.name}' has an invalid default branch."
            )
        return branch

    def _template_url(
        self, owner: str, repository: str, branch: str, package: str, filename: str
    ) -> str:
        return (
            f"https://raw.githubusercontent.com/{owner}/{repository}/"
            f"{quote(branch, safe='/')}/srcpkgs/{quote(package, safe='')}/{filename}"
        )

    def _load_template(
        self, owner: str, repository: str, branch: str, package: str
    ) -> tuple[str | None, str | None]:
        for filename in ("template", ".template"):
            url = self._template_url(
                owner, repository, branch, package, filename
            )
            try:
                content = fetch_url(url, max_bytes=MAX_TEMPLATE_BYTES)
            except HttpStatusError as exc:
                if exc.status == 404:
                    continue
                raise
            return filename, content
        return None, None

    def _record_from_template(
        self,
        package_name: str,
        filename: str,
        content: str,
        branch: str,
    ) -> PackageRecord:
        context = f"External repository '{self.descriptor.name}' package '{package_name}'"
        if "\x00" in content:
            raise CommandError(f"{context}: template contains NUL bytes.")
        fields = parse_template(content)
        template_pkgname = _clean_template_value(fields.get("pkgname", "N/A"))
        if not template_pkgname:
            raise CommandError(f"{context}: template has no static pkgname.")
        if not PACKAGE_NAME_RE.fullmatch(template_pkgname):
            raise CommandError(
                f"{context}: template pkgname '{template_pkgname}' is invalid."
            )
        if template_pkgname != package_name:
            raise CommandError(
                f"{context}: template pkgname '{template_pkgname}' does not match directory name."
            )
        version = _clean_template_value(fields.get("version", "N/A"))
        if not version:
            raise CommandError(f"{context}: template has no static version.")
        if any(ord(char) < 32 for char in version):
            raise CommandError(f"{context}: template version contains control characters.")

        description = _normalize_space(
            _clean_template_value(fields.get("short_desc", "N/A"))
        )
        metadata: dict[str, Any] = {
            "url": self.repository.url,
            "branch": branch,
            "template_file": filename,
        }
        for key in (
            "revision",
            "build_style",
            "license",
            "short_desc",
            "maintainer",
            "homepage",
            "archs",
            "depends",
            "makedepends",
            "hostmakedepends",
            "checkdepends",
        ):
            value = _clean_template_value(fields.get(key, "N/A"))
            if value:
                if key in {"depends", "makedepends", "hostmakedepends", "checkdepends"}:
                    metadata[key] = _normalize_space(value)
                else:
                    metadata[key] = value
        return PackageRecord(
            name=package_name,
            kind=KIND_SOURCE,
            origin=ORIGIN_EXTERNAL,
            repository=self.descriptor.name,
            priority=self.descriptor.priority,
            version=version,
            description=description,
            category=None,
            path=f"srcpkgs/{package_name}",
            metadata=metadata,
        )

    def fetch(self) -> RepositorySnapshot:
        owner, repository = self._coordinates()
        branch = self._default_branch()
        listing_url = (
            f"{self._api_repo_url()}/contents/srcpkgs"
            f"?ref={quote(branch, safe='')}"
        )
        items = self._fetch_json(listing_url)
        if not isinstance(items, list):
            raise CommandError(
                f"External repository '{self.descriptor.name}' srcpkgs listing is invalid."
            )

        names: list[str] = []
        seen: set[str] = set()
        symlink_count = 0
        for item in items:
            if not isinstance(item, dict):
                raise CommandError(
                    f"External repository '{self.descriptor.name}' srcpkgs entry is invalid."
                )
            entry_type = item.get("type")
            if not isinstance(entry_type, str):
                raise CommandError(
                    f"External repository '{self.descriptor.name}' srcpkgs entry has no type."
                )
            if entry_type not in {"dir", "symlink"}:
                # Regular files and submodules in srcpkgs are ignored.
                continue
            name = item.get("name")
            if not isinstance(name, str) or not PACKAGE_NAME_RE.fullmatch(name):
                raise CommandError(
                    f"External repository '{self.descriptor.name}' has an invalid package name '{name}'."
                )
            if entry_type == "dir":
                if name in seen:
                    raise CommandError(
                        f"External repository '{self.descriptor.name}' has duplicate package name '{name}'."
                    )
                seen.add(name)
                names.append(name)
            elif entry_type == "symlink":
                symlink_count += 1

        if not names:
            raise CommandError(
                f"External repository '{self.descriptor.name}' has no package directories in srcpkgs."
            )

        warnings: list[str] = []
        if symlink_count:
            warnings.append(
                f"{self.descriptor.display_name}: skipped {symlink_count} symlinked package aliases"
            )

        def load_one(package: str) -> tuple[str, str | None, str | None]:
            filename, content = self._load_template(owner, repository, branch, package)
            return package, filename, content

        records: dict[str, PackageRecord] = {}
        workers = min(EXTERNAL_FETCH_WORKERS, len(names))
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            for package, filename, content in pool.map(load_one, names):
                if filename is None or content is None:
                    warnings.append(f"{package}: template file not found")
                    continue
                try:
                    record = self._record_from_template(
                        package, filename, content, branch
                    )
                except CommandError as exc:
                    warnings.append(f"{package}: {exc}")
                    continue
                records[package] = record

        if not records:
            raise CommandError(
                f"External repository '{self.descriptor.name}' has no valid package templates."
            )
        return RepositorySnapshot(
            packages=tuple(records[name] for name in sorted(records)),
            warnings=tuple(warnings),
        )

    def retrieve(self, record: PackageRecord, dest_dir: Path) -> Path:
        if record.origin != ORIGIN_EXTERNAL:
            raise CommandError(f"Package '{record.name}' is not from an external repository.")
        branch = record.metadata.get("branch")
        if not isinstance(branch, str) or not BRANCH_RE.fullmatch(branch):
            branch = self._default_branch()
        relative_path = (
            safe_relative_path(record.path)
            if record.path
            else safe_relative_path(f"srcpkgs/{record.name}")
        )
        api_url = (
            f"{self._api_repo_url()}/contents/"
            f"{quote(relative_path.as_posix(), safe='/')}"
            f"?ref={quote(branch, safe='')}"
        )
        destination = Path(dest_dir)
        download_github_dir(api_url, destination)
        return destination


def build_repository_adapters(config: Config) -> tuple[RepositoryAdapter, ...]:
    """Build enabled repository adapters in configured priority order."""
    source_order = list(config.resolver.priority) or list(DEFAULT_SOURCE_PRIORITY)
    adapters: list[RepositoryAdapter] = []
    rank = 0
    for source in source_order:
        if source == "void_repo":
            if not config.void_repo.enabled:
                continue
            rank += 1
            descriptor = RepositoryDescriptor(
                id="void_repo",
                name="void_repo",
                kind=KIND_BINARY,
                origin=ORIGIN_OFFICIAL,
                adapter="void-repodata",
                url=config.void_repo.url,
                enabled=True,
                priority=rank,
            )
            adapters.append(VoidOfficialAdapter(config, descriptor))
        elif source == "vur":
            if not config.vur.enabled:
                continue
            rank += 1
            descriptor = RepositoryDescriptor(
                id="vur",
                name="vur",
                kind=KIND_SOURCE,
                origin=ORIGIN_VUR,
                adapter="vur-json",
                url=config.vur.base_url,
                enabled=True,
                priority=rank,
            )
            adapters.append(VurAdapter(config, descriptor))
        elif source == "external":
            for repository in sorted(
                config.external_repositories,
                key=lambda item: item.priority,
            ):
                if not repository.enabled:
                    continue
                rank += 1
                descriptor = RepositoryDescriptor(
                    id=f"external-{repository.name}",
                    name=repository.name,
                    kind=KIND_SOURCE,
                    origin=ORIGIN_EXTERNAL,
                    adapter="github-srcpkgs",
                    url=repository.url,
                    enabled=True,
                    priority=rank,
                )
                adapters.append(
                    ExternalGithubAdapter(config, repository, descriptor)
                )
    return tuple(adapters)


class RepositoryManager:
    """Coordinates repository adapters, atomic cache updates, and priority search."""

    def __init__(
        self,
        config: Config,
        adapters: tuple[RepositoryAdapter, ...] | None = None,
    ):
        self.config = config
        self.adapters = (
            tuple(adapters)
            if adapters is not None
            else build_repository_adapters(config)
        )

    @property
    def cache_directory(self) -> Path:
        return self.config.paths.cache_dir / "repositories"

    def index_path(self, descriptor: RepositoryDescriptor) -> Path:
        if not REPOSITORY_NAME_RE.fullmatch(descriptor.id):
            raise CommandError(
                f"Invalid repository identifier '{descriptor.id}'."
            )
        return self.cache_directory / f"{descriptor.id}.json"

    def _serialize_snapshot(
        self, descriptor: RepositoryDescriptor, snapshot: RepositorySnapshot
    ) -> bytes:
        payload = {
            "schema_version": INDEX_SCHEMA_VERSION,
            "repository": {
                "id": descriptor.id,
                "name": descriptor.name,
                "kind": descriptor.kind,
                "origin": descriptor.origin,
                "adapter": descriptor.adapter,
                "url": descriptor.url,
                "priority": descriptor.priority,
            },
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "warnings": list(snapshot.warnings),
            "packages": [record.as_dict() for record in snapshot.packages],
        }
        return json.dumps(
            payload, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

    def _load_index_file(
        self, path: Path, descriptor: RepositoryDescriptor
    ) -> CachedRepository:
        try:
            size = path.stat().st_size
            if size > MAX_INDEX_BYTES:
                raise CommandError(
                    f"Repository cache for '{descriptor.name}' is too large."
                )
            raw = path.read_bytes()
        except OSError as exc:
            raise CommandError(
                f"Failed to read repository cache for '{descriptor.name}': {exc}"
            ) from exc
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CommandError(
                f"Repository cache for '{descriptor.name}' is invalid: {exc}. "
                "Run 'letx -Sy' to rebuild it."
            ) from exc
        if not isinstance(data, dict):
            raise CommandError(
                f"Repository cache for '{descriptor.name}' is invalid. "
                "Run 'letx -Sy' to rebuild it."
            )
        if data.get("schema_version") != INDEX_SCHEMA_VERSION:
            raise CommandError(
                f"Repository cache for '{descriptor.name}' uses an unsupported schema. "
                "Run 'letx -Sy' to rebuild it."
            )
        repo_data = data.get("repository")
        if not isinstance(repo_data, dict) or repo_data.get("id") != descriptor.id:
            raise CommandError(
                f"Repository cache for '{descriptor.name}' does not match the configured repository. "
                "Run 'letx -Sy' to rebuild it."
            )
        packages_raw = data.get("packages")
        if not isinstance(packages_raw, list) or len(packages_raw) > MAX_PACKAGES:
            raise CommandError(
                f"Repository cache for '{descriptor.name}' has an invalid package list. "
                "Run 'letx -Sy' to rebuild it."
            )
        packages: list[PackageRecord] = []
        seen: set[tuple[str, str]] = set()
        for item in packages_raw:
            try:
                record = PackageRecord.from_dict(item)
            except CommandError as exc:
                raise CommandError(
                    f"Repository cache for '{descriptor.name}' is invalid: {exc}. "
                    "Run 'letx -Sy' to rebuild it."
                ) from exc
            if (
                record.kind != descriptor.kind
                or record.origin != descriptor.origin
                or record.repository != descriptor.name
            ):
                raise CommandError(
                    f"Repository cache for '{descriptor.name}' contains a record from another source. "
                    "Run 'letx -Sy' to rebuild it."
                )
            key = (record.name, record.kind)
            if key in seen:
                raise CommandError(
                    f"Repository cache for '{descriptor.name}' contains duplicate package '{record.name}'. "
                    "Run 'letx -Sy' to rebuild it."
                )
            seen.add(key)
            packages.append(
                replace(record, priority=descriptor.priority, alternatives=())
            )
        warnings_raw = data.get("warnings", [])
        if not isinstance(warnings_raw, list) or any(
            not isinstance(entry, str) for entry in warnings_raw
        ):
            raise CommandError(
                f"Repository cache for '{descriptor.name}' has invalid warnings. "
                "Run 'letx -Sy' to rebuild it."
            )
        fetched_at = data.get("fetched_at", "")
        if not isinstance(fetched_at, str):
            fetched_at = ""
        return CachedRepository(
            descriptor=descriptor,
            packages=tuple(packages),
            fetched_at=fetched_at,
            warnings=tuple(warnings_raw),
        )

    def load_cached(
        self, adapter: RepositoryAdapter
    ) -> CachedRepository | None:
        descriptor = adapter.descriptor
        path = self.index_path(descriptor)
        if path.exists():
            return self._load_index_file(path, descriptor)
        if isinstance(adapter, VurAdapter):
            legacy_path = self.config.paths.database_dir / "packages.json"
            if not legacy_path.exists():
                return None
            packages = self._load_legacy_packages(legacy_path)
            records = adapter.records_from_legacy(packages)
            return CachedRepository(
                descriptor=descriptor,
                packages=tuple(records),
                fetched_at="",
                warnings=(),
            )
        return None

    @staticmethod
    def _load_legacy_packages(path: Path) -> list[dict[str, Any]]:
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise CommandError(
                f"File packages.json is broken or invalid: {exc}"
            ) from exc
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CommandError(
                f"File packages.json is broken or invalid: {exc}"
            ) from exc
        if not isinstance(data, list):
            raise CommandError(
                "File packages.json is broken or invalid: expected a JSON list"
            )
        return [
            {
                key.strip(): value.strip() if isinstance(value, str) else value
                for key, value in item.items()
            }
            for item in data
            if isinstance(item, dict)
        ]

    def load_all(self) -> list[CachedRepository]:
        loaded: list[CachedRepository] = []
        for adapter in self.adapters:
            cached = self.load_cached(adapter)
            if cached is not None:
                loaded.append(cached)
        return loaded

    def sync(self) -> SyncReport:
        updated: list[str] = []
        failed: list[SyncFailure] = []
        warnings: list[str] = []
        for adapter in self.adapters:
            descriptor = adapter.descriptor
            if not descriptor.enabled:
                continue
            try:
                snapshot = adapter.fetch()
                seen: set[tuple[str, str]] = set()
                for record in snapshot.packages:
                    if (
                        record.kind != descriptor.kind
                        or record.origin != descriptor.origin
                        or record.repository != descriptor.name
                    ):
                        raise CommandError(
                            f"Repository '{descriptor.name}' produced a record from another source."
                        )
                    key = (record.name, record.kind)
                    if key in seen:
                        raise CommandError(
                            f"Repository '{descriptor.name}' contains duplicate package '{record.name}'."
                        )
                    seen.add(key)
                writes: dict[Path, bytes] = {
                    self.index_path(descriptor): self._serialize_snapshot(
                        descriptor, snapshot
                    )
                }
                for filename, content in snapshot.files.items():
                    if (
                        not isinstance(filename, str)
                        or not JSON_FILENAME_RE.fullmatch(filename)
                    ):
                        raise CommandError(
                            f"Repository '{descriptor.name}' produced an invalid file name '{filename}'."
                        )
                    if not isinstance(content, bytes):
                        raise CommandError(
                            f"Repository '{descriptor.name}' produced invalid content for '{filename}'."
                        )
                    writes[self.config.paths.database_dir / filename] = content
                atomic_write_many(writes)
                updated.append(descriptor.display_name)
                warnings.extend(snapshot.warnings)
            except (LetxError, OSError) as exc:
                failed.append(SyncFailure(descriptor.display_name, str(exc)))
        return SyncReport(
            updated=tuple(updated),
            failed=tuple(failed),
            warnings=tuple(warnings),
        )

    def _records(self) -> list[PackageRecord]:
        loaded = self.load_all()
        if not loaded:
            raise CommandError(
                "Database 'packages.json' not found. Run 'letx -Sy' first."
            )
        return [record for cached in loaded for record in cached.packages]

    @staticmethod
    def _deduplicate(records: list[PackageRecord]) -> list[PackageRecord]:
        groups: dict[tuple[str, str], list[PackageRecord]] = {}
        for record in records:
            groups.setdefault((record.name, record.kind), []).append(record)
        results: list[PackageRecord] = []
        for items in groups.values():
            items.sort(key=lambda item: (item.priority, item.repository))
            best = items[0]
            alternatives = tuple(item.origin_label for item in items[1:])
            results.append(replace(best, alternatives=alternatives))
        results.sort(
            key=lambda item: (
                item.name.casefold(),
                0 if item.kind == KIND_BINARY else 1,
                item.priority,
                item.name,
            )
        )
        return results

    def search(self, query: str) -> list[PackageRecord]:
        needle = query.lower()
        matches: list[PackageRecord] = []
        for record in self._records():
            if (
                needle in record.name.lower()
                or needle in record.description.lower()
                or needle in (record.category or "").lower()
            ):
                matches.append(record)
        return self._deduplicate(matches)

    def exact_matches(self, name: str) -> list[PackageRecord]:
        return self._deduplicate(
            [record for record in self._records() if record.name == name]
        )

    def _matching_records(
        self, name: str, kind: str, repository: str | None = None
    ) -> list[PackageRecord]:
        if repository is None:
            return [
                record
                for record in self.exact_matches(name)
                if record.kind == kind
            ]
        matches = [
            record
            for record in self._records()
            if record.name == name
            and record.kind == kind
            and (
                record.repository == repository
                or record.origin == repository
                or record.origin_label == repository
            )
        ]
        matches.sort(key=lambda item: (item.priority, item.repository))
        return matches

    def find_source(
        self, name: str, repository: str | None = None
    ) -> PackageRecord | None:
        matches = self._matching_records(name, KIND_SOURCE, repository)
        return matches[0] if matches else None

    def find_binary(
        self, name: str, repository: str | None = None
    ) -> PackageRecord | None:
        matches = self._matching_records(name, KIND_BINARY, repository)
        return matches[0] if matches else None

    def list_packages(self, category: str | None = None) -> list[PackageRecord]:
        records = self._records()
        if category is not None:
            records = [
                record
                for record in records
                if record.kind == KIND_SOURCE and record.category == category
            ]
        return self._deduplicate(records)

    def retrieve(self, record: PackageRecord, dest_dir: Path) -> Path:
        if record.kind == KIND_BINARY:
            raise CommandError(
                f"Package '{record.name}' is a binary package. "
                "Only source templates can be retrieved; use xbps to install binaries."
            )
        for adapter in self.adapters:
            descriptor = adapter.descriptor
            if (
                descriptor.name == record.repository
                and descriptor.origin == record.origin
            ):
                return adapter.retrieve(record, dest_dir)
        raise CommandError(
            f"Repository '{record.repository}' is not enabled for '{record.name}'."
        )


__all__ = [
    "CachedRepository",
    "ExternalGithubAdapter",
    "KIND_BINARY",
    "KIND_SOURCE",
    "ORIGIN_EXTERNAL",
    "ORIGIN_OFFICIAL",
    "ORIGIN_VUR",
    "PackageRecord",
    "RepositoryAdapter",
    "RepositoryDescriptor",
    "RepositoryManager",
    "RepositorySnapshot",
    "SyncFailure",
    "SyncReport",
    "VoidOfficialAdapter",
    "VurAdapter",
    "build_repository_adapters",
    "parse_github_repository_url",
    "parse_repodata",
]
