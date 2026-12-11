# Let-X

Let-X is a lightweight and fast CLI tool for managing the **Void User Repository (VUR)**. Built with pure Python (Standard Library only), it requires no external `pip` dependencies.

## Mirror
1. T4n-Labs Github: https://github.com/T4n-Labs/Let-X
2. Gitlab: https://gitlab.com/t4n-pkg/Let-X

## ✨ Features
- 🚀 **Fast & Lightweight**: No external dependencies required.
- 🔍 **Flexible Search**: Find packages by name, description, or category.
- 📦 **Recursive Package Downloader**: Fetches the `template` along with all related `files/`, `patches/`, and `INSTALL` scripts.
- 📊 **Detailed Info**: Displays dependencies in a clean 4-column grid.
- 💾 **Local Caching**: Stores the JSON database locally for fast offline access.

## 🚀 Quick Start

**Installation (via `uv`):**
```bash
git clone https://github.com/T4n-Labs/letx.git
cd letx
uv tool install .
```

**Basic Usage:**
```bash
letx update              # Sync database
letx search browser      # Search for a package
letx info discord        # Show package details
letx get discord         # Download template & supporting files
```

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