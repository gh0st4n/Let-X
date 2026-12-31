#!/usr/bin/env python3
"""Let-X (Void User Repository Helper) entry point."""

import sys

from letx.src.cli import run_cli


def main(argv: list[str] | None = None) -> None:
    sys.exit(run_cli(argv))


if __name__ == "__main__":
    main()
