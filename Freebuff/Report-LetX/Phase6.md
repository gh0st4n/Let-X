# Let-X Phase 6 — Dependency Resolver Report

- **Phase:** 6 — Dependency Resolver
- **Date:** 2026-12-31
- **Status:** Complete with notes
- **Report path:** `./Freebuff/Report-LetX/Phase6.md`

## 1. Summary

Phase 6 adds a static dependency resolver for Let-X. It discovers dependencies from repository metadata and template fields, resolves them using configured repository priority, builds a dependency graph, detects cycles, reports missing dependencies, and produces a dry-run plan.

No template is executed. No package is built, downloaded, or installed.

## 2. Architecture

New module:

- `letx/src/resolver.py`: dependency parsing, resolution, graph building, cycle detection, plan rendering
- `letx/src/dependencies.py`: compatibility alias for alternate import names

Integration:

- `letx/src/cmd.py`: `resolve_dependencies()` and `dependency_plan()` helpers

## 3. Dependency Sources

The resolver reads static metadata only:

- VUR records: `metadata.depends`, `makedepends`, `hostmakedepends`, `checkdepends`
- External GitHub records: normalized dependency strings from template fields
- Official binary records: `metadata.run_depends`

Supported dependency types:

- `depends`
- `makedepends`
- `hostmakedepends`
- `checkdepends`

The active dependency types follow `[resolver] dependencies` from configuration when enabled.

## 4. Resolution Behavior

For each package:

1. Resolve the root package through repository priority.
2. Parse its dependency entries into normalized requirements.
3. Resolve each dependency name using `RepositoryManager.exact_matches()`.
4. Prefer lower repository priority; prefer binary packages over source packages at the same priority.
5. Recurse into resolved packages.
6. Record missing dependencies.
7. Detect cycles.
8. Produce a deterministic resolution order.

## 5. Data Structures

- `DependencyRequirement`: one dependency entry, including name, constraint, type, raw text, and optional flag
- `DependencyEdge`: source, dependency, resolution status, resolved package details
- `DependencyPlan`: root, packages, requirements, edges, order, cycles, missing dependencies, binary/source lists, notes
- `DependencyResolver`: reusable resolver class

## 6. Security and Safety

- Templates and metadata are parsed as text only.
- No shell command is generated from dependency data.
- Dependency names are validated before repository lookup.
- Cycle detection prevents infinite recursion.
- Depth is bounded.
- Missing dependencies are reported instead of causing crashes.

## 7. Changed Files

| File | Change |
| :--- | :--- |
| `letx/src/resolver.py` | Added dependency parsing, resolution, graph, cycle detection, and plan rendering. |
| `letx/src/dependencies.py` | Added compatibility alias module. |
| `letx/src/cmd.py` | Added `resolve_dependencies()` and `dependency_plan()` helpers. |
| `Freebuff/Report-LetX/Phase6.md` | This report. |

## 8. Tests and Results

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

Manual smoke test:

- created in-memory repository records;
- resolved a source package with binary and source dependencies;
- detected a cycle;
- reported no missing dependencies;
- separated binary and source packages;
- rendered a readable plan.

No network access, repository sync, build, or installation was performed.

## 9. Limitations

1. Conditional XBPS dependencies are only partially handled.
2. Version constraints are recorded but not evaluated against installed versions.
3. The resolver uses repository metadata and does not parse arbitrary local template files unless they are represented in cached records.
4. Build order is a topological approximation; XBPS-SRC remains the authority for actual build ordering.
5. No CLI flag for dependency dry-run has been added yet.

## 10. Next Step

Phase 6 is complete. Stop and wait for explicit approval before Phase 7.

## 11. Re-validation (2027-01-01)

- `python3 -m unittest discover -s tests`: 103 tests passed.
- `python3 -m compileall -q letx/src letx/main.py letx/__init__.py`: passed.
- `bash -n setup.sh`: passed; Python syntax compile for `setup`: passed; both `--help` commands exit 0.
- Resolver behavior and limitations from this phase are unchanged.