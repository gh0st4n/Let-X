# Let-X Phase 3 — CLI Restructuring Report

- **Phase:** 3 — CLI Restructuring
- **Date:** 2026-12-30
- **Status:** Complete with notes
- **Backend root:** `./letx/backend/` (not changed)
- **Report path:** `./Freebuff/Report-LetX/Phase3.md`

## 1. Summary

Phase 3 replaces the subcommand-only CLI with the option-based contract in the master plan and Phase 3 prompt.

The implementation now:

- supports `-g/--get`, `-s/--search`, `-Sy/--Sync`, `-i/--info`, `-l/--list`, `-xs/--xbps-src`, `-v/--version`, and `-h/--help`;
- translates legacy `get`, `search`, `update`, and `info` subcommands before parsing;
- rejects conflicting actions and invalid arguments with exit code 2;
- separates argument parsing and dispatch (`cli.py`), business logic (`cmd.py`), output (`output.py`), backend execution (`backend.py`), and error/exit-code types (`errors.py`);
- adds package/category/repository listing through `-l/--list`;
- forwards supported `xbps-src` operations through an argument-list subprocess with `shell=False`;
- validates the backend path, executable, and forwarded operations;
- uses defined exit codes for success, runtime/configuration errors, usage errors, and backend setup errors;
- converts the existing `pytest` tests to `unittest` and adds CLI and backend tests.

Phase 3 does not implement repository adapters, atomic database updates, backend template materialization, dependency resolution, or package builds.

## 2. Inputs and Prior Findings

The following sources were used:

- `Freebuff/LetX.md`, sections 4 (CLI Restructuring), 7 (XBPS-SRC Backend Integration), 12 (Security & Code Quality), and 14 (Phase 3).
- `Freebuff/PROMPT/PHASE3.md`.
- `Freebuff/Report-LetX/Phase2.md`.
- `Freebuff/Report-LetX/Phase1.md`, especially the CLI section that identified:
  - missing short/long options;
  - multi-character `-Sy` and `-xs` options needing explicit tests;
  - no handling for legacy `update <pkg>`;
  - no conflict validation;
  - wildcard imports and unused imports in `main.py`;
  - no `list` or `xbps-src` integration.
- Actual source files in `letx/` and backend `./letx/backend/xbps-src` usage text.

## 3. Command Contract

### 3.1 Options and behavior

| Option | Argument | Behavior | Legacy equivalent |
| :--- | :--- | :--- | :--- |
| `-g`, `--get` | `PACKAGE` | Retrieve package template, files, and patches. | `letx get <pkg>` |
| `-s`, `--search` | `QUERY` | Search local `packages.json` by name, description, or category. | `letx search <query>` |
| `-Sy`, `--Sync` | none | Synchronize configured VUR JSON files into the local database. | `letx update` |
| `-i`, `--info` | `PACKAGE` | Show package metadata and parsed template fields. Downloads the template first if missing. | `letx info <pkg>` |
| `-l`, `--list` | optional `SELECTOR` | No selector or `all`: list all packages. Category name: list packages in that category. `repos` or `repositories`: list configured VUR, official Void, and external repositories. | none |
| `-xs`, `--xbps-src` | `OPERATION [ARGS...]` | Validate and forward a supported operation to the configured `xbps-src` executable. | none |
| `-v`, `--version` | none | Print `Let-X <version>` and exit 0. | same |
| `-h`, `--help` | none | Print help and exit 0. | same |

Examples:

```bash
letx -g dinit
letx --get dinit
letx -s browser
letx --Sync
letx -i calamares
letx -l
letx -l core
letx -l repos
letx -xs chroot
letx -xs show mcpelauncher
letx -xs pkg mcpelauncher
letx -v
letx -h
```

### 3.2 Syntax decisions and compatibility

1. **Multi-character short options.** `-Sy` and `-xs` work as exact option strings with `argparse`. The long forms are `--Sync` (capital `S`) and `--xbps-src` (lowercase). Tests cover both short and long forms.
2. **Legacy package update.** The target contract has no separate package-update option. Legacy `letx update <pkg>` had the same behavior as `letx get <pkg>`, so it is translated to `--get <pkg>`. Legacy `letx update` without a package is translated to `--Sync`. Legacy `letx update one two` is rejected with exit code 2.
3. **Command conflicts.** Only one action option may be used at a time. For example, `letx -g foo -s bar` and `letx -Sy -i foo` fail with exit code 2 and an error that names the conflicting options. `-h` and `-v` keep standard `argparse` early-exit behavior.
4. **`-xs/--xbps-src` remainder.** Everything after `-xs` or `--xbps-src` belongs to the backend operation. Therefore `letx -xs pkg mcpelauncher -q` forwards `("pkg", "mcpelauncher", "-q")`. Let-X actions placed after `-xs` are also forwarded as backend arguments, not parsed as Let-X actions. Because the first forwarded argument must be a supported operation, `xbps-src` options must be placed after the operation; the prompt examples use that form.
5. **List selectors.** `-l` without a selector lists all packages. `-l core`, `-l extra`, and `-l multilib` match configured categories. `-l repos` and `-l repositories` list configured repositories. `repos` and `repositories` are reserved selector names.
6. **Package-name validation.** `-g` and `-i` reject empty names, NUL bytes, whitespace, path separators, leading `-`, and `.`/`..`. Search queries are allowed to contain spaces and special characters but must not be empty or contain NUL bytes.
7. **No arguments.** `letx` with no arguments prints help and exits 0, preserving the previous behavior.

## 4. Exit Codes

Defined in `letx/src/errors.py` and applied at the CLI boundary in `letx/src/cli.py`.

| Code | Meaning |
| :--- | :--- |
| `0` | Success. Search with no matches still exits 0, matching previous behavior. |
| `1` | Runtime or configuration error, such as a missing database, invalid JSON, network failure, missing package, or invalid TOML configuration. |
| `2` | Invalid command-line usage, missing option argument, invalid package name, unsupported `xbps-src` operation, or conflicting actions. |
| `3` | `xbps-src` backend disabled, missing path, missing executable, non-executable command, or subprocess start failure. |
| other nonzero | Exit code returned by `xbps-src` after it ran. Negative signal codes become `128 + signal`. |
| `130` | Keyboard interrupt. |

Argparse-generated usage errors already use exit code 2; the CLI returns that code after catching `SystemExit`. Configuration errors keep the Phase 2 exit code 1.

## 5. Module Architecture and Changed Files

### 5.1 Responsibilities

| Module | Responsibility |
| :--- | :--- |
| `letx/main.py` | Thin entry point. Calls `run_cli()` and exits with its return code. No parser or business logic. |
| `letx/src/cli.py` | Builds the `argparse` parser, translates legacy subcommands, converts parsed values into one `CommandRequest`, validates conflicts/arguments, dispatches, and maps errors to exit codes. |
| `letx/src/cmd.py` | Business logic only. Returns data or raises typed errors; does not print. |
| `letx/src/output.py` | Renders search results, package tables, package info, repository tables, status messages, and backend failure messages. |
| `letx/src/backend.py` | Validates the configured backend location and supported operations. Runs `subprocess.run` with an argument list. |
| `letx/src/errors.py` | Defines `LetxError`, `CommandError`, `UsageError`, `BackendError`, and exit-code constants. |
| `letx/src/utility.py` | Network requests, GitHub directory download, JSON loading, template parsing, and directory setup. Raises `CommandError` instead of calling `sys.exit`. |
| `letx/src/config.py` | Phase 2 configuration loader/validator. Not changed in Phase 3. |

### 5.2 Changed files

| File | Change |
| :--- | :--- |
| `letx/src/cli.py` | New parser, legacy translation, conflict validation, command request model, dispatch, and exit-code handling. |
| `letx/src/output.py` | New output rendering for get, sync, search, info, list, repositories, and backend failures. |
| `letx/src/backend.py` | New safe `xbps-src` validation and forwarding boundary. |
| `letx/src/errors.py` | New error types and exit-code constants. |
| `letx/main.py` | Replaced parser/dispatch code with thin `run_cli()` wrapper. |
| `letx/src/cmd.py` | Refactored to business-logic functions returning data: `sync_database()`, `update_package()`, `get_package()`, `search_packages()`, `list_packages()`, `list_repositories()`, `get_package_info()`, `forward_xbps_src()`. Removed printing and `sys.exit`. |
| `letx/src/utility.py` | Replaced `print` plus `sys.exit` error paths in `fetch_url()`, `load_json()`, and `download_github_dir()` with `CommandError`. Updated the missing-database hint to `letx -Sy`. |
| `tests/test_cli.py` | New `unittest` CLI tests. |
| `tests/test_backend.py` | New `unittest` backend/subprocess tests. |
| `tests/test_cmd.py` | Converted from `pytest` to `unittest`; tests new business-logic functions, list filtering, repository ordering, and missing-package errors. |
| `tests/test_utility.py` | Converted from `pytest` to `unittest`. |
| `README.md`, `README-ID.md` | Updated quick-start commands and feature note. |
| `vdocs/EN/USER.md`, `vdocs/ID/USER.md` | Updated workflows, command tables, list/xbps-src usage, and exit codes. |
| `vdocs/EN/DEV.md`, `vdocs/ID/DEV.md` | Updated architecture, module table, CLI/exit-code contract, subprocess security, project structure, and test commands. |
| `Freebuff/Report-LetX/Phase3.md` | This report. |

`letx/src/config.py`, `letx/letx.conf`, `pyproject.toml`, `setup.py`, `setup.sh`, and `letx/__init__.py` were not changed in Phase 3.

## 6. Compatibility Notes

- Legacy commands remain accepted:
  - `letx get <pkg>` -> `letx --get <pkg>`
  - `letx search <query>` -> `letx --search <query>`
  - `letx info <pkg>` -> `letx --info <pkg>`
  - `letx update` -> `letx --Sync`
  - `letx update <pkg>` -> `letx --get <pkg>`
- Existing output messages for get, sync, search, and info are preserved in the new output module, with one wording change: the automatic info download notice is printed after the download completes instead of before it.
- Search with no matches still exits 0 and prints `No packages match '<query>'.`.
- Missing database and network errors still exit 1, now through `CommandError` instead of `sys.exit` inside utility functions.
- **Python API change:** `letx.src.cmd.cmd_*` functions were replaced by data-returning functions. Any external code importing `cmd_get()`, `cmd_search()`, `cmd_update_db()`, or `cmd_update_pkg()` must use the new names or the CLI. The developer documentation now lists the new functions.
- Configuration behavior from Phase 2 is unchanged: commands still call `ensure_dirs()`, which creates the default config only when missing and migrates legacy database files. `-xs` loads configuration and validates the backend without creating Let-X directories.

## 7. Subprocess Security

The `-xs/--xbps-src` path in `letx/src/backend.py` enforces the Phase 3 security rules:

1. **Argument-list execution.** `subprocess.run` receives a list: `[str(executable), *arguments]`. There is no shell string construction and no `shell=True`. The call explicitly sets `shell=False` and `check=False`.
2. **Backend path validation.**
   - `xbps_src.enabled` must be true.
   - `xbps_src.path` must not be `None` and must be an existing directory. Phase 2 resolves `AUTO-DETECT` to a real path before this point; the literal `AUTO-DETECT` is never passed to a subprocess.
   - `xbps_src.command` must be a plain file name with no `/` or `\` and not `.` or `..`.
   - The command file must exist in the backend directory and have the executable bit.
3. **Operation allowlist.** The first forwarded argument must be a supported operation. Supported operations in Phase 3:
   - inspection: `show`, `show-avail`, `show-build-deps`, `show-check-deps`, `show-deps`, `show-files`, `show-hostmakedepends`, `show-local-updates`, `show-makedepends`, `show-options`, `show-repo-updates`, `show-shlib-provides`, `show-shlib-requires`, `show-sys-updates`, `show-var`, `list`, `sort-dependencies`, `consistency-check`, `update-check`;
   - source/build stages: `fetch`, `extract`, `patch`, `configure`, `build`, `check`, `install`, `pkg`;
   - chroot: `chroot`.
4. **Rejected targets.** Destructive or maintenance targets such as `clean`, `remove`, `remove-autodeps`, `purge-distfiles`, `zap`, `bootstrap`, `binary-bootstrap`, `bootstrap-update`, `update-sys`, `update-bulk`, `update-local`, and `update-hash-cache` are rejected with exit code 2 until a later phase defines a policy for them.
5. **Argument validation.**
   - Arguments must be a sequence of strings; a plain string/bytes value is rejected.
   - Empty arguments and NUL bytes are rejected.
   - Operations other than `chroot`, `list`, `consistency-check`, `show-local-updates`, `show-repo-updates`, and `show-sys-updates` require at least one argument.
   - Spaces, quotes, semicolons, `$()`, and other characters remain separate list elements and are not interpreted by a shell.
6. **No implicit execution.** Nothing runs `xbps-src` except an explicit `-xs/--xbps-src` action. `get` does not build or install.
7. **Output and exit code.** `subprocess.run` inherits stdout/stderr, so backend output is not hidden. The CLI prints a failure summary to stderr when the backend returns nonzero and returns the backend exit code. It does not print a success message for backend operations.
8. **Startup failures.** `FileNotFoundError`, `PermissionError`, and other `OSError` failures raise `BackendError` with exit code 3.

## 8. Tests and Results

### 8.1 Unit test suite

Command:

```bash
python3 -m unittest discover -s tests -v
```

Result: **56 tests passed** (`Ran 56 tests in 0.094s`, `OK`).

Breakdown:

- `tests/test_cli.py`: 21 tests covering:
  - `-h`/`--help` and `-v`/`--version`;
  - no-argument help;
  - short and long forms of `-g/--get`, `-s/--search`, `-Sy/--Sync`, `-i/--info`, `-l/--list`, and `-xs/--xbps-src`;
  - list package and repository selectors;
  - xbps-src forwarding of `show`, `chroot`, `pkg`, and options after the operation;
  - spaces and special characters preserved in forwarded arguments;
  - nonzero backend exit code propagation;
  - missing and invalid arguments, including empty names, path traversal, unsupported targets, missing operation arguments, empty arguments, and NUL bytes;
  - conflicting action combinations;
  - exit codes 0, 1, 2, 3, 7, and 130;
  - configuration and backend error paths;
  - disabled backend and missing backend path without starting a subprocess;
  - legacy subcommands and legacy `update <pkg>`.
- `tests/test_backend.py`: 11 tests covering:
  - backend location validation;
  - argument validation and special-character preservation;
  - mocked `subprocess.run` call shape (`argument list`, `cwd`, `shell=False`, `check=False`);
  - exit code and signal conversion;
  - disabled backend, missing executable, non-executable command, missing directory, and startup `OSError`.
- `tests/test_cmd.py`: 7 tests covering search, list filtering, unknown category, repository ordering/status, and missing package errors.
- `tests/test_config.py`: 14 Phase 2 configuration tests, still passing.
- `tests/test_utility.py`: 3 utility tests, still passing.

The tests use mocks for network and subprocess. They do not run package builds or modify the host.

### 8.2 Safe integration checks

Commands:

```bash
python3 -m compileall -q letx
bash -n setup.sh
```

Results: both passed (`COMPILE_OK`).

Temporary-HOME CLI smoke checks:

1. `python3 -m letx.main -h` — exit 0; help shows all options, examples, and legacy-command note.
2. `python3 -m letx.main --version` — exit 0; prints `Let-X 1.1.0`.
3. `python3 -m letx.main -g` — exit 2 with argparse error.
4. `python3 -m letx.main -xs zap` — exit 2 with unsupported-operation message listing supported targets.
5. `HOME=<temp> python3 -m letx.main -l repos` — exit 0; lists `vur`, `void_repo`, `osowoso`, `event-horizon-vl`, and `lazylinuxos`.
6. `HOME=<temp> python3 -m letx.main -l core` with no database — exit 1 with `Database 'packages.json' not found. Run 'letx -Sy' first.`
7. `HOME=<temp>` with `xbps_src.enabled = false`, then `python3 -m letx.main -xs show mcpelauncher` — exit 3 with `xbps-src backend is disabled in configuration`; no subprocess was started.

### 8.3 Not run or not verified

- No package build, install, or chroot operation was run.
- Forwarding was verified with mocks, not with a real `xbps-src` operation against a valid package template.
- Network operations (`-Sy`, `get`, `info` auto-download) were verified only with mocks and the existing tests; no live VUR or GitHub download was validating this phase. A temporary-HOME smoke list had no database and failed as expected.
- List output with a real populated VUR database was not checked against live data. Repository listing was checked with the default configuration only.
- The generated backend directories from a non-build `show` smoke check were removed; `git -C letx/backend status` was verified clean afterward.

## 9. Remaining Issues and Risks

1. **Supported xbps-src subset.** Phase 3 intentionally supports inspection, source/build stages, and `chroot`, while rejecting destructive maintenance targets. Phase 5 should define and test the full backend operation policy.
2. **xbps-src options must follow the operation.** Because `-xs` captures the remainder and validates the first item as an operation, `letx -xs -q pkg foo` is rejected. `letx -xs pkg foo -q` is accepted because `xbps-src` handles option ordering. Supporting leading backend options requires a dedicated parser in Phase 5.
3. **No real backend execution test.** `subprocess.run` is mocked. A real `xbps-src` invocation needs Phase 5 validation and explicit permission before running builds.
4. **Synchronize is not yet atomic.** `sync_database()` still writes downloaded JSON files directly and does not validate JSON content before replacing files. Atomic updates and failure preservation belong to Phase 4.
5. **List requires a local database for packages.** `-l` and category selectors read `packages.json`; they require `letx -Sy` first. `-l repos` uses configuration only.
6. **No dependency resolution or materialization.** `get` still downloads to `~/.config/letx/<path>` and does not copy templates into `./letx/backend/srcpkgs/` or resolve dependencies. This is Phase 5/6 scope.
7. **Python API changed.** Old `cmd_*` function names were replaced by data-returning functions. External Python callers must migrate; the CLI contract is preserved.
8. **Reserved list selectors.** A configured category named `repos` or `repositories` cannot be listed through `-l <name>` because those names select repository listing. This is unlikely with current category names (`core`, `extra`, `multilib`).
9. **Legacy `update <pkg>` behavior.** It maps to `--get <pkg>`, which is the closest existing behavior. If package update later gains separate semantics, the mapping should be revisited.
10. **No Phase 4 work started.** Repository adapters, official binary repository checks, external repository formats, and priority-aware search were not implemented.

## 10. Phase Verification and Next Step

- All target options parse and dispatch consistently.
- Legacy subcommands are preserved where compatible.
- Missing/invalid arguments and conflicting actions produce clear errors and exit code 2.
- Exit codes are documented and covered by tests.
- Business logic, output, parsing, and backend execution are separated.
- Configuration from Phase 2 is used by all commands.
- `xbps-src` forwarding uses an argument list, no shell, backend validation, operation allowlist, and exit-code propagation.
- 56 `unittest` tests pass; safe CLI smoke checks pass.
- `./letx/backend/` has clean `git status` and was not modified by this phase.
- No package builds or host changes were performed.

Phase 3 is complete with the limitations above. Stop and wait for explicit approval before Phase 4.

## 11. Re-validation (2027-01-01)

- `python3 -m unittest discover -s tests`: 103 tests passed (full suite).
- `python3 -m compileall -q letx/src letx/main.py letx/__init__.py`: passed.
- `PYTHONPATH=. python3 letx/main.py --help`: exit 0; `PYTHONPATH=. python3 letx/main.py --version`: `Let-X 1.1.0`, exit 0.
- `bash -n setup.sh`: passed; Python syntax compile for `setup`: passed.
- `./setup.sh --help` and `./setup --help`: exit 0.
- The CLI contract from this phase is unchanged.

## 9. Addendum (2027-01-01)

- Legacy subcommands `get`, `search`, `update`, and `info` were removed; option-only CLI is enforced.
- Added `-r/--repo` (only with `-g/--get`), `-dr/--add-repo`, and `-lr/--list-repo`.
- `-xs <package>` now maps to `pkg <package>`; explicit operations remain accepted.
- `-g` output now says "Getting" and shows the source repository.
- `python3 -m unittest discover -s tests`: 114 tests passed; compile check and `--help`/`--version` smoke checks passed.
