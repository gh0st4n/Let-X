# Let-X Phase 2 — Configuration Management Report

- **Phase:** 2 — Configuration Management
- **Date:** 2026-12-30
- **Status:** Complete with notes
- **Backend root:** `./letx/backend/` (not changed)
- **Report path:** `./Freebuff/Report-LetX/Phase2.md`

## 1. Summary

Phase 2 replaces the hardcoded configuration constants with one TOML configuration flow at `~/.config/letx/letx.conf`.

The implementation now:

- loads and validates TOML with the Python standard library `tomllib`;
- keeps internal defaults separate from user values;
- creates a default configuration only when the file is missing;
- rejects unknown fields, invalid values, unsafe URLs, and unsupported schema versions with field-level errors;
- resolves `~` and relative paths against the configuration file directory;
- resolves `xbps_src.path = "AUTO-DETECT"` to a real backend path;
- migrates files from the old `~/.config/letx/db/` directory to `~/.config/letx/conf/db/` without deleting or overwriting files;
- routes CLI, command, and utility modules through the same loader;
- unifies the project version to `1.1.0` and updates the HTTP User-Agent to match.

The Phase 2 work did not implement Phase 3 CLI options, repository adapters, the dependency resolver, or package builds.

## 2. Inputs and Prior Findings

The following sources were used:

- `Freebuff/LetX.md`, section 5 (Configuration Management) and section 14.
- `Freebuff/PROMPT/PHASE2.md`.
- `Freebuff/Report-LetX/Phase1.md` (actual Phase 1 report location; the Phase 1 prompt names `Freebuff/Report/Phase1.md`).
- Current source files in `letx/` and current documentation in `README*.md` and `vdocs/`.

Phase 1 issues addressed in this phase:

- B1: malformed and unused `letx/letx.conf`.
- B2: hardcoded URLs, paths, categories, and JSON file list.
- B3: old database path versus target path.
- B7/B8: version and User-Agent mismatches.
- B21/B22: installer directory layout and copied configuration file.
- B23: Python 3.10 versus `tomllib` compatibility.
- B24: no backend path detection or validation.

## 3. Schema Design and Reasons

The schema uses TOML sections that map to the master plan and to existing runtime behavior.

| Section | Fields | Reason |
|---|---|---|
| `[main]` | `schema_version`, `name`, `version`, `architecture` | Identify configuration schema version and project metadata. `schema_version` is separate from the tool version. |
| `[paths]` | `config_dir`, `database_dir`, `cache_dir`, `template_dir`, `external_dir` | Provide one place for all filesystem paths. `cache_dir` is new and defaults to `~/.cache/letx`. |
| `[vur]` | `enabled`, `base_url`, `api_url`, `json_files` | Preserve current VUR behavior. `json_files` keeps the four filenames configurable instead of hardcoded. |
| `[void_repo]` | `enabled`, `url` | Reserve the official Void repository source for later resolver work. |
| `[xbps_src]` | `enabled`, `path`, `command` | Keep backend configuration in one place. `path` supports `AUTO-DETECT`. |
| `[categories]` | `enabled` | Define VUR category directory names such as `core`, `extra`, and `multilib`. |
| `[[external.repositories]]` | `name`, `url`, `enabled`, `priority` | Define external repository entries with stable priority values. Each listed repository requires all four fields. |
| `[resolver]` | `enabled`, `priority`, `dependencies` | Define repository priority order and dependency types for Phase 6 without implementing the resolver now. |

The schema keeps all values optional through internal defaults. A missing file uses the internal defaults. A partial TOML file is merged with defaults. A listed `[[external.repositories]]` entry is required to contain `name`, `url`, `enabled`, and `priority` because per-entry defaults would be ambiguous.

No credentials or tokens are added to the schema. URLs with embedded credentials are rejected.

The version field in `[main]` is generated from `letx.__version__`. The CLI version source is `letx/__init__.py`. The config field is metadata and does not override the CLI version.

## 4. Configuration API

Main API in `letx/src/config.py`:

- `load_config(path=None) -> Config` (`config.py:319`): load a file and validate it. If the file is missing, return internal defaults without writing.
- `ensure_config(path=None) -> Config` (`config.py:307`): create the default configuration only when missing, then load it. Existing files are never overwritten.
- `write_default_config(path=None, overwrite=False) -> Path` (`config.py:263`): write the default TOML template. It creates the file exclusively when `overwrite` is false. Explicit overwrite uses a temporary file and atomic replace.
- `default_config_path() -> Path` (`config.py:163`): return `~/.config/letx/letx.conf`.
- `default_config_toml() -> str` (`config.py:168`): return the default TOML text.
- `migrate_legacy_database(config) -> list[Path]` (`config.py:838`): copy old database JSON files into the configured database directory.
- `ConfigError` (`config.py:87`): carries `field`, `message`, and `solution`.
- Frozen dataclasses: `Config`, `MainConfig`, `PathsConfig`, `VurConfig`, `VoidRepoConfig`, `XbpsSrcConfig`, `ExternalRepositoryConfig`, and `ResolverConfig` (`config.py:98-161`).

Module integration:

- `letx/src/utility.py:11` `ensure_dirs()` calls `ensure_config()`, creates database, cache, template, category, and external directories, then runs legacy database migration.
- `letx/src/utility.py:32` `load_json()` reads from `config.paths.database_dir`.
- `letx/src/utility.py:25,93` HTTP requests use `LetX/1.1.0`.
- `letx/src/cmd.py:12,29,83` uses `load_config()` for VUR URLs, JSON file list, template directory, and database directory.
- `letx/main.py:15-16,110` imports the single package version and catches `ConfigError` at the CLI boundary.
- `letx/src/config.py` exports the public API in `__all__`.

## 5. Validation and Error Behavior

Validation is strict and reports the field plus a recovery hint.

| Check | Behavior |
|---|---|
| Invalid TOML syntax | `ConfigError` includes the config path, parser line/column, and a request to fix the TOML or restore a backup. The file is not changed. |
| Unknown fields | Rejected with the full field path, such as `vur.unknown_key`. |
| Schema version | Only schema version `1` is accepted. Missing `schema_version` defaults to `1`. A different version reports an unsupported schema and suggests using version 1 or upgrading Let-X. |
| Boolean values | Must be TOML booleans; strings such as `"yes"` are rejected. |
| String values | Must be non-empty strings where required. |
| Lists | Must be lists of non-empty strings without duplicates. |
| URLs | Must use `http` or `https`, have a host, contain no whitespace, and contain no embedded username/password. |
| JSON filenames | Must be plain `.json` basenames without path separators. `packages.json` is required. |
| Category names | Must be safe path components without separators. |
| Repository names | Must be unique and use letters, digits, `.`, `_`, or `-`. |
| Repository priorities | Must be positive integers and unique across external repositories. |
| Resolver sources | Must use only `void_repo`, `vur`, and `external`. |
| Resolver dependency types | Must use only `depends`, `makedepends`, `hostmakedepends`, and `checkdepends`. |
| Paths | `~` is expanded. Relative paths resolve against the configuration file directory and become absolute paths. Existing non-directory targets are rejected. |
| Backend path | `AUTO-DETECT` searches the package-relative `letx/backend/` and `cwd/letx/backend/`. Explicit paths must exist as directories. |
| Backend command | Must be a plain filename. When XBPS-SRC is enabled, the command must exist in the backend directory and be executable. |
| Disabled XBPS-SRC with no detected backend | Allowed; `Config.xbps_src.path` is `None` instead of the literal `"AUTO-DETECT"`. |

Example error behavior:

```text
[ERROR] Configuration error: /tmp/.../.config/letx/letx.conf: invalid TOML: Expected ']' at the end of a table declaration (at line 1, column 6). fix the TOML syntax or restore a valid backup
```

The process exits with status 1. The invalid file stays unchanged.

## 6. Compatibility and Migration

- The old source `letx/letx.conf` was malformed Python copy. It is replaced with a valid TOML example. A test checks that the example matches the generated default template.
- Existing `~/.config/letx/letx.conf` files are never overwritten by `ensure_config()` or `load_config()`.
- Invalid existing files raise `ConfigError` and are preserved.
- The database default moves from `~/.config/letx/db/` to `~/.config/letx/conf/db/`.
- On startup, `ensure_dirs()` calls `migrate_legacy_database()`. Missing JSON files from the old directory are copied to the new directory. Existing files in the new directory are not overwritten. The old directory is not deleted.
- The template directory default remains `~/.config/letx`, so existing downloaded category folders remain in place.
- Current installer note (2027-01-01): `setup.sh` and `setup` now use the `python3-pep517` build style and require root. They do not pre-create configuration directories; `ensure_dirs()` creates the configured directories on the first command that needs configuration.
- Python requirement is raised from `>=3.10` to `>=3.11` in `pyproject.toml`, `setup.py`, `setup.sh`, and `setup`, because the implementation uses standard-library `tomllib` and adds no new dependency.
- Version `1.1.0` is now declared in `letx/__init__.py`, imported by `letx/main.py`, and used in the default config metadata and HTTP User-Agent.
- Old module constants `BASE_URL`, `API_URL`, `CONFIG_DIR`, `DB_DIR`, `CATEGORIES`, and `JSON_FILES` were removed. Internal modules were updated to use `Config` attributes. External code that imported those constants must migrate to `load_config()`.

## 7. Changed Files

The project root was already dirty before Phase 2. The list below describes changes made in this phase.

| File | Change |
|---|---|
| `letx/src/config.py` | Replaced hardcoded constants with schema, loader, validation, defaults, backend detection, and migration. |
| `letx/__init__.py` | Unified version to `1.1.0`. |
| `letx/main.py` | Uses package version, catches `ConfigError`, and routes commands through config-aware utilities. |
| `letx/src/cmd.py` | Uses `load_config()` for VUR URLs, JSON filenames, database directory, and template directory. |
| `letx/src/utility.py` | Uses config paths and migration in `ensure_dirs()`, loads JSON from configured database dir, and uses versioned User-Agent. |
| `letx/letx.conf` | Replaced malformed content with valid default TOML example. |
| `pyproject.toml` | Raised `requires-python` to `>=3.11`. |
| `setup.py` | Raised `python_requires` to `>=3.11`. |
| `setup.sh` | Raised Python requirement in Phase 2; later replaced by the PEP 517 installer that requires root. The current scripts do not pre-create configuration directories. |
| `README.md`, `README-ID.md` | Documented TOML configuration, new paths, migration, and Python requirement. |
| `vdocs/EN/USER.md`, `vdocs/ID/USER.md` | Updated database path, configuration directory layout, and migration behavior. |
| `vdocs/EN/DEV.md`, `vdocs/ID/DEV.md` | Updated config module role, API, path rules, version requirement, and removed plaintext token advice. |
| `tests/test_config.py` | Added 14 configuration tests using `unittest`, runnable without installing `pytest`. |
| `Freebuff/Report-LetX/Phase2.md` | This report. |

## 8. Tests and Results

### 8.1 Configuration tests

Command:

```bash
python3 -m unittest tests.test_config -v
```

Result: **14 tests passed** (`Ran 14 tests in 0.010s`, `OK`).

Covered cases:

- default file creation and TOML validity;
- missing file returns defaults without writing;
- `ensure_config()` does not overwrite an existing file;
- explicit `write_default_config()` refuses overwrite by default;
- relative paths resolve against the config file directory;
- `~` expansion;
- `AUTO-DETECT` resolves to a real backend path;
- missing explicit backend reports `xbps_src.path`;
- invalid TOML reports path and solution;
- unknown field rejection;
- invalid booleans, URLs, credentials, JSON filenames, paths, categories, resolver values, and repository priorities;
- unsupported schema version rejection;
- legacy database copy without deleting old files or overwriting new files;
- `ensure_dirs()` creates configured directories and migrates old data in a temporary HOME;
- example `letx/letx.conf` equals the generated default template.

### 8.2 Safe integration checks

Commands:

```bash
python3 -m compileall -q letx tests
bash -n setup.sh
python3 -m letx.main --version
```

Results:

- `compileall`: passed.
- `bash -n setup.sh`: passed.
- `letx --version`: `Let-X 1.1.0`.

Temporary HOME smoke checks:

1. **Default initialization from `letx search dinit`:**
   - Created `~/.config/letx/letx.conf`, `~/.config/letx/conf/db/`, `~/.cache/letx/`, `~/.config/letx/add-pkgs/`, and category directories.
   - Printed the expected missing-database message and exited 1 because `packages.json` did not exist yet.
   - Generated config began with schema version 1 and version `1.1.0`.

2. **Legacy migration from `~/.config/letx/db/packages.json`:**
   - Copied `packages.json` to `~/.config/letx/conf/db/packages.json`.
   - Kept the old file.
   - `letx search dinit` found the migrated package and exited 0.

3. **Malformed configuration:**
   - `letx search dinit` exited 1 with a `Configuration error`.
   - The malformed file content stayed unchanged.

### 8.3 Tests not run

`tests/test_cmd.py` and `tests/test_utility.py` still import `pytest`. `pytest` is not installed in this environment:

```text
ModuleNotFoundError: No module named 'pytest'
```

No dependencies were installed. No package builds were run. No network calls were made by the test suite.

## 9. Remaining Risks and Limitations

1. **Python 3.10 support removed.** The project now requires Python 3.11+ to use `tomllib` without adding `tomli`. If Python 3.10 support is required later, add a tested fallback and declare the conditional dependency.
2. **Strict unknown-field validation.** Forward-compatible fields require a schema version update. Hand-edited configs with extra keys will fail until the key is removed or supported.
3. **Backend auto-detection is limited.** It checks the package-relative `letx/backend/` and `cwd/letx/backend/`. Other layouts need an explicit `xbps_src.path`.
4. **No real XBPS-SRC execution.** Phase 2 validates the backend path, command file, and executable bit, but does not run `xbps-src`. Runtime integration belongs to Phase 5.
5. **Migration is copy-only.** Old JSON database files are copied and preserved. The old directory remains and must be removed manually if desired. Only JSON files are migrated; template directories use the unchanged default path.
6. **Cache directory unused yet.** `~/.cache/letx` is created and configured but current commands do not use it.
7. **External repository and resolver configuration is schema-only.** Phase 2 validates entries and priorities, but repository adapters and resolution logic are not implemented.
8. **Existing pytest tests not run.** The 5 existing tests were not executable because `pytest` is missing. New config tests ran under `unittest`.
9. **`main.version` can be set in config.** The CLI version comes from `letx/__init__.py`; the config field is metadata. Future schema work can decide whether to remove it or tie it more tightly to package metadata.
10. **No credential support.** URLs with embedded credentials are rejected. Authenticated repository support needs a separate secure design.

## 10. Phase Verification and Next Step

- Schema and defaults are defined in one module.
- All project modules use `load_config()` or `ensure_config()`.
- Missing, corrupt, invalid, unknown-field, and schema-version cases are handled.
- `AUTO-DETECT` becomes an absolute backend path and is never stored as a literal for subprocess use.
- Migration preserves old files and avoids overwriting new files.
- Configuration tests pass, and safe CLI checks behaved as expected.
- No Phase 3 CLI changes were made beyond catching configuration errors.
- No package build or host change was performed.

Phase 2 is complete with the limitations above. Stop and wait for explicit approval before Phase 3.

## 11. Re-validation (2027-01-01)

- `python3 -m unittest discover -s tests`: 103 tests passed (the full suite now uses `unittest`; the earlier `pytest` limitation no longer applies).
- `python3 -m compileall -q letx/src letx/main.py letx/__init__.py`: passed.
- `bash -n setup.sh`: passed; Python syntax compile for `setup`: passed.
- `./setup.sh --help` and `./setup --help`: exit 0.
- Current installer scripts (`setup.sh`, `setup`) use `python3 -m build --no-isolation --wheel` and `python3 -m installer --destdir / --no-compile-bytecode`, require root, and re-run through `sudo` when started as a normal user. Actual installation was not executed.

## 12. Addendum (2027-01-01)

- Default configuration path moved from `~/.config/letx/letx.conf` to `~/.config/letx/conf/letx.conf`. `migrate_legacy_config()` moves the old file when the new path is absent.
- Default content remains generated by `DEFAULT_CONFIG_TEMPLATE` in `letx/src/config.py`; `letx/letx.conf` is a sample kept equal by test.
- Added `parse_external_repository_spec()` and `append_external_repository()` for `-dr/--add-repo`.
- `python3 -m unittest discover -s tests`: 114 tests passed; compile check passed.
