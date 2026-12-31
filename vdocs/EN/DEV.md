# Let-X Developer Guide

This document provides a technical overview of the Let-X codebase for developers who want to understand the architecture, contribute to the project, or modify the tool.

## Architecture & Data Flow

Let-X separates argument parsing, command orchestration, business logic, output, and backend execution. A command flows through the system like this:

```text
  [ User Input ]
       │
       ▼
 ┌─────────────┐
 │   main.py   │  ◀── Thin entry point; calls run_cli().
 └─────────────┘
       │
       ▼
 ┌─────────────┐
 │   cli.py    │  ◀── argparse options, legacy translation, conflict checks, dispatch, exit codes.
 └─────────────┘
       │
       ├──▶ ┌──────────────┐
       │    │  cmd.py      │  ◀── Business logic (no printing): sync, search, get, info, list, backend call.
       │    └──────────────┘
       │           │
       │           ├──▶ ┌──────────────┐
       │           │    │  config.py   │  ◀── TOML loader, defaults, validation, paths.
       │           │    └──────────────┘
       │           │
       │           ├──▶ ┌──────────────┐
       │           │    │  backend.py  │  ◀── xbps-src validation and safe argument-list subprocess.
       │           │    └──────────────┘
       │           │
       │           ├──▶ ┌────────────────┐
       │           │    │ repositories.py│  ◀── Repository adapters, normalized cache, priority search.
       │           │    └────────────────┘
       │           │
       │           ▼
       │      ┌──────────────┐
       │      │  utility.py  │  ◀── Safe HTTP with retries, atomic writes, path validation, template parsing.
       │      └──────────────┘
       │
       ▼
 ┌─────────────┐
 │  output.py  │  ◀── User-facing rendering and status messages.
 └─────────────┘
```

## Module Breakdown

| File | Role | Key Functions |
| :--- | :--- | :--- |
| `main.py` | **CLI Entry Point**. Thin wrapper around `run_cli()`. | `main()` |
| `cli.py` | **CLI Parser & Dispatcher**. Parses options, translates legacy subcommands, rejects conflicting actions, dispatches commands, maps errors to exit codes. | `build_parser()`, `run_cli()`, `translate_legacy_args()`, `CommandRequest` |
| `cmd.py` | **Command Logic**. Business logic only; returns data and raises typed errors without printing. | `sync_database()`, `search_packages()`, `get_package()`, `get_package_info()`, `list_packages()`, `list_repositories()`, `forward_xbps_src()` |
| `output.py` | **Output**. Formats and prints tables, package info, status messages, and backend failures. | `print_search_results()`, `print_package_info()`, `print_repositories()` |
| `backend.py` | **XBPS-SRC Boundary**. Validates backend path/executable, runs `subprocess.run` with an argument list and `shell=False`, and safely materializes source templates with manifest tracking. | `validate_backend()`, `validate_xbps_args()`, `run_xbps_src()`, `materialize_template()` |
| `resolver.py` | **Dependency Resolver**. Parses static dependencies, resolves them by repository priority, builds graphs, detects cycles, and reports missing dependencies. | `DependencyResolver`, `resolve_dependencies()`, `parse_dependencies()` |
| `repositories.py` | **Repository Layer**. Defines the adapter interface, official/VUR/external adapters, normalized metadata, atomic cache storage, deduplication, and priority search. | `RepositoryAdapter`, `VoidOfficialAdapter`, `VurAdapter`, `ExternalGithubAdapter`, `RepositoryManager` |
| `errors.py` | **Errors & Exit Codes**. Defines `LetxError`, `CommandError`, `UsageError`, `BackendError`, `NetworkError`, `HttpStatusError`, and exit code constants. | `EXIT_OK`, `EXIT_ERROR`, `EXIT_USAGE`, `EXIT_BACKEND` |
| `utility.py` | **Core Utilities**. Safe HTTP with timeout/retry, atomic writes, path validation, JSON loading, and non-executing template parsing. | `fetch_bytes()`, `fetch_url()`, `atomic_write_many()`, `download_github_dir()`, `parse_template()` |
| `config.py` | **Configuration**. Loads and validates TOML, creates defaults, resolves paths, and migrates old database files. | `load_config()`, `ensure_config()`, `write_default_config()`, `ConfigError` |

## Configuration API

Let-X reads `~/.config/letx/letx.conf` as TOML. Python 3.11 or newer is required because the loader uses the standard library `tomllib`.

- `load_config(path=None) -> Config`: read and validate a file. A missing file returns internal defaults. Invalid files raise `ConfigError`.
- `ensure_config(path=None) -> Config`: create the default file when missing, then load it. Existing files are never overwritten.
- `write_default_config(path=None, overwrite=False) -> Path`: write the default TOML template. Explicit overwrite is required to replace an existing file.
- `migrate_legacy_database(config) -> list[Path]`: copy files from the old `~/.config/letx/db/` directory to the configured database directory without deleting old files or overwriting newer files.
- `ConfigError`: contains the field name, the problem, and a recovery hint.

The loader resolves relative paths against the configuration file directory and expands `~`. `xbps_src.path = "AUTO-DETECT"` is resolved to an actual backend path that contains `xbps-src`. Modules must use `load_config()` instead of reading TOML directly.

## CLI Contract and Exit Codes

Target options are `-g/--get`, `-s/--search`, `-Sy/--Sync`, `-i/--info`, `-l/--list`, `-xs/--xbps-src`, `-v/--version`, and `-h/--help`. Only one action may be used at a time. Legacy subcommands `get`, `search`, `update`, and `info` are translated before parsing; `letx update` maps to `-Sy` and `letx update <pkg>` maps to `--get <pkg>`.

| Code | Meaning |
| :--- | :--- |
| `0` | Success. |
| `1` | Runtime or configuration error. |
| `2` | Invalid usage, missing argument, unsupported backend operation, or conflicting actions. |
| `3` | Backend disabled, missing, not executable, or failed to start. |
| other nonzero | Exit code returned by `xbps-src`. |

`-xs/--xbps-src` uses `subprocess.run` with an argument list, `shell=False`, `check=False`, and `cwd` set to the validated backend directory. The first forwarded argument must be a supported operation. Empty arguments and NUL bytes are rejected. Spaces and special characters are passed unchanged as separate list elements.

## Repository Layer

`repositories.py` defines one interface for package sources. Every adapter returns normalized `PackageRecord` entries with explicit `name`, `kind` (`binary` or `source`), `origin` (`official`, `vur`, or `external`), `repository`, `priority`, `version`, `description`, `category`, `path`, and `metadata`.

Supported adapters:

1. **`VoidOfficialAdapter`** reads `<void_repo.url>/current/<architecture>-repodata`. The file is a zstd-compressed tar archive containing XML plist `index.plist`; Let-X reads only that member and never extracts paths from the archive. Entries are binary packages with origin `official`.
2. **`VurAdapter`** reads the configured VUR JSON files from `vur.base_url`, validates and normalizes `packages.json`, filters categories using `[categories] enabled`, and downloads VUR source folders through `vur.api_url`. Entries are source templates with origin `vur`.
3. **`ExternalGithubAdapter`** supports GitHub repositories with void-packages style `srcpkgs/`. It reads the repository default branch and `srcpkgs` listing through the GitHub API, then reads each package template from `raw.githubusercontent.com` using static parsing only. Templates with unsafe names, mismatched `pkgname`, or missing static version are skipped with a warning. Symlinked subpackage aliases are skipped and reported. Entries are source templates with origin `external` and the repository name.

Search order follows `[resolver] priority` (default `void_repo`, `vur`, `external`); external repositories use their configured `priority`. `RepositoryManager` groups exact search results by package name and kind, selects the lowest priority number (highest priority), and records lower-priority origins as `alternatives`. Binary and source entries with the same name remain separate results.

Normalized indexes are stored atomically in `~/.cache/letx/repositories/<repository-id>.json` (`void_repo.json`, `vur.json`, `external-<name>.json`). VUR JSON files are also written atomically to `~/.config/letx/conf/db/`. A failed or invalid refresh keeps the previous index and files. If the VUR index is missing but a legacy `packages.json` exists, Let-X uses it as a read-only fallback until `-Sy` runs.

Security rules in this layer:

- URLs must be HTTP(S), have a host, contain no credentials, and contain no whitespace or NUL bytes.
- Package names, repository names, file names, and relative paths are validated; absolute paths and `.`/`..` traversal are rejected.
- Writes are staged in temporary files and replaced atomically.
- HTTP requests use a timeout, a 2-retry bound for transient errors, and response size limits.
- Template metadata is parsed as text without shell execution.
- Repository metadata is validated before replacing the cache; corrupt cached indexes report an error that suggests running `letx -Sy`.
- `-g` retrieves source templates only. Binary packages from the official repository are never downloaded or installed by Let-X.

## Deep Dive: The Recursive Downloader

The most complex part of Let-X is how it downloads packages. Void Linux packages often consist of a `template` file and several sub-directories (like `files/` and `patches/`). 

Because `raw.githubusercontent.com` cannot list directory contents, Let-X uses the **GitHub Contents API** (`api.github.com`). 

Here is the flow of `download_github_dir()` in `utility.py`:

1. It sends a GET request to the API for a specific path (e.g., `extra/discord`).
2. The API returns a JSON array of items.
3. Each item name and URL is validated. Symlinks and submodules are skipped; files and directories outside the destination are rejected.
4. The script loops through the items:
   - If `type == "file"`, it downloads the raw content and saves it atomically in the destination.
   - If `type == "dir"`, it creates a local directory and **calls itself recursively** using the directory's API URL, up to a bounded depth.

## GitHub API Rate Limits

Because `download_github_dir()` uses the **unauthenticated GitHub API**, you are subject to a strict rate limit of **60 requests per hour** per IP address.

*   Downloading a simple package (just a template) = ~1-2 requests.
*   Downloading a complex package (with `files/` and `patches/`) = ~5-10 requests.

If the API limit is exceeded, GitHub returns a `403 Forbidden` error, and Let-X will exit. If you are developing locally and testing heavily, you may hit this limit quickly. 

> **Tip for Developers:** Let-X does not support authenticated GitHub requests yet. Do not store tokens in `letx.conf`; configuration validation rejects URLs with embedded credentials.

## Project Structure

```text
letx/
├── letx/
│   ├── __init__.py
│   ├── main.py          # CLI entry point
│   ├── letx.conf        # Example TOML configuration
│   └── src/
│       ├── __init__.py
│       ├── backend.py   # xbps-src boundary
│       ├── cli.py       # CLI parser and dispatch
│       ├── cmd.py       # Business logic
│       ├── config.py    # TOML loader and validation
│       ├── errors.py    # Error types and exit codes
│       ├── output.py    # CLI output rendering
│       ├── repositories.py # Repository adapters, cache, priority search
│       └── utility.py   # Safe HTTP, atomic writes, helpers
├── tests/               # unittest suite (pytest compatible)
├── vdocs/               # Documentation
├── pyproject.toml       # Build configuration
├── setup                # Python installer (python3-pep517 build style)
├── setup.py             # Packaging metadata (setuptools)
└── setup.sh             # Bash installer (python3-pep517 build style)
```

## Development Setup & Testing

Let-X requires Python 3.11 or newer. Python 3.14+ can decompress official zstd repodata with the standard library `compression.zstd`; older Python versions need the `zstd` command for official repository sync. We recommend using [`uv`](https://docs.astral.sh/uv/) for a fast and isolated development environment.

1. **Clone the repository:**
   ```bash
   git clone https://github.com/T4n-Labs/letx.git
   cd letx
   ```

2. **Sync development dependencies:**
   ```bash
   uv sync --extra dev
   ```

3. **Run the test suite:**
   Let-X tests use the standard library `unittest` and also run under `pytest`. All new features or bug fixes must include tests.
   ```bash
   python3 -m unittest discover -s tests -v
   # or, with pytest: uv run pytest tests/ -v
   ```

4. **Run directly without installing:**
   ```bash
   uv run letx --help
   ```

## Contribution Guidelines

1. Fork the repository.
2. Create a new branch for your feature or bug fix:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. Commit your changes with clear messages.
4. Push to your branch and open a Pull Request.

Please ensure your code passes all tests (`python3 -m unittest discover -s tests -v`, or `pytest`) and follows the existing code style (English for CLI output, Indonesian for inline comments/docstrings) before submitting.

---

<div align="center">

[@T4n-Labs](https://t4nlabs.web.id) · [@Gh0sT4n](https://gh0st4n.my.id)

</div>