"""User-facing output for Let-X CLI commands."""

import sys
from collections.abc import Iterable
from typing import Any

from letx.src.utility import format_dependencies


def _field(package: Any, key: str, default: Any = "") -> Any:
    if isinstance(package, dict):
        return package.get(key, default)
    return getattr(package, key, default)


def _origin_label(package: Any) -> str:
    origin_label = getattr(package, "origin_label", None)
    if isinstance(origin_label, str):
        label = origin_label
    else:
        label = str(_field(package, "origin", "") or "")
        repository = str(_field(package, "repository", "") or "")
        if label == "external" and repository:
            label = f"external:{repository}"
    alternatives = _field(package, "alternatives", ()) or ()
    if not isinstance(alternatives, (list, tuple)):
        alternatives = ()
    if alternatives:
        label = f"{label} (+{', '.join(str(item) for item in alternatives)})"
    return label


def print_sync_start() -> None:
    print("🗘 Updating repository metadata...")


def print_sync_done(downloaded: Iterable[str]) -> None:
    for filename in downloaded:
        print(f"   ✔ {filename}")
    print("✔ Database successfully updated!")


def print_sync_report(report: Any) -> None:
    for name in report.updated:
        print(f"   ✔ {name}")
    warnings = list(getattr(report, "warnings", ()) or ())
    for warning in warnings[:5]:
        print(f"[WARN] {warning}", file=sys.stderr)
    if len(warnings) > 5:
        print(f"[WARN] ... and {len(warnings) - 5} more warnings.", file=sys.stderr)
    if report.failed:
        for failure in report.failed:
            print(
                f"[ERROR] Failed to update {failure.repository}: {failure.message}",
                file=sys.stderr,
            )
        print("✖ Repository update finished with errors.", file=sys.stderr)
    else:
        print("✔ Database successfully updated!")


def print_get_start(pkg_name: str) -> None:
    print(
        f"🗘 Getting package '{pkg_name}' "
        "(fetching template, files & patches)..."
    )


def _record_repository(record: Any) -> str:
    if record is None:
        return ""
    repository = getattr(record, "repository", "") or ""
    origin = getattr(record, "origin", "") or ""
    if not repository:
        return ""
    if origin and origin != repository:
        return f" from repository '{repository}' ({origin})"
    return f" from repository '{repository}'"


def print_get_done(
    pkg_name: str, directory: Any, *, record: Any = None
) -> None:
    source = _record_repository(record)
    print(
        f"✔ Package '{pkg_name}'{source} has been successfully retrieved "
        f"at: {directory}"
    )


def print_repository_added(repository: Any) -> None:
    print(
        f"✔ Repository '{repository.name}' added with priority "
        f"{repository.priority}: {repository.url}"
    )
    print("Run 'letx -Sy' to synchronize the new repository.")


def print_info_downloaded(pkg_name: str) -> None:
    print(f" Local package files not found. Downloaded '{pkg_name}' first...")


def print_package_table(packages: Iterable[Any]) -> None:
    print(
        f"{'PACKAGE NAME':<30} | {'TYPE':<6} | {'ORIGIN':<24} | "
        f"{'CATEGORY':<10} | {'DESCRIPTION'}"
    )
    print("-" * 110)
    for pkg in packages:
        name = str(_field(pkg, "name", ""))
        kind = str(_field(pkg, "kind", "") or "")
        origin = _origin_label(pkg)
        category = str(_field(pkg, "category", "") or "")
        description = str(_field(pkg, "description", "") or "")
        if len(name) > 30:
            name = name[:27] + "..."
        if len(origin) > 24:
            origin = origin[:21] + "..."
        if len(description) > 48:
            description = description[:45] + "..."
        print(
            f"{name:<30} | {kind:<6} | {origin:<24} | "
            f"{category:<10} | {description}"
        )


def print_search_results(query: str, results: list[Any]) -> None:
    if not results:
        print(f"🔍︎ No packages match '{query}'.")
        return

    print(f"🔍︎ Found {len(results)} package(s) for '{query}':\n")
    print_package_table(results[:20])
    if len(results) > 20:
        print(f"\n... and {len(results) - 20} other packages.")


def print_package_list(packages: list[Any], selector: str | None = None) -> None:
    if not packages:
        if selector:
            print(f"No packages found in '{selector}'.")
        else:
            print("No packages found.")
        return

    if selector:
        print(f"📦 {len(packages)} package(s) in '{selector}':\n")
    else:
        print(f"📦 {len(packages)} package(s):\n")
    print_package_table(packages)


def print_package_info(
    pkg: dict,
    template_data: dict,
    *,
    record: Any = None,
    alternatives: Iterable[str] = (),
    binary_available: bool = False,
) -> None:
    archs_value = pkg.get("archs", [])
    if isinstance(archs_value, str):
        archs = archs_value
    elif isinstance(archs_value, list):
        archs = ", ".join(str(arch) for arch in archs_value)
    else:
        archs = ""
    print(f"Name Package    : {pkg.get('name')}")
    if record is not None:
        kind = getattr(record, "kind", "")
        origin = getattr(record, "origin_label", "")
        repository = getattr(record, "repository", "")
        print(f"Type            : {kind}")
        print(f"Origin          : {origin}")
        print(f"Repository      : {repository}")
        alternatives_list = list(alternatives)
        if alternatives_list:
            print(f"Also available  : {', '.join(alternatives_list)}")
        if kind == "source":
            print(f"Binary package  : {'yes' if binary_available else 'no'}")
        elif kind == "binary":
            print("Binary package  : yes")
    print(f"Version         : {pkg.get('version')}")
    print(f"Revision        : {template_data.get('revision', 'N/A')}")
    print(f"Archs           : {archs}")
    print(f"Description     : {pkg.get('description')}")
    print(f"Maintainer      : {pkg.get('maintainer')}")
    print(f"Distributor     : {pkg.get('distributor')}")
    print(f"License         : {template_data.get('license')}")
    print(f"Homepage        : {pkg.get('homepage')}")
    print(f"Build Style     : {template_data.get('build_style', 'N/A')}")
    print("Hostmakedepends :")
    print(format_dependencies(template_data.get("hostmakedepends", "")))
    print("Makedepends     :")
    print(format_dependencies(template_data.get("makedepends", "")))
    print("Depends         :")
    print(format_dependencies(template_data.get("depends", "")))


def print_repositories(repositories: Iterable[Any]) -> None:
    print(f"{'NAME':<18} | {'TYPE':<10} | {'ENABLED':<7} | {'PRIORITY':<8} | URL")
    print("-" * 100)
    for repo in repositories:
        priority = "-" if repo.priority is None else str(repo.priority)
        enabled = "yes" if repo.enabled else "no"
        print(
            f"{repo.name:<18} | {repo.kind:<10} | {enabled:<7} | "
            f"{priority:<8} | {repo.url}"
        )


def print_built_package(package_name: str, binary_path: Any) -> None:
    print(f"✔ Binary package '{package_name}' created at: {binary_path}")


def print_backend_failure(target: str, exit_code: int) -> None:
    print(
        f"[ERROR] xbps-src operation '{target}' failed with exit code {exit_code}.",
        file=sys.stderr,
    )
