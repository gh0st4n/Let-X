# Let-X

Let-X is a lightweight and fast CLI tool for managing the **Void User Repository (VUR)**. Built with pure Python (Standard Library only), it requires no external `pip` dependencies and needs Python 3.11 or newer.

## Mirror
1. T4n-Labs Github: https://github.com/T4n-Labs/Let-X
2. Gitlab: https://gitlab.com/t4n-pkg/Let-X

## ✨ Features
- 🚀 **Fast & Lightweight**: No external dependencies required.
- 🔍 **Flexible Search**: Find packages by name, description, or category across cached repositories.
- 🗂️ **Repository Sources**: Uses official Void binary metadata, VUR source templates, and configured external GitHub source repositories. Results show package type and origin, with configured priority.
- 📦 **Recursive Package Downloader**: Fetches the `template` along with all related `files/`, `patches/`, and `INSTALL` scripts.
- 🧩 **Backend Template Preparation**: Materializes source templates into a configured `xbps-src` backend and tracks Let-X-owned files with a manifest.
- 🔗 **Static Dependency Resolution**: Builds a dependency graph, reports missing dependencies and cycles, and separates binary packages from source templates.
- 📊 **Detailed Info**: Displays dependencies in a clean 4-column grid.
- 💾 **Local Caching**: Stores the JSON database locally for fast offline access.
- ⚙️ **TOML Configuration**: Reads `~/.config/letx/letx.conf`, validates values, and creates a default file without overwriting user config.
- 🧭 **Consistent CLI**: Short and long options for get, search, sync, info, list, and version, plus safe `xbps-src` forwarding.

## 🚀 Quick Start

**Installation (via `uv`):**
```bash
git clone https://github.com/T4n-Labs/letx.git
cd letx
uv tool install .
```

**Installation (system-wide, PEP 517):**
```bash
./setup.sh              # root required; asks for sudo password when run as a user
./setup                 # Python installer, same behavior
```
Both scripts follow the `python3-pep517` build style: they build a wheel with `python3 -m build --no-isolation --wheel` and install it with `python3 -m installer --destdir / --no-compile-bytecode`. Missing build tools (`python3-build`, `python3-installer`, `python3-setuptools`, `python3-wheel`) are installed with `xbps-install` when needed.

**Basic Usage:**
```bash
letx -Sy                  # Sync repository metadata
letx -s browser           # Search cached packages
letx -i discord           # Show package details
letx -g discord           # Download a source template & supporting files
letx -l repos             # List configured repositories
letx -xs show mcpelauncher # Forward a supported operation to xbps-src
```

Legacy subcommands (`letx update`, `letx search <query>`, `letx info <pkg>`, `letx get <pkg>`) remain accepted.

## ⚙️ Configuration

Let-X reads `~/.config/letx/letx.conf` in TOML format. On the first command that needs configuration, Let-X creates a default file if none exists. It never overwrites an existing file.

The default layout uses `~/.config/letx/conf/db/` for the VUR JSON database and `~/.cache/letx/repositories/` for normalized repository indexes. Existing files in the old `~/.config/letx/db/` directory are copied to the new database directory without deleting the old directory.

Repository search order follows `[resolver] priority` (`void_repo`, `vur`, `external` by default). External repositories use their configured `priority` value. Binary packages from the official repository are shown separately from source templates.

## 📚 Documentation

For complete guides, installation alternatives (like `setup.sh`), uninstallation instructions, and developer guidelines, please refer to our documentation:

- 🇬🇧 **English Documentation:**
  - [User Guide](vdocs/EN/USER.md)
  - [Developer Guide](vdocs/EN/DEV.md)
- 🇮🇩 **Indonesian Documentation:**
  - [Panduan Pengguna](vdocs/ID/USER.md)
  - [Panduan Pengembang](vdocs/ID/DEV.md)

## 📜 License
This project is distributed under the same license as the parent repository. See the [`LICENSE`](LICENSE) file for more details.

## 👥 Maintainer
- **Gh0sT4n** - *Lead Developer & Sole Maintainer* ([darskevoid@gmail.com](mailto:darskevoid@gmail.com))