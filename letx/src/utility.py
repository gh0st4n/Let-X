#!/usr/bin/env python3
"""Shared helpers for configuration, network access, safe paths, and templates."""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from letx import __version__
from letx.src.config import ensure_config, load_config, migrate_legacy_database
from letx.src.errors import (
    CommandError,
    HttpStatusError,
    NetworkError,
)

DEFAULT_TIMEOUT = 10
DEFAULT_RETRIES = 2
DEFAULT_BACKOFF = 0.5
MAX_DOWNLOAD_BYTES = 64 * 1024 * 1024
MAX_TEMPLATE_BYTES = 256 * 1024
MAX_API_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_RECURSION_DEPTH = 16

TEMPLATE_FIELDS = (
    "pkgname",
    "version",
    "revision",
    "build_style",
    "hostmakedepends",
    "makedepends",
    "checkdepends",
    "depends",
    "license",
    "short_desc",
    "maintainer",
    "homepage",
    "archs",
)


def ensure_dirs():
    """Memastikan direktori konfigurasi, database, cache, dan kategori tersedia."""
    config = ensure_config()
    config.paths.database_dir.mkdir(parents=True, exist_ok=True)
    config.paths.cache_dir.mkdir(parents=True, exist_ok=True)
    (config.paths.cache_dir / "repositories").mkdir(parents=True, exist_ok=True)
    config.paths.template_dir.mkdir(parents=True, exist_ok=True)
    for category in config.categories:
        (config.paths.template_dir / category).mkdir(parents=True, exist_ok=True)
    config.paths.external_dir.mkdir(parents=True, exist_ok=True)
    migrate_legacy_database(config)


def validate_http_url(url: str) -> str:
    """Validate an HTTP(S) URL and reject credentials or whitespace."""
    if not isinstance(url, str) or not url.strip():
        raise CommandError("URL must be a non-empty string.")
    if any(char.isspace() for char in url) or "\x00" in url:
        raise CommandError(f"Invalid URL '{url}': URL must not contain whitespace or NUL bytes.")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise CommandError(f"Invalid URL '{url}': use an http:// or https:// URL with a host.")
    if parsed.username or parsed.password:
        raise CommandError(f"Invalid URL '{url}': embedded credentials are not allowed.")
    return url


def _is_retryable_status(status: int) -> bool:
    return status in {429, 500, 502, 503, 504}


def fetch_bytes(
    url: str,
    *,
    timeout: int = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
) -> bytes:
    """Fetch bytes from a validated URL with a timeout and bounded retries."""
    validate_http_url(url)
    if timeout <= 0:
        raise CommandError("HTTP timeout must be greater than zero.")
    if retries < 0:
        raise CommandError("HTTP retries must not be negative.")
    if max_bytes <= 0:
        raise CommandError("HTTP size limit must be greater than zero.")

    attempt = 0
    while True:
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": f"LetX/{__version__}"}
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = response.read(max_bytes + 1)
            if isinstance(data, str):
                data = data.encode("utf-8")
            if len(data) > max_bytes:
                raise CommandError(
                    f"Response from {url} exceeds the {max_bytes} byte limit."
                )
            return data
        except urllib.error.HTTPError as exc:
            if _is_retryable_status(exc.code) and attempt < retries:
                attempt += 1
                time.sleep(backoff * attempt)
                continue
            raise HttpStatusError(url, exc.code, str(exc.reason)) from exc
        except TimeoutError as exc:
            if attempt < retries:
                attempt += 1
                time.sleep(backoff * attempt)
                continue
            raise NetworkError(
                f"Timed out while retrieving data from {url}"
            ) from exc
        except urllib.error.URLError as exc:
            if attempt < retries:
                attempt += 1
                time.sleep(backoff * attempt)
                continue
            raise NetworkError(
                f"Failed to retrieve data from {url}: {exc.reason}"
            ) from exc
        except OSError as exc:
            if attempt < retries:
                attempt += 1
                time.sleep(backoff * attempt)
                continue
            raise NetworkError(
                f"Failed to retrieve data from {url}: {exc}"
            ) from exc


def fetch_url(
    url: str,
    *,
    timeout: int = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
) -> str:
    """Fetch UTF-8 text from a URL by using the safe HTTP helper."""
    data = fetch_bytes(
        url,
        timeout=timeout,
        retries=retries,
        backoff=backoff,
        max_bytes=max_bytes,
    )
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CommandError(
            f"Response from {url} is not valid UTF-8 text."
        ) from exc


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write bytes atomically by replacing a temporary file in the same directory."""
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
        )
        temp_path = Path(temp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, target)
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise
    except OSError as exc:
        raise CommandError(f"Failed to write {target}: {exc}") from exc


def atomic_write_text(path: Path, content: str) -> None:
    """Write UTF-8 text atomically."""
    atomic_write_bytes(path, content.encode("utf-8"))


def atomic_write_many(files: dict[Path, bytes]) -> None:
    """Stage several atomic writes before replacing any destination file."""
    staged: list[tuple[Path, Path]] = []
    try:
        for path, data in files.items():
            target = Path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, temp_name = tempfile.mkstemp(
                prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
            )
            temp_path = Path(temp_name)
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
            except Exception:
                temp_path.unlink(missing_ok=True)
                raise
            staged.append((temp_path, target))
        for temp_path, target in staged:
            os.replace(temp_path, target)
        staged.clear()
    except OSError as exc:
        raise CommandError(f"Failed to write repository files: {exc}") from exc
    finally:
        for temp_path, _ in staged:
            temp_path.unlink(missing_ok=True)


def safe_relative_path(value: str) -> Path:
    """Validate a relative path and reject absolute paths and traversal."""
    if not isinstance(value, str) or not value.strip():
        raise CommandError("Path must be a non-empty relative path.")
    if "\x00" in value or "\\" in value:
        raise CommandError(f"Invalid path '{value}': unsafe characters are not allowed.")
    path = Path(value)
    if path.is_absolute():
        raise CommandError(f"Invalid path '{value}': absolute paths are not allowed.")
    parts = path.parts
    if not parts:
        raise CommandError(f"Invalid path '{value}': path is empty.")
    for part in parts:
        if part in {".", ".."} or not part.strip() or "/" in part:
            raise CommandError(
                f"Invalid path '{value}': path traversal is not allowed."
            )
    return path


def safe_join(base_dir: Path, relative: str) -> Path:
    """Join a validated relative path below a base directory."""
    base = Path(base_dir).resolve(strict=False)
    rel = safe_relative_path(relative)
    target = (base / rel).resolve(strict=False)
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise CommandError(
            f"Invalid path '{relative}': path escapes {base}."
        ) from exc
    return target


def _validate_entry_name(name: object) -> str:
    if not isinstance(name, str) or not name:
        raise CommandError("Repository entry has an invalid empty name.")
    if name in {".", ".."} or "/" in name or "\\" in name or "\x00" in name:
        raise CommandError(f"Repository entry has an unsafe name '{name}'.")
    if name.strip() != name or any(ord(char) < 32 for char in name):
        raise CommandError(f"Repository entry has an unsafe name '{name}'.")
    return name


def _contained_target(base_dir: Path, name: str) -> Path:
    base = base_dir.resolve(strict=False)
    candidate = base / name
    if candidate.is_symlink():
        raise CommandError(f"Refusing to follow symlink '{candidate}'.")
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(base)
    except ValueError as exc:
        raise CommandError(
            f"Refusing to write outside destination directory: '{name}'."
        ) from exc
    return candidate


def load_json(filename):
    """Memuat file JSON dari cache lokal."""
    config = load_config()
    filepath = config.paths.database_dir / filename
    if not filepath.exists():
        raise CommandError(
            f"Database '{filename}' not found. Run 'letx -Sy' first."
        )
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        raise CommandError(f"File {filename} is broken or invalid: {exc}") from exc

    if not isinstance(data, list):
        raise CommandError(
            f"File {filename} is broken or invalid: expected a JSON list"
        )

    # Membersihkan key yang memiliki spasi di akhir
    return [
        {k.strip(): v.strip() if isinstance(v, str) else v for k, v in item.items()}
        for item in data
        if isinstance(item, dict)
    ]


def find_package(pkg_name):
    """Mengambil metadata paket dari packages.json."""
    packages = load_json("packages.json")
    for pkg in packages:
        if pkg.get("name") == pkg_name:
            return pkg
    return None


def _find_closing_quote(value: str, quote_char: str) -> int:
    escaped = False
    for index, char in enumerate(value):
        if escaped:
            escaped = False
            continue
        if char == "\\" and quote_char == '"':
            escaped = True
            continue
        if char == quote_char:
            return index
    return -1


def parse_template(content):
    """Mengekstrak variabel dari file template Void Linux tanpa mengeksekusinya."""
    lines = content.splitlines()
    data: dict[str, str] = {}
    field_set = set(TEMPLATE_FIELDS)
    index = 0
    while index < len(lines):
        line = lines[index]
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
        if not match or match.group(1) not in field_set:
            index += 1
            continue
        field = match.group(1)
        rest = match.group(2).strip()
        if field in data:
            index += 1
            continue
        if rest and rest[0] in {"'", '"'}:
            quote_char = rest[0]
            value = rest[1:]
            closing = _find_closing_quote(value, quote_char)
            while closing == -1 and index + 1 < len(lines):
                index += 1
                value += "\n" + lines[index]
                closing = _find_closing_quote(value, quote_char)
            if closing != -1:
                value = value[:closing]
            data[field] = value.strip()
        else:
            data[field] = rest
        index += 1
    for field in TEMPLATE_FIELDS:
        data.setdefault(field, "N/A")
    return data


def format_dependencies(dep_string):
    """Memformat string dependensi menjadi grid 4 kolom."""
    if not dep_string or dep_string == "N/A":
        return "N/A"

    deps = [d.strip() for d in dep_string.replace("\n", " ").split() if d.strip()]
    if not deps:
        return "N/A"

    result = []
    for i in range(0, len(deps), 4):
        chunk = deps[i : i + 4]
        chunk += [""] * (4 - len(chunk))
        line = (
            f"-) {chunk[0]:<20} -) {chunk[1]:<20} "
            f"-) {chunk[2]:<20} -) {chunk[3]:<20}"
        )
        result.append(line.rstrip())
    return "\n".join(result)


def download_github_dir(api_url, dest_dir, *, _depth: int = 0):
    """Mengunduh file dan folder GitHub secara rekursif dengan validasi path."""
    validate_http_url(api_url)
    if _depth > MAX_RECURSION_DEPTH:
        raise CommandError(
            f"GitHub directory download exceeded recursion limit: {api_url}"
        )
    destination = Path(dest_dir)
    try:
        destination.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise CommandError(f"Failed to create directory {destination}: {exc}") from exc
    if destination.is_symlink():
        raise CommandError(f"Refusing to write through symlink: {destination}")

    raw = fetch_bytes(
        api_url,
        max_bytes=MAX_API_RESPONSE_BYTES,
    )
    try:
        items = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CommandError(f"Invalid GitHub API response from {api_url}: {exc}") from exc

    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        raise CommandError(
            f"Invalid GitHub API response from {api_url}: expected a list."
        )

    for item in items:
        if not isinstance(item, dict):
            raise CommandError(
                f"Invalid GitHub API response from {api_url}: entry is not an object."
            )
        name = _validate_entry_name(item.get("name"))
        item_type = item.get("type")
        if item_type == "file":
            file_url = item.get("download_url")
            if not isinstance(file_url, str):
                raise CommandError(
                    f"Invalid download URL for GitHub entry '{name}'."
                )
            validate_http_url(file_url)
            target = _contained_target(destination, name)
            content = fetch_bytes(file_url)
            atomic_write_bytes(target, content)
        elif item_type == "dir":
            sub_url = item.get("url")
            if not isinstance(sub_url, str):
                raise CommandError(
                    f"Invalid directory URL for GitHub entry '{name}'."
                )
            validate_http_url(sub_url)
            sub_dir = _contained_target(destination, name)
            try:
                sub_dir.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise CommandError(
                    f"Failed to create directory {sub_dir}: {exc}"
                ) from exc
            download_github_dir(sub_url, sub_dir, _depth=_depth + 1)
        else:
            # Ignore symlinks and submodules instead of following them.
            continue
