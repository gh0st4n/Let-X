"""Argument parsing, validation, dispatch, and exit codes for Let-X."""

import argparse
import sys
from dataclasses import dataclass

from letx import __version__
from letx.src import backend, cmd, output
from letx.src.config import ConfigError
from letx.src.errors import EXIT_ERROR, EXIT_OK, EXIT_USAGE, LetxError, UsageError
from letx.src.utility import ensure_dirs

LEGACY_COMMANDS = {"get", "search", "update", "info"}


@dataclass(frozen=True)
class CommandRequest:
    action: str
    argument: str | None = None
    backend_args: tuple[str, ...] = ()


def build_parser() -> argparse.ArgumentParser:
    """Create the Let-X command-line parser."""
    parser = argparse.ArgumentParser(
        prog="letx",
        description="Let-X: Void User Repository (VUR) helper tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
  letx -g dinit                    Retrieve package template and files
  letx -s browser                  Search for packages
  letx -Sy                         Synchronize repository metadata
  letx -i calamares                Show package information
  letx -l core                     List packages in a category
  letx -l repos                    List configured repositories
  letx -xs show mcpelauncher       Show backend package information
  letx -xs pkg mcpelauncher        Build a package with xbps-src
  letx -v                          Show version

Legacy subcommands get, search, update, and info are still accepted.
""",
    )
    parser.add_argument(
        "-g",
        "--get",
        metavar="PACKAGE",
        help="Retrieve package template and files",
    )
    parser.add_argument(
        "-s",
        "--search",
        metavar="QUERY",
        help="Search packages by name, description, or category",
    )
    parser.add_argument(
        "-Sy",
        "--Sync",
        dest="sync",
        action="store_true",
        help="Synchronize repository metadata and database",
    )
    parser.add_argument(
        "-i",
        "--info",
        metavar="PACKAGE",
        help="Show package information",
    )
    parser.add_argument(
        "-l",
        "--list",
        dest="list",
        nargs="?",
        const="all",
        metavar="SELECTOR",
        help="List packages, one category, or configured repositories ('repos')",
    )
    parser.add_argument(
        "-xs",
        "--xbps-src",
        dest="xbps_src",
        nargs=argparse.REMAINDER,
        metavar="ARGS",
        help=(
            "Forward a supported operation to xbps-src, for example: "
            "-xs show mcpelauncher or -xs chroot"
        ),
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"Let-X {__version__}",
        help="Show program version and exit",
    )
    return parser


def translate_legacy_args(argv: list[str]) -> list[str]:
    """Translate legacy subcommands into the option-based CLI."""
    if not argv:
        return argv
    first = argv[0]
    if first not in LEGACY_COMMANDS:
        return argv

    rest = argv[1:]
    if first == "get":
        return ["--get", *rest]
    if first == "search":
        return ["--search", *rest]
    if first == "info":
        return ["--info", *rest]

    # Legacy `letx update` synced the database; `letx update <pkg>` updated
    # one package template and had the same behavior as `get`.
    if not rest:
        return ["--Sync"]
    if len(rest) == 1:
        return ["--get", rest[0]]
    raise UsageError(
        "legacy 'update' accepts at most one package name; "
        "use '-Sy' to synchronize the database"
    )


def _validate_package_name(value: str) -> str:
    if not value or not value.strip():
        raise UsageError("package name must not be empty")
    if "\x00" in value:
        raise UsageError("package name must not contain NUL bytes")
    if (
        value in {".", ".."}
        or "/" in value
        or "\\" in value
        or value.startswith("-")
        or any(ch.isspace() for ch in value)
    ):
        raise UsageError(
            f"invalid package name '{value}'; use a package name without spaces or path separators"
        )
    return value


def _validate_search_query(value: str) -> str:
    if not value or not value.strip():
        raise UsageError("search query must not be empty")
    if "\x00" in value:
        raise UsageError("search query must not contain NUL bytes")
    return value.strip()


def _validate_list_selector(value: str) -> str:
    if not value or not value.strip():
        raise UsageError("list selector must not be empty")
    if "\x00" in value:
        raise UsageError("list selector must not contain NUL bytes")
    if (
        value in {".", ".."}
        or "/" in value
        or "\\" in value
        or value.startswith("-")
    ):
        raise UsageError(
            f"invalid list selector '{value}'; use a category name, 'repos', or omit it"
        )
    return value


def build_request(namespace: argparse.Namespace) -> CommandRequest | None:
    """Convert parsed arguments into one validated command request."""
    actions: list[tuple[str, str]] = []
    if namespace.get is not None:
        actions.append(("get", "-g/--get"))
    if namespace.search is not None:
        actions.append(("search", "-s/--search"))
    if namespace.sync:
        actions.append(("sync", "-Sy/--Sync"))
    if namespace.info is not None:
        actions.append(("info", "-i/--info"))
    if namespace.list is not None:
        actions.append(("list", "-l/--list"))
    if namespace.xbps_src is not None:
        actions.append(("xbps-src", "-xs/--xbps-src"))

    if len(actions) > 1:
        names = ", ".join(label for _, label in actions)
        raise UsageError(
            f"only one action can be used at a time; got: {names}"
        )
    if not actions:
        return None

    action = actions[0][0]
    if action == "get":
        return CommandRequest("get", argument=_validate_package_name(namespace.get))
    if action == "info":
        return CommandRequest("info", argument=_validate_package_name(namespace.info))
    if action == "search":
        return CommandRequest(
            "search", argument=_validate_search_query(namespace.search)
        )
    if action == "list":
        return CommandRequest("list", argument=_validate_list_selector(namespace.list))
    if action == "sync":
        return CommandRequest("sync")
    if action == "xbps-src":
        return CommandRequest(
            "xbps-src",
            backend_args=backend.validate_xbps_args(namespace.xbps_src),
        )
    raise UsageError(f"unknown action '{action}'")


def execute_command(request: CommandRequest) -> int:
    """Run one validated command and return its exit code."""
    if request.action == "xbps-src":
        exit_code = cmd.forward_xbps_src(request.backend_args)
        if exit_code != 0:
            output.print_backend_failure(request.backend_args[0], exit_code)
        return exit_code

    ensure_dirs()

    if request.action == "sync":
        output.print_sync_start()
        report = cmd.sync_database()
        if hasattr(report, "updated") and hasattr(report, "failed"):
            output.print_sync_report(report)
            return EXIT_OK if not report.failed else EXIT_ERROR
        output.print_sync_done(report)
        return EXIT_OK

    if request.action == "get":
        assert request.argument is not None
        output.print_get_start(request.argument)
        downloaded = cmd.get_package(request.argument)
        output.print_get_done(request.argument, downloaded.directory)
        return EXIT_OK

    if request.action == "search":
        assert request.argument is not None
        results = cmd.search_packages(request.argument)
        output.print_search_results(request.argument, results)
        return EXIT_OK

    if request.action == "info":
        assert request.argument is not None
        info = cmd.get_package_info(request.argument)
        if info.downloaded:
            output.print_info_downloaded(request.argument)
        output.print_package_info(
            info.package,
            info.template,
            record=info.record,
            alternatives=info.alternatives,
            binary_available=info.binary_available,
        )
        return EXIT_OK

    if request.action == "list":
        selector = request.argument
        if selector in {"repos", "repositories"}:
            repositories = cmd.list_repositories()
            output.print_repositories(repositories)
        elif selector in {None, "all"}:
            output.print_package_list(cmd.list_packages(None))
        else:
            output.print_package_list(cmd.list_packages(selector), selector=selector)
        return EXIT_OK

    raise UsageError(f"unknown action '{request.action}'")


def run_cli(argv: list[str] | None = None) -> int:
    """Parse arguments, dispatch one command, and return the process exit code."""
    raw_args = list(sys.argv[1:]) if argv is None else list(argv)
    parser = build_parser()

    try:
        translated = translate_legacy_args(raw_args)
    except UsageError as exc:
        parser.print_usage(sys.stderr)
        print(f"{parser.prog}: error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    try:
        namespace = parser.parse_args(translated)
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else EXIT_OK

    try:
        request = build_request(namespace)
    except UsageError as exc:
        parser.print_usage(sys.stderr)
        print(f"{parser.prog}: error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if request is None:
        parser.print_help()
        return EXIT_OK

    try:
        return execute_command(request)
    except ConfigError as exc:
        print(f"[ERROR] Configuration error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except LetxError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        print("\n[ERROR] Interrupted.", file=sys.stderr)
        return 130
