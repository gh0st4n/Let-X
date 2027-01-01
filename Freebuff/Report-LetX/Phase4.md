# Let-X Phase 4 — Repository Management Report

- **Phase:** 4 — Repository Management
- **Date:** 2026-12-30
- **Status:** Complete with notes
- **Backend root:** `./letx/backend/` (not changed)
- **Report path:** `./Freebuff/Report-LetX/Phase4.md`

## 1. Summary

Phase 4 adds a repository layer that discovers, caches, validates, and searches package sources with explicit package type and origin.

The implementation now:

- defines one `RepositoryAdapter` interface and normalized `PackageRecord` metadata;
- implements adapters for the three source formats found during the audit:
  - official Void binary repository (`void-repodata`);
  - VUR JSON metadata and GitHub-hosted source templates (`vur-json`);
  - external GitHub repositories with `srcpkgs/` template folders (`github-srcpkgs`);
- stores package origin (`official`, `vur`, `external`), repository name, priority, and package kind (`binary` or `source`);
- separates binary packages from source templates in search, info, and get;
- applies configured source priority and deduplicates same-name/same-kind results while keeping the origin and alternatives visible;
- writes normalized repository indexes and VUR JSON files atomically;
- keeps the previous cache and VUR files when a refresh fails or returns invalid data;
- adds HTTP timeouts, bounded retries, response size limits, URL validation, path-traversal protection, and non-executing template parsing;
- updates the CLI output and docs without changing the Phase 3 command contract.

No package installation, package build, or backend template materialization was performed.

## 2. Inputs and Actual Source Audit

The implementation was checked against the live repository structures before coding:

| Source | URL inspected | Actual structure found |
| :--- | :--- | :--- |
| VUR | `https://github.com/T4n-Labs/vur` | Root JSON files: `packages.json`, `search.json`, `index.json`, `categories.json`. Categories: `core`, `extra`, `multilib`. Package folders such as `core/dinit` (only `template`) and `core/calamares` (`template`, `files/`, `patches/`). `packages.json` had 153 entries at audit time. |
| Official Void | `https://repo-default.voidlinux.org/current/x86_64-repodata` | About 2.2 MB zstd-compressed tar containing XML plist `index.plist` (20.8 MB uncompressed, 14,855 package entries at audit time). Entries contain fields such as `pkgver`, `short_desc`, `architecture`, `run_depends`, `provides`, `license`, `homepage`, and `maintainer`. |
| `oSoWoSo/oco` | `https://github.com/oSoWoSo/oco` | Default branch `OCO`. `srcpkgs/` contained 318 package directories and 110 symlinked package aliases. Templates such as `srcpkgs/Bottles/template`; some packages also have `files/` or `patches/`. |
| `Event-Horizon-VL/blackhole-vl` | `https://github.com/Event-Horizon-VL/blackhole-vl` | Default branch `main`. `srcpkgs/` contained 120 package directories and 4 symlinked aliases. Templates and `files/` folders found. |
| `lazylinuxos/lazy-repo` | `https://github.com/lazylinuxos/lazy-repo` | Default branch `master`. `srcpkgs/` contained 305 package directories and 32 symlinked aliases. Some packages contain both `template` and `.template`; `.template` is used only as a fallback when `template` is missing. |

The external repositories are void-packages-style source trees, not VUR JSON repositories. Their layout is not identical to VUR, so they use a separate adapter.

## 3. Repository Design

### 3.1 Common interface and data model

`letx/src/repositories.py` defines:

- `RepositoryDescriptor`: `id`, `name`, `kind`, `origin`, `adapter`, `url`, `enabled`, `priority`.
- `RepositorySnapshot`: normalized package tuple, optional raw files for legacy VUR JSON, and warnings.
- `RepositoryAdapter`: common interface with `fetch()` and `retrieve(record, dest_dir)`.
- `PackageRecord`: normalized package data with these fields:
  - `name`
  - `kind`: `binary` or `source`
  - `origin`: `official`, `vur`, or `external`
  - `repository`: repository name such as `void_repo`, `vur`, or `osowoso`
  - `priority`: configured search rank; lower number is higher priority
  - `version`
  - `description`
  - `category` (VUR categories; null for binary and external packages)
  - `path` (VUR relative path or external `srcpkgs/<name>` path)
  - `metadata` (origin-specific validated fields)
- `RepositoryManager`: builds adapters from configuration, syncs metadata, loads cached indexes, handles legacy fallback, searches, deduplicates, finds source/binary candidates, and retrieves source folders.
- `SyncReport`: updated repositories, failures, and warnings.

`PackageRecord.origin_label` renders `external:<repository>` for external sources and `official` or `vur` for the others.

### 3.2 Adapter formats actually supported

| Adapter | Source | Kind / origin | Metadata source |
| :--- | :--- | :--- | :--- |
| `VoidOfficialAdapter` | `void_repo` | `binary` / `official` | `<void_repo.url>/current/<main.architecture>-repodata`; zstd, gzip, or plain tar container; reads only `index.plist` (XML plist) and does not extract archive members to disk. |
| `VurAdapter` | `vur` | `source` / `vur` | Configured `vur.json_files` from `vur.base_url`; package records from `packages.json`; source retrieval through `vur.api_url/<path>`. Categories not listed in `[categories] enabled` are skipped with a warning. |
| `ExternalGithubAdapter` | `external` entry | `source` / `external` | GitHub API repository metadata for `default_branch`; `contents/srcpkgs` listing; `raw.githubusercontent.com/.../srcpkgs/<pkg>/template` with `.template` fallback. |

Unsupported external URLs (non-GitHub hosts, malformed paths, or extra path components) are rejected by the adapter and reported as sync failures rather than used.

### 3.3 Metadata validation

- Official repository:
  - root must be a non-empty dict within package-count and size limits;
  - package names must match safe package-name syntax;
  - each entry must be an object;
  - string, list-of-string, and non-negative integer fields are type-checked;
  - archive members other than `index.plist` are ignored, and path extraction is not used.
- VUR:
  - each configured file must be valid JSON with a JSON list root;
  - package entries require valid names, safe relative paths, and safe categories;
  - duplicate names are rejected;
  - dependency and architecture fields must be lists of strings when present;
  - absolute paths and `.`/`..` traversal are rejected.
- External GitHub:
  - package names must match safe syntax;
  - duplicate directory names are rejected;
  - templates are fetched with size limits and parsed statically;
  - template `pkgname` must exist, be valid, and match the directory name;
  - a static non-empty `version` is required;
  - invalid or missing templates are skipped with warnings;
  - a repository with no valid templates fails sync;
  - symlinked package aliases are skipped and counted in a warning.

## 4. Priority, Deduplication, and Binary/Source Rules

### 4.1 Priority order

Adapters are built in `[resolver] priority` order. Default order:

1. `void_repo` — official binary metadata;
2. `vur` — VUR source templates;
3. `external` — external repositories ordered by their configured `priority` value, then entry order for equal values (configuration rejects duplicate priorities).

The manager assigns a numeric rank starting at 1 in that order. The numeric rank is recomputed from the current configuration when a cached index is loaded, so changing configuration order changes selection without requiring a cache rewrite. External repository priority was explicitly tested.

### 4.2 Deduplication and transparency

- Search and list results are grouped by `(name, kind)`.
- The lowest numeric rank (highest priority) wins the primary result.
- Lower-priority same-kind origins are kept in `alternatives` and shown in output as `origin (+alternative)`.
- A binary package and a source template with the same name are **not** merged; both appear as separate rows with different `type` and `origin`.
- CLI output tables show `PACKAGE NAME | TYPE | ORIGIN | CATEGORY | DESCRIPTION`.
- Info output shows `Type`, `Origin`, `Repository`, alternatives, and whether a source template has a binary package available.

### 4.3 Binary versus source behavior

- `-s/--search`: searches both binary and source cached metadata and shows type and origin.
- `-l/--list`: lists cached packages with type/origin; `-l <category>` lists VUR source packages in that enabled category.
- `-i/--info`: shows source template info when a source template exists; otherwise shows official binary metadata and marks it as binary. When a source template and a binary package both exist, it reports both.
- `-g/--get` and legacy `update <pkg>`: retrieve source templates only. VUR packages go to `~/.config/letx/<category>/<package>/`; external packages go to `~/.config/letx/add-pkgs/<repository>/<package>/`. A binary-only package produces an error explaining that it is a binary package and is not downloaded by Let-X.
- Official binary packages are never downloaded or installed by Let-X.

## 5. Cache and Synchronization

### 5.1 Storage layout

- `~/.cache/letx/repositories/void_repo.json`
- `~/.cache/letx/repositories/vur.json`
- `~/.cache/letx/repositories/external-<name>.json`
- `~/.config/letx/conf/db/` keeps the VUR raw JSON files (`packages.json`, `search.json`, `index.json`, `categories.json`) for compatibility.

Each normalized index is JSON with:

```json
{
  "schema_version": 1,
  "repository": {
    "id": "vur",
    "name": "vur",
    "kind": "source",
    "origin": "vur",
    "adapter": "vur-json",
    "url": "...",
    "priority": 2
  },
  "fetched_at": "ISO-8601 UTC timestamp",
  "warnings": [],
  "packages": [
    {
      "name": "dinit",
      "kind": "source",
      "origin": "vur",
      "repository": "vur",
      "priority": 2,
      "version": "0.22.1",
      "description": "Service manager",
      "category": "core",
      "path": "core/dinit",
      "metadata": {}
    }
  ]
}
```

### 5.2 Sync flow and failure handling

1. `letx -Sy` builds enabled adapters in configured priority order.
2. Each adapter fetches and validates metadata completely before any write.
3. All destination files are staged as temporary files in their target directories, then replaced with `os.replace` (`atomic_write_many`).
4. A failed or invalid fetch records a `SyncFailure`; its old index and old VUR JSON files remain unchanged.
5. Successful repositories update normally; `-Sy` exits 0 only when no repository failed, otherwise exit code 1 after reporting failures.
6. Warnings are retained in the report and index; output prints a limited number of warnings to avoid noisy large-repository output.

Cache and refresh behavior:

- Search and list are offline: they read cached indexes and do not call adapter `fetch()`.
- Corrupt, wrong-schema, mismatched-repository, or duplicate-record cache indexes raise `CommandError` with a hint to run `letx -Sy`.
- If the VUR normalized index is missing but a legacy `~/.config/letx/conf/db/packages.json` exists, Let-X uses it as a read-only VUR fallback until the next sync.
- If no index and no legacy `packages.json` exist, search/list report the existing message: `Database 'packages.json' not found. Run 'letx -Sy' first.`
- `-Sy` rebuilds indexes from the enabled repositories; clearing the cache directory is safe.

## 6. Security and Reliability

Implemented protections:

1. **URL validation**
   - HTTP/HTTPS only, host required, no whitespace, no NUL bytes, no embedded credentials.
   - GitHub download URLs from API responses are validated before use.
2. **Path security**
   - Package names, repository ids, JSON filenames, and GitHub entry names validated.
   - Absolute paths, backslashes, NUL bytes, control characters, `.`/`..`, and path separators are rejected.
   - `safe_join` verifies the resolved target remains inside the configured base directory.
   - Local symlinks at write targets are rejected; GitHub symlinks and submodules are not followed.
   - Tar metadata is read as a single named member (`index.plist`); no archive extraction to disk.
3. **No metadata execution**
   - XBPS templates are parsed as text only. Shell command substitutions, backticks, variables, conditionals, and functions are not executed.
   - A test with `$(touch ...)` and backtick content verifies parsing is literal and creates no file.
4. **Bounded network behavior**
   - Default timeout: 10 seconds.
   - Bounded retries: up to 2 retries for transient network errors, timeouts, HTTP 429, and HTTP 5xx; HTTP 4xx (other than 429) is not retried.
   - Response size limits: 64 MB download, 8 MB API JSON, 256 KB template, 64 MB index, 256 MB decompressed repodata, 64 MB plist.
   - Recursive GitHub directory download has a depth limit.
5. **Atomic updates**
   - Temporary files are written and flushed, then replaced atomically.
   - Old repository data is not deleted before new metadata validates.
6. **Validation before trust**
   - Every adapter validates shapes, types, names, paths, and duplicate entries before returning a snapshot.
   - Cached indexes are re-validated on load and checked against the configured repository descriptor.
7. **Binary safety**
   - `RepositoryManager.retrieve()` rejects binary records even if an adapter is misconfigured.
   - Official adapter also rejects retrieval explicitly.
8. **No implicit builds or installs**
   - Repository sync, search, info, and get never call `xbps`, `xbps-install`, `xbps-src`, or package build tools.

## 7. Changed and Added Files

| File | Change |
| :--- | :--- |
| `letx/src/repositories.py` | New repository layer: models, adapter interface, official/VUR/external adapters, repodata parser, cache serialization/validation, priority/dedup search, atomic sync, retrieval dispatch. |
| `letx/src/utility.py` | Added `fetch_bytes()` with timeout/retries/size limit, URL validation, atomic write helpers (`atomic_write_bytes`, `atomic_write_text`, `atomic_write_many`), safe path helpers, hardened `download_github_dir()`, and scanner-based non-executing `parse_template()` with additional fields. |
| `letx/src/errors.py` | Added `NetworkError` and `HttpStatusError`. |
| `letx/src/cmd.py` | Uses `RepositoryManager` for sync/search/list/info/get; reports binary/source availability and alternatives; retrieves source templates from VUR or external destinations. |
| `letx/src/output.py` | Shows type, origin, repository, alternatives, binary availability, sync reports/failures/warnings. |
| `letx/src/cli.py` | Sync dispatches structured `SyncReport`, prints failures, and returns exit code 1 when any repository fails. Phase 3 option contract unchanged. |
| `tests/test_repositories.py` | New 31-test suite for repodata, VUR, external adapters, invalid metadata, unavailable repository, cache/refresh/failure preservation, legacy fallback, priority/dedup, binary/source separation, path traversal, download validation, non-execution, and atomic writes. |
| `tests/test_utility.py` | Added HTTP retry/timeout/URL/size tests and multiline template parsing test. |
| `tests/test_cmd.py` | Updated to the repository manager and added source/binary/info/download behavior tests. |
| `tests/test_cli.py` | Added sync report failure exit-code test, search type/origin/alternatives output test, and info binary availability output test. |
| `README.md`, `README-ID.md` | Documented repository sources, `-Sy` behavior, cache location, and priority. |
| `vdocs/EN/USER.md`, `vdocs/ID/USER.md` | Documented sync/search/info/get behavior for multiple sources, binary/source distinction, external destinations, supported formats, cache, and priorities. |
| `vdocs/EN/DEV.md`, `vdocs/ID/DEV.md` | Documented repository layer, adapter formats, cache layout, priority/dedup rules, security rules, and updated structure. |
| `Freebuff/Report-LetX/Phase4.md` | This report. |

`letx/src/config.py`, `letx/letx.conf`, `letx/src/backend.py`, `letx/main.py`, `letx/__init__.py`, `pyproject.toml`, `setup.py`, and `setup.sh` were not changed in Phase 4.

## 8. Tests and Results

### 8.1 Unit test suite

Command:

```bash
python3 -m unittest discover -s tests
```

Result: **103 tests passed** (`Ran 103 tests in 0.166s`, `OK`).

Breakdown:

- `tests/test_repositories.py`: 31 tests
  - repodata zstd/gzip/plain parsing and corrupt archive/plist rejection;
  - official adapter fields, binary semantics, invalid entries;
  - VUR adapter normalization, category filter, invalid metadata/path/duplicate rejection, retrieval URL;
  - GitHub URL parsing, external template fetching, warnings, missing/invalid template handling, unsafe listing, branch/URL validation, unavailable repository, retrieval URL;
  - adapter priority ordering from configuration;
  - cache write, refresh, failure preservation, VUR raw-file preservation;
  - duplicate handling, priority selection with swapped priority, binary/source separation;
  - offline search using cache only, corrupt cache report, legacy fallback, missing database report;
  - download path traversal, bad download URL, valid download, symlink skip, template non-execution, atomic multi-file write.
- `tests/test_utility.py`: 10 tests, including 6 new network tests for retry, non-retryable 4xx, network failure, timeout, URL validation, response size, and invalid UTF-8.
- `tests/test_cmd.py`: 13 tests covering manager delegation, category validation, repository ordering, source/binary diagnostics, VUR/external destinations, source/binary info, download-on-missing, and missing package.
- `tests/test_cli.py`: 24 tests, including sync report failure exit code, search type/origin/alternatives output, and info binary availability.
- `tests/test_backend.py`: 11 Phase 3 backend tests still passing.
- `tests/test_config.py`: 14 Phase 2 configuration tests still passing.

The test suite uses local fixtures and mocks. It makes no network requests, runs no package builds, and does not modify the host.

### 8.2 Safe compile and installer checks

Commands:

```bash
python3 -m compileall -q letx/src letx/main.py letx/__init__.py
bash -n setup.sh
```

Results: both passed (`COMPILE_OK`).

Note: running `compileall` on the whole `letx` directory also compiles Python files inside `letx/backend/`, so the safe check targets only `letx/src` and the main package files.

### 8.3 Live adapter smoke checks

Read-only network checks were run in temporary directories with temporary configuration and `xbps_src` disabled. No host files, backend files, packages, or builds were touched.

| Run | Result |
| :--- | :--- |
| Official + VUR manager sync | `updated ('void_repo', 'vur')`, no failures or warnings, about 12.25 s. `void_repo` 14,855 binary packages; `vur` 153 source packages. `mcpelauncher` found as VUR source; `dinit` found as official binary version `dinit-0.23.0_1`; search for `dinit` returned 21 deduplicated binary/source results. |
| `blackhole-vl` external sync | `updated ('external:blackhole',)`, no failures, 120 packages, 1 warning (4 symlinked aliases skipped), about 10.23 s. |
| `osowoso` external sync | `updated ('external:osowoso',)`, no failures, 318 packages, 1 warning (110 symlinked aliases skipped), about 27.52 s. |
| `lazylinuxos` external sync | `updated ('external:lazylinuxos',)`, no failures, 305 packages, 1 warning (32 symlinked aliases skipped), about 24.70 s. |

The live checks confirm that all three adapters work against the current actual formats. They also confirm the inspected branch defaults (`OCO`, `main`, `master`) and package counts.

### 8.4 Not run or not verified

- No package installation, build, chroot operation, or backend template materialization was run.
- No live CLI sync combining all three external repositories and official+VUR in one `-Sy` invocation was run; each source was verified in separate temp configurations. Unit tests cover combined sync reporting/failure behavior.
- Python 3.11–3.13 fallback using the system `zstd` command was not run; only the Python 3.14 `compression.zstd` path was live-tested.
- GitHub API rate-limit failure behavior was tested with mocked HTTP errors, not by intentionally exhausting the live rate limit.
- No GitHub authenticated requests were tested; Let-X still uses unauthenticated access.

## 9. Limitations and Risks

1. **External symlinked package aliases are skipped.** In all three external repos, symlinked subpackage aliases are not listed or resolved. Counts observed: 110 in `oco`, 4 in `blackhole-vl`, 32 in `lazy-repo`. Handling these correctly belongs with template materialization/subpackage work in later phases.
2. **External adapter is GitHub-specific.** It supports `https://github.com/<owner>/<repository>` with `srcpkgs/`. Non-GitHub or differently structured external repositories fail sync with a clear error.
3. **Static template parsing is incomplete by design.** The parser extracts top-level assignments only. Shell variables, functions, conditionals, overrides, and dynamic expressions are not evaluated. Packages whose static `pkgname` differs from the directory or whose static `version` is missing are skipped with warnings. Dependencies are stored as raw strings for the later resolver; they are not expanded or resolved here.
4. **External sync makes many raw requests.** Each package template is fetched from `raw.githubusercontent.com` with concurrency 8. The live runs made hundreds of raw requests per repository and take tens of seconds. GitHub API requests are small (repository metadata + `srcpkgs` listing), but raw requests can still be rate-limited or fail.
5. **Official repository scope is one architecture path.** The adapter reads `current/<main.architecture>-repodata` only. Multilib, nonfree, musl, or other repository roots need separate URL/configuration design later.
6. **No cryptographic verification of official repodata.** Metadata is fetched from the configured HTTPS URL, but signatures and repository keys are not verified in this phase.
7. **Python version caveat.** Official zstd repodata uses `compression.zstd` on Python 3.14+. Older supported Python versions need the external `zstd` command. That fallback is implemented but not exercised here.
8. **No dependency resolution yet.** The `alternatives` field provides transparent priority for duplicate names, but dependency graph resolution, virtual packages, version constraints, and conditional dependencies are Phase 6 work.
9. **No template materialization to backend.** `-g` still downloads source templates to the user configuration directories. Copying to `./letx/backend/srcpkgs/`, ownership manifests, conflict handling, and rollback are Phase 5.
10. **VUR category filtering.** Packages outside `[categories] enabled` are excluded with a warning, matching the configured category list. If VUR adds a new category, the user must add it to configuration to include it.
11. **Search requires a prior sync.** Offline search needs cached indexes or legacy `packages.json`; running `-s` before `-Sy` reports the existing missing-database message.
12. **Cache size and refresh history.** The normalized official index contains thousands of package records. No historical snapshot rotation is implemented; only the most recent valid index is kept.
13. **No environment-variable or CLI override for repository selection.** Source selection and order come from configuration only.

## 10. Phase Verification and Next Step

- Repository interface, adapters, cache, priority, deduplication, binary/source separation, and validation are implemented.
- Official, VUR, and external sources were inspected live and adapters were live-smoke-tested in temporary directories.
- Invalid metadata, unavailable repositories, duplicates, priority changes, cache refresh/failure preservation, path traversal, invalid URLs, retries, and template non-execution are covered by tests.
- Atomic writes preserve previous valid data on failed refresh.
- Binary packages are never downloaded or installed by Let-X; `-g` retrieves source templates only.
- 103 `unittest` tests pass; compile and installer syntax checks pass.
- `./letx/backend/` has clean `git status` and was not modified by this phase.
- No package builds, installations, or host changes were performed.

Phase 4 is complete with the limitations above. Stop and wait for explicit approval before Phase 5.

## 11. Re-validation (2027-01-01)

- `python3 -m unittest discover -s tests`: 103 tests passed (full suite).
- `python3 -m compileall -q letx/src letx/main.py letx/__init__.py`: passed.
- `bash -n setup.sh`: passed; Python syntax compile for `setup`: passed.
- `./setup.sh --help` and `./setup --help`: exit 0.
- Repository adapter code and CLI contract were not changed by the installer rewrite; no live network checks were repeated in this review.

## 12. Addendum (2027-01-01)

- `RepositoryManager.find_source()`/`find_binary()` accept an optional repository filter so `-g <pkg> -r <repo>` can choose a non-default source repository.
- Added `-dr/--add-repo` to append a validated external GitHub repository to `[[external.repositories]]` and `-lr/--list-repo` to list repositories.
- `-g` output now says "Getting" and shows the source repository.
- `python3 -m unittest discover -s tests`: 114 tests passed; compile check passed.
