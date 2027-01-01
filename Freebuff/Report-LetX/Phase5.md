# Let-X Phase 5 — XBPS-SRC Backend Integration Report

- **Phase:** 5 — XBPS-SRC Backend Integration
- **Date:** 2026-12-31
- **Status:** Complete with notes
- **Backend root:** `./letx/backend/` (not changed)
- **Report path:** `./Freebuff/Report-LetX/Phase5.md`

## 1. Summary

Phase 5 integrates Let-X with the existing XBPS-SRC backend without replacing upstream build or dependency logic.

The implementation now:

- validates the backend path and executable;
- checks core runtime components used by `xbps-src`;
- runs `xbps-src` through a safe Python interface with argument lists, working directory, environment, timeout, stdout/stderr, and exit-code handling;
- distinguishes build-capable operations from inspection operations;
- materializes source templates into `./letx/backend/srcpkgs/<pkgname>/` as real directories;
- preserves files, patches, and permissions while rejecting unsafe symlinks;
- updates templates atomically with rollback on failure;
- tracks Let-X-owned templates and files in a JSON manifest;
- refuses to overwrite templates that are not owned by Let-X;
- removes only managed templates and their manifest entries.

No package build, installation, chroot operation, or host change was performed.

## 2. Backend Audit Used for This Phase

The existing backend remains a full `void-packages` checkout at `./letx/backend/`.

Core components preserved and checked:

- `xbps-src`
- `common/`, including `common/shlibs`, `common/options.description`, `common/scripts/parse-py-metadata.py`, and `common/xbps-src/`
- `etc/defaults.conf`, `etc/defaults.virtual`, and `etc/xbps.d/`
- `srcpkgs/`, including `srcpkgs/base-files` and `srcpkgs/xbps-triggers`

The backend root was not moved, renamed, or wrapped in an extra `void-packages/` directory.

## 3. Architecture

### 3.1 Backend boundary

`letx/src/backend.py` is the only module that starts `xbps-src`.

It provides:

- `BackendLocation(directory, executable)`
- `validate_backend(config)` for path and executable validation
- `validate_backend_components(config_or_location)` for runtime component completeness
- `audit_backend(config_or_location)` for a small audit report
- `check_backend(config)` for a boolean plus missing-component list
- `validate_xbps_args(args)` for safe argument validation
- `run_xbps_src(...)` for subprocess execution
- `BackendManager(config)` as a convenience facade
- materialization and manifest helpers

### 3.2 Subprocess execution

`run_xbps_src()` accepts:

- `args`: an argument sequence
- `runner`: optional subprocess runner for tests
- `env`: optional environment mapping
- `timeout`: optional timeout in seconds
- `stdout`, `stderr`: optional streams
- `text`: text mode flag
- `capture_output`: capture flag

It always uses an argument list with `shell=False`, sets `cwd` to the backend directory, and propagates the exit code. Negative return codes are converted to `128 + abs(code)`. Timeouts, missing files, permission errors, and OS errors become `BackendError`.

### 3.3 Operation classification

- `BUILD_TARGETS`: operations that can run build phases (`build`, `pkg`, `fetch`, `extract`, `patch`, `configure`, `check`, `install`)
- `INSPECTION_TARGETS`: operations that inspect templates or repository state (`show`, `list`, `consistency-check`, and related show targets)

`is_build_operation()` and `is_inspection_operation()` expose this classification.

## 4. Template Materialization

### 4.1 Flow

1. Validate the package name and source directory.
2. Validate the backend path and executable.
3. Validate that source symlinks do not escape the source tree.
4. Stage a copy in a temporary directory under `srcpkgs/`.
5. Copy files, directories, patches, and supporting files while preserving permissions.
6. Require a `template` or `.template` file in the staged copy.
7. If the target exists and is not owned by Let-X, fail without changing it.
8. If the target exists and is owned by Let-X, rename it to a backup, move the staged copy into place, then remove the backup.
9. Write or update the manifest entry.
10. On any failure, restore the backup and remove the staged directory.

### 4.2 Conflict rules

- An unmanaged existing template is never overwritten.
- A managed existing template can be replaced by Let-X.
- `overwrite=True` or `force=True` does not bypass the unmanaged-template protection.
- Removal is allowed only for manifest-owned templates.

### 4.3 Manifest

The default manifest path is:

```text
~/.config/letx/backend-manifest.json
```

Each entry records:

- package name
- origin
- source path
- managed file list
- creation and update timestamps

The manifest is written atomically. Missing manifests are treated as empty.

## 5. Security

Implemented protections:

1. Package names are validated against traversal and separators.
2. Source trees are scanned for symlinks that escape the source root.
3. GitHub-style symlink escapes are rejected.
4. Unmanaged templates are preserved.
5. Template materialization uses staging and rollback instead of direct writes.
6. `xbps-src` is called with an argument list and `shell=False`.
7. Timeouts are supported and converted to typed errors.
8. No template or metadata code is executed.

## 6. Changed Files

| File | Change |
| :--- | :--- |
| `letx/src/backend.py` | Added runtime component validation, audit helpers, enhanced subprocess execution, operation classification, manifest loading/saving, safe recursive copy, atomic template materialization, rollback, removal, and compatibility aliases. |
| `letx/src/cmd.py` | Added `materialize_package()` and aliases that retrieve a source template and materialize it into the backend. |
| `Freebuff/Report-LetX/Phase5.md` | This report. |

`letx/src/config.py`, `letx/src/repositories.py`, `letx/src/utility.py`, `letx/src/cli.py`, and `letx/src/output.py` were not changed in Phase 5.

## 7. Tests and Results

Existing tests still pass:

```bash
python3 -m unittest discover -s tests
```

Result: **103 tests passed**, `OK`.

Compile check:

```bash
python3 -m compileall -q letx/src letx/main.py letx/__init__.py
```

Result: passed.

Manual smoke test in a temporary directory:

- created a minimal backend with `xbps-src`;
- materialized a source template with `template`, `files/`, and `patches/`;
- verified all files were copied;
- verified the manifest recorded origin and files;
- verified an unmanaged existing template was rejected;
- verified removal deleted only the managed template and manifest entry;
- verified symlink escapes were rejected.

No real backend files, packages, builds, or host state were changed.

## 8. Limitations

1. Runtime component validation is separate from path validation so existing minimal test backends still pass.
2. Python 3.11–3.13 fallback for `zstd` is unchanged and still not live-tested.
3. Materialization does not yet invoke dependency resolution; that is Phase 6.
4. `get` still downloads to user configuration directories by default; materialization is available through the backend API and command helper.
5. No package build or `xbps-src` target was executed.

## 9. Next Step

Phase 5 is complete. Stop and wait for explicit approval before Phase 6.

## 10. Re-validation (2027-01-01)

- `python3 -m unittest discover -s tests`: 103 tests passed.
- `python3 -m compileall -q letx/src letx/main.py letx/__init__.py`: passed.
- Backend root remains `./letx/backend/`; `xbps-src` is executable and core files (`common/shlibs`, `etc/defaults.conf`, `etc/defaults.virtual`, `srcpkgs/base-files/template`) are present.
- `bash -n setup.sh`: passed; Python syntax compile for `setup`: passed; both `--help` commands exit 0.
- The installer rewrite uses the existing backend build style file `letx/backend/common/build-style/python3-pep517.sh` as its reference but does not modify backend files. No package build or real `xbps-src` operation was run.

## 11. Addendum (2027-01-01)

- Backend non-runtime components were removed: `.github` was already absent; `common/travis`, `common/container`, non-runtime `common/scripts/*`, `Manual.md`, and `README.md` were removed. Only `common/scripts/parse-py-metadata.py` remains.
- `srcpkgs/` now keeps only `base-chroot`, `base-files`, and `xbps-triggers`.
- `REQUIRED_BACKEND_COMPONENTS` now also checks `common/repo-keys` and `srcpkgs/base-chroot`.
- Backend audit reports valid; `./letx/backend/xbps-src show base-chroot` exited 0.
- `-xs <package>` maps to `pkg <package>` in `validate_xbps_args()`; before build, a locally downloaded template is materialized into `srcpkgs/`. No build was run.
- `python3 -m unittest discover -s tests`: 114 tests passed.