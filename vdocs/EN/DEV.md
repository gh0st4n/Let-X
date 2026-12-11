# Let-X Developer Guide

This document provides a technical overview of the Let-X codebase for developers who want to understand the architecture, contribute to the project, or modify the tool.

## Architecture & Data Flow

Let-X is designed with a modular architecture, separating the CLI interface, command logic, and low-level utilities. Here is how a command flows through the system:

```text
  [ User Input ]
       │
       ▼
 ┌─────────────┐
 │   main.py   │  ◀── Defines CLI arguments (argparse) & routes to commands.
 └─────────────┘
       │
       ▼
 ┌─────────────┐
 │   cmd.py    │  ◀── Business logic (e.g., check if package exists, trigger download).
 └─────────────┘
       │
       ├──▶ ┌──────────────┐
       │    │  config.py   │  ◀── Constants (URLs, local paths).
       │    └──────────────┘
       │
       ▼
 ┌─────────────┐
 │ utility.py  │  ◀── Heavy lifting: Network requests, Regex parsing, File I/O.
 └─────────────┘
       │
       ├──▶ [ Local Filesystem ] (~/.config/letx/)
       └──▶ [ GitHub API / Raw URLs ]
```

## Module Breakdown

| File | Role | Key Functions |
| :--- | :--- | :--- |
| `main.py` | **CLI Entry Point**. Parses arguments and routes to the correct command. | `main()` |
| `cmd.py` | **Command Logic**. Handles the flow of `get`, `search`, `update`, and `info`. | `cmd_get()`, `cmd_info()`, `cmd_update_pkg()` |
| `utility.py` | **Core Utilities**. Handles API requests, JSON loading, and template parsing. | `fetch_url()`, `download_github_dir()`, `parse_template()` |
| `config.py` | **Configuration**. Stores base URLs and local path constants. | `BASE_URL`, `API_URL`, `CONFIG_DIR` |

## Deep Dive: The Recursive Downloader

The most complex part of Let-X is how it downloads packages. Void Linux packages often consist of a `template` file and several sub-directories (like `files/` and `patches/`). 

Because `raw.githubusercontent.com` cannot list directory contents, Let-X uses the **GitHub Contents API** (`api.github.com`). 

Here is the flow of `download_github_dir()` in `utility.py`:

1. It sends a GET request to the API for a specific path (e.g., `extra/discord`).
2. The API returns a JSON array of items.
3. The script loops through the items:
   - If `type == "file"`, it downloads the raw content and saves it locally.
   - If `type == "dir"`, it creates a local directory and **calls itself recursively** using the directory's API URL.

## GitHub API Rate Limits

Because `download_github_dir()` uses the **unauthenticated GitHub API**, you are subject to a strict rate limit of **60 requests per hour** per IP address.

*   Downloading a simple package (just a template) = ~1-2 requests.
*   Downloading a complex package (with `files/` and `patches/`) = ~5-10 requests.

If the API limit is exceeded, GitHub returns a `403 Forbidden` error, and Let-X will exit. If you are developing locally and testing heavily, you may hit this limit quickly. 

> **Tip for Developers:** If you need to bypass the rate limit during development, you can temporarily generate a GitHub Personal Access Token (PAT) and modify the `API_URL` in `config.py` to include your token (e.g., `https://api.github.com/repos/...?access_token=YOUR_TOKEN`). **Never commit your token to the repository.**

## Project Structure

```text
letx/
├── letx/
│   ├── __init__.py
│   ├── main.py          # CLI entry point
│   └── src/
│       ├── __init__.py
│       ├── config.py    # Constants
│       ├── cmd.py       # Command logic
│       └── utility.py   # Helper functions
├── tests/               # Pytest suite
├── vdocs/               # Documentation
├── pyproject.toml       # Build configuration
└── setup.sh             # Installation script
```

## Development Setup & Testing

We recommend using [`uv`](https://docs.astral.sh/uv/) for a fast and isolated development environment.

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
   Let-X uses `pytest`. All new features or bug fixes must include tests.
   ```bash
   uv run pytest tests/ -v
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

Please ensure your code passes all tests (`pytest`) and follows the existing code style (English for CLI output, Indonesian for inline comments/docstrings) before submitting.

---

<div align="center">

[@T4n-Labs](https://t4nlabs.web.id) · [@Gh0sT4n](https://gh0st4n.my.id)

</div>