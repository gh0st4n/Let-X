#!/usr/bin/env python3
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/T4n-Labs/vur/main"
API_URL = "https://api.github.com/repos/T4n-Labs/vur/contents"
CONFIG_DIR = Path.home() / ".config" / "letx"
DB_DIR = CONFIG_DIR / "db"
CATEGORIES = ["core", "extra", "multilib"]
JSON_FILES = ["packages.json", "search.json", "index.json", "categories.json"]