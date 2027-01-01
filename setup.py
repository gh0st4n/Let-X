import re
from pathlib import Path

from setuptools import setup, find_packages


def read_version() -> str:
    init_file = Path(__file__).resolve().parent / "letx" / "__init__.py"
    text = init_file.read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
    if match is None:
        raise RuntimeError(f"__version__ not found in {init_file}")
    return match.group(1)


with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="letx",
    version=read_version(),
    author="Gh0sT4n",
    author_email="darskevoid@gmail.com",
    description="CLI Tools - VUR Helper",
    long_description=long_description,
    long_description_content_type="text/markdown",
    packages=find_packages(include=("letx", "letx.*")),
    python_requires=">=3.11",
    entry_points={
        "console_scripts": [
            "letx=letx.main:main",
        ],
    },
)
