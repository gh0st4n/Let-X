# Let-X User Guide

Let-X is a lightweight CLI (Command Line Interface) tool designed as a helper for the Void User Repository (VUR). It searches official Void binary metadata, VUR source templates, and configured external source repositories, shows package information, and downloads source templates.

## Installation

System-wide installation uses the `python3-pep517` build style and requires root. Run one of these commands from the repository root:

```bash
./setup.sh
./setup
```

You can also install directly from GitHub without cloning the repository:
```bash
curl -fsSL https://raw.githubusercontent.com/gh0st4n/Let-X/main/setup.sh | sudo sh
```

If you run the script as a normal user, it asks for your password through `sudo` and re-runs itself as root. The script builds a wheel with `python3 -m build --no-isolation --wheel` and installs it with `python3 -m installer --destdir / --no-compile-bytecode`. It also installs the static `xbps-src` backend to `/usr/share/letx/backend` with the core templates `srcpkgs/xbps-triggers`, `srcpkgs/base-files`, and `srcpkgs/base-chroot`. On first use, Let-X prepares a writable static backend copy at `~/.local/share/letx/backend`. Build runtime data (`hostdir/` and `masterdir-<arch>/`) is stored under `~/.config/letx/conf/`. The piped installer downloads the source archive to a temporary directory, extracts it, and runs the same Python installer.

Requirements:
- Void Linux or a compatible XBPS distribution.
- Python 3.11 or newer.
- `python3-build`, `python3-installer`, `python3-setuptools`, and `python3-wheel`. The script installs missing packages with `xbps-install -Sy` when `xbps-install` is available.

Both scripts accept `--install` (default), `--uninstall`, `--clean-config` (with `--uninstall`), and `--help`.

## Workflow Overview

Understanding how Let-X works will help you use it efficiently. Here is the typical workflow from your terminal:

```text
  [ User ]
     │
     ├─▶ 1. letx -Sy            ──▶ Syncs VUR JSON to ~/.config/letx/conf/db/ and
     │                               caches repository indexes in ~/.cache/letx/repositories/
     │
     ├─▶ 2. letx -s <query>     ──▶ Searches LOCAL cached metadata (offline). Shows TYPE and ORIGIN.
     │
     ├─▶ 3. letx -i <pkg>       ──▶ Displays source or binary details.
     │                               (Downloads the source template if you don't have it yet)
     │
     └─▶ 4. letx -g <pkg>       ──▶ Downloads a SOURCE template + supporting folders
                                     (files/, patches/, INSTALL) from VUR or an external repo.
```

## Command Cheat Sheet

Here is a quick reference for the available options:

| Option | Description | Requires Internet? |
| :--- | :--- | :---: |
| `letx -Sy` / `letx --Sync` | Refresh metadata for all enabled repositories: VUR JSON, official Void binary repodata, and external source repositories. | ✅ Yes |
| `letx -s <query>` / `letx --search <query>` | Search cached packages by name, description, or category. Results show package type and origin. | ❌ No (Uses local cache) |
| `letx -i <package>` / `letx --info <package>` | Show detailed metadata and dependencies for a source template or a binary package. | ⚠️ Only if a source template is missing |
| `letx -g <package>` / `letx --get <package>` | Download a source template and supporting files to your local config. Shows the source repository. Binary packages are not downloaded. | ✅ Yes |
| `letx -g <package> -r <repo>` / `letx --get <package> --repo <repo>` | Download from a specific source repository (`vur` or an external repository name). | ✅ Yes |
| `letx -l [category\|repos]` / `letx --list [category\|repos]` | List cached packages with type/origin, one VUR category, or configured repositories. | ❌ No |
| `letx -lr` / `letx --list-repo` | List configured repositories. | ❌ No |
| `letx -dr <repo>` / `letx --add-repo <repo>` | Add an external GitHub repository as `URL` or `NAME=URL`. | ❌ No |
| `letx -xs <operation> [args]` / `letx --xbps-src <operation> [args]` | Forward a supported operation to the configured `xbps-src` backend. | Depends on operation |
| `letx -xs <package>` / `letx --xbps-src <package>` | Build a package with `xbps-src` (shorthand for `-xs pkg <package>`). | Depends on operation |
| `letx -v` / `letx --version` | Show the Let-X version. | ❌ No |
| `letx -h` / `letx --help` | Show help. | ❌ No |

Legacy subcommands `get`, `search`, `update`, and `info` are removed. Use the option form instead.

## Detailed Usage

### 1. Synchronize Repository Metadata
Before using other features for the first time, you must sync repository metadata.
```bash
letx -Sy
```
**What happens?**
Let-X fetches metadata from each enabled repository. VUR files (`packages.json`, `search.json`, `index.json`, `categories.json`) are stored in `~/.config/letx/conf/db/`. Normalized indexes for the official Void repository, VUR, and external repositories are stored in `~/.cache/letx/repositories/`. If a repository is offline or returns invalid data, its previous cached index stays intact and the command exits with code 1.

### 2. Search Packages
Search for a package by its name, description, or category.
```bash
letx -s browser
```
**What happens?**
It scans the local cached repository indexes. It does not make network requests. The table shows `TYPE` (`binary` or `source`) and `ORIGIN` (`official`, `vur`, or `external:<repository>`). A package can appear as a binary package and as a source template. If the same source name exists in several repositories, the highest-priority source is shown and lower-priority origins are listed as alternatives.

### 3. Show Package Information
Display detailed information about a specific package, including its dependencies and build styles.
```bash
letx -i zen-browser
```
**What happens?**
It looks for the package candidates in the cached indexes and shows the package type, origin, repository, and alternatives. For a source template, it reads the template from `~/.config/letx/<category>/<package>/template` (VUR) or `~/.config/letx/add-pkgs/<repository>/<package>/template` (external).
*   **If the template is missing:** Let-X downloads the source template first, then displays the info.
*   **If only a binary package exists:** Let-X shows the metadata from the official Void repository and marks it as a binary package.

### 4. Get Source Template
Download the build template and all related files (like `files/`, `patches/`, or `INSTALL` scripts) for a specific source package.
```bash
letx -g discord
```
**What happens?**
Let-X finds the highest-priority source template in the cached indexes. VUR templates are downloaded into `~/.config/letx/<category>/<package>/`; external repository templates are downloaded into `~/.config/letx/add-pkgs/<repository>/<package>/`. The completed message shows the source repository. Use `-r <repo>` to select a repository explicitly:
```bash
letx -g obsidian -r osowoso
```
Binary packages from the official Void repository are not downloaded by `-g`; use `xbps-install` for them.

> ⚠️ **Note on API Limits:** Because this uses the unauthenticated GitHub API to list and download folders, you are limited to **60 requests per hour**. If you hit the limit, wait a while before downloading more packages.

### 5. Update Specific Package
If a maintainer releases a new revision for a package you already have, you can update just that package without re-downloading the entire database.
```bash
letx --get discord
```
**What happens?**
It performs the same action as `letx -g discord`, re-downloading the folder and overwriting the old files with the latest ones from the repository.

### 6. List Packages or Repositories
```bash
letx -l              # all cached packages with type and origin
letx -l core         # VUR source packages in the 'core' category
letx -l repos        # configured VUR, official Void, and external repositories
letx -lr             # list configured repositories
letx -dr https://github.com/owner/repo  # add an external repository
letx -dr myrepo=https://github.com/owner/repo  # add with a custom name
```

### 7. Forward Operations to xbps-src
```bash
letx -xs show mcpelauncher
letx -xs chroot
letx -xs pkg mcpelauncher
letx -xs obsidian        # same as: letx -xs pkg obsidian
```
**What happens?**
Let-X validates the configured backend path and executable, then runs `xbps-src` with an argument list and `shell=False`. The backend output is passed through, and a nonzero backend exit code is reported. Builds or installs run only when you explicitly request them. Supported operations include package inspection (`show`, `show-*`), source/build stages (`fetch`, `extract`, `patch`, `configure`, `build`, `check`, `install`, `pkg`), and `chroot`; destructive maintenance targets are rejected. Put `xbps-src` options after the operation, for example `letx -xs pkg mcpelauncher -q`. If the first argument is a package name, Let-X treats it as `pkg <package>`. Before a build operation, a template already downloaded by `-g` is materialized automatically into the active backend `srcpkgs/<package>/`. In a source checkout, `AUTO-DETECT` uses `./letx/backend`. In an installed system, it uses the system backend at `/usr/share/letx/backend` and copies static files to the writable workspace at `~/.local/share/letx/backend`. `xbps-src` receives `-m ~/.config/letx/conf/masterdir-<arch>` and `-H ~/.config/letx/conf/hostdir`. After `letx -xs pkg <pkgname>` succeeds, Let-X prints the path to the generated `.xbps` binary under `~/.config/letx/conf/hostdir/binpkgs/`.

## 8. Backend Template Preparation

Let-X can prepare a source template for the configured `xbps-src` backend. It copies the template and supporting files into `srcpkgs/<package>/` as a real directory, preserves files and permissions, and records Let-X-owned files in `backend-manifest.json`.

Rules:
- An existing template that is not owned by Let-X is not overwritten.
- A managed template can be replaced by Let-X.
- Only managed templates can be removed by Let-X.
- Template scripts are not executed during preparation.

## 9. Dependency Resolution

Let-X can resolve dependencies from repository metadata and template fields. It reports:
- resolved packages;
- missing dependencies;
- cycles;
- binary packages versus source templates;
- a suggested resolution order.

This is a static analysis aid. XBPS-SRC remains responsible for the actual build order, version constraints, and conditional dependencies.

## Exit Codes

| Code | Meaning |
| :--- | :--- |
| `0` | Command completed successfully. |
| `1` | Runtime or configuration error, such as a missing database or network failure. |
| `2` | Invalid command-line usage, missing argument, or conflicting options. |
| `3` | `xbps-src` backend unavailable, disabled, or invalid. |
| other nonzero | Exit code returned by `xbps-src` when a forwarded operation fails. |

## Configuration Directory

Let-X reads `~/.config/letx/conf/letx.conf` in TOML format. A command that needs configuration creates a default file when it is missing. Let-X never overwrites an existing file. A config at the old `~/.config/letx/letx.conf` path is moved automatically to the new path when no new config exists.

```text
~/.config/letx/
├── conf/
│   ├── letx.conf        # TOML configuration
│   └── db/              # Local JSON database
│       ├── packages.json
│       └── ...
├── add-pkgs/            # External package sources
├── core/                # Downloaded packages for 'core' category
├── extra/               # Downloaded packages for 'extra' category
│   └── discord/
│       ├── template     # The build template
│       ├── files/       # Supporting files (if any)
│       └── patches/     # Patches (if any)
└── multilib/            # Downloaded packages for 'multilib' category
```

The default configuration comes from `DEFAULT_CONFIG_TEMPLATE` in `letx/src/config.py`. Repository index cache is stored in `~/.cache/letx/repositories/` (`void_repo.json`, `vur.json`, `external-<name>.json`). If files exist in the old `~/.config/letx/db/` directory, Let-X copies them to `~/.config/letx/conf/db/` without overwriting newer files or deleting the old directory.

### Supported Repository Sources

| Source | Format | Package type |
| :--- | :--- | :--- |
| Official Void (`void_repo`) | `current/<arch>-repodata`: zstd-compressed tar containing XML plist `index.plist` | Binary |
| VUR | `packages.json` and other configured JSON files; GitHub-hosted template folders | Source template |
| External repositories | GitHub repositories with `srcpkgs/` template folders (`template` or `.template`) | Source template |

The default configuration enables three repositories: `vur` (source), `void_repo` (binary), and `osowoso` (external, priority 1). Search priority uses `[resolver] priority` (default: `void_repo`, `vur`, `external`). External repositories are ordered by their `priority` number. External repositories must use GitHub URLs in the form `https://github.com/<owner>/<repository>`. Symlinked package aliases inside `srcpkgs/` are skipped in this phase and reported as a warning during `-Sy`.

## Uninstallation

To remove Let-X from your system:
```bash
./setup.sh --uninstall
./setup --uninstall
```
Uninstall removes the installed Python package and `/usr/share/letx/backend`. The user build workspace at `~/.local/share/letx/backend` is preserved.

If you also want to remove the downloaded database and templates (`~/.config/letx`), use:
```bash
./setup.sh --uninstall --clean-config
./setup --uninstall --clean-config
```

---

<div align="center">

[@T4n-Labs](https://t4nlabs.web.id) · [@Gh0sT4n](https://gh0st4n.my.id)

</div>