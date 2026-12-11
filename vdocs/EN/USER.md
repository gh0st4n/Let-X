# Let-X User Guide

Let-X is a lightweight CLI (Command Line Interface) tool designed as a helper for the Void User Repository (VUR). It allows you to easily search for packages, view detailed information, and download package build templates directly from the VUR repository.

## Workflow Overview

Understanding how Let-X works will help you use it efficiently. Here is the typical workflow from your terminal:

```text
  [ User ]
     │
     ├─▶ 1. letx update          ──▶ Downloads the latest JSON database to ~/.config/letx/db/
     │
     ├─▶ 2. letx search <query>  ──▶ Searches the LOCAL database (offline, very fast).
     │
     ├─▶ 3. letx info <pkg>      ──▶ Displays package details. 
     │                               (Auto-downloads the template if you don't have it yet)
     │
     └─▶ 4. letx get <pkg>       ──▶ Connects to GitHub API. 
                                     Downloads the template + all supporting folders 
                                     (e.g., files/, patches/, INSTALL) recursively.
```

## Command Cheat Sheet

Here is a quick reference for all available commands:

| Command | Description | Requires Internet? |
| :--- | :--- | :---: |
| `letx update` | Sync your local JSON database with the VUR repository. | ✅ Yes |
| `letx search <query>` | Search packages by name, description, or category. | ❌ No (Uses local cache) |
| `letx info <package>` | Show detailed metadata and dependencies. | ⚠️ Only if template is missing |
| `letx get <package>` | Download template and supporting files to your local config. | ✅ Yes |
| `letx update <package>` | Update a specific package's template and files. | ✅ Yes |

## Detailed Usage

### 1. Update Database
Before using other features for the first time, you must sync your local database.
```bash
letx update
```
**What happens?** 
It fetches `packages.json`, `search.json`, `index.json`, and `categories.json` from the VUR repository and stores them in `~/.config/letx/db/`. This allows `letx search` to run instantly without an internet connection.

### 2. Search Packages
Search for a package by its name, description, or category.
```bash
letx search browser
```
**What happens?**
It scans the local `packages.json` file. It does not make any network requests, so it is lightning fast.

### 3. Show Package Information
Display detailed information about a specific package, including its dependencies and build styles.
```bash
letx info zen-browser
```
**What happens?**
It looks for the template in your local directory (`~/.config/letx/extra/zen-browser/template`). 
*   **If found:** It parses the file and displays the information.
*   **If not found:** It will automatically trigger a `letx get zen-browser` in the background to download it first, then display the info.

### 4. Get Package (Download)
Download the build template and all related files (like `files/`, `patches/`, or `INSTALL` scripts) for a specific package.
```bash
letx get discord
```
**What happens?**
It connects to the GitHub API. It lists the contents of the `extra/discord` folder in the VUR repository and downloads everything recursively into `~/.config/letx/extra/discord/`. 

> ⚠️ **Note on API Limits:** Because this uses the unauthenticated GitHub API to list and download folders, you are limited to **60 requests per hour**. If you hit the limit, wait a while before downloading more packages.

### 5. Update Specific Package
If a maintainer releases a new revision for a package you already have, you can update just that package without re-downloading the entire database.
```bash
letx update discord
```
**What happens?**
It performs the exact same action as `letx get discord`, re-downloading the folder and overwriting the old files with the latest ones from the repository.

## Configuration Directory

Let-X stores its database and downloaded packages in your home directory:

```text
~/.config/letx/
├── db/                  # Local JSON database cache
│   ├── packages.json
│   └── ... 
├── core/                # Downloaded packages for 'core' category
├── extra/               # Downloaded packages for 'extra' category
│   └── discord/
│       ├── template     # The build template
│       ├── files/       # Supporting files (if any)
│       └── patches/     # Patches (if any)
└── multilib/            # Downloaded packages for 'multilib' category
```

## Uninstallation

To remove Let-X from your system:
```bash
./setup.sh --uninstall
```

If you also want to remove the downloaded database and templates (`~/.config/letx`), use:
```bash
./setup.sh --uninstall --clean-config
```

---

<div align="center">

[@T4n-Labs](https://t4nlabs.web.id) · [@Gh0sT4n](https://gh0st4n.my.id)

</div>