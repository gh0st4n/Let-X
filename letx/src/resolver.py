"""Dependency resolution helpers for Let-X.

Let-X helps discover packages and source templates across repositories. It does
not replace XBPS-SRC's internal build dependency evaluation.
"""

from __future__ import annotations

import re
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from letx.src.config import Config
from letx.src.errors import CommandError
from letx.src.repositories import (
    KIND_BINARY,
    KIND_SOURCE,
    ORIGIN_EXTERNAL,
    ORIGIN_OFFICIAL,
    ORIGIN_VUR,
    PackageRecord,
    RepositoryManager,
)

DEPENDENCY_TYPES = ("depends", "makedepends", "hostmakedepends", "checkdepends")
DEPENDENCY_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*")
CONSTRAINT_RE = re.compile(r"^(>=|<=|==|=|>|<|~).*$")


@dataclass(frozen=True)
class DependencyRequirement:
    """A single dependency mentioned by a package."""

    name: str
    constraint: str | None = None
    dependency_type: str = "depends"
    raw: str = ""
    optional: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "constraint": self.constraint,
            "dependency_type": self.dependency_type,
            "raw": self.raw,
            "optional": self.optional,
        }


@dataclass(frozen=True)
class DependencyEdge:
    """An edge from one package to one of its dependencies."""

    source: str
    dependency: str
    dependency_type: str
    resolved_name: str | None = None
    resolved_kind: str | None = None
    resolved_origin: str | None = None
    resolved_repository: str | None = None
    status: str = "missing"
    reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "dependency": self.dependency,
            "dependency_type": self.dependency_type,
            "resolved_name": self.resolved_name,
            "resolved_kind": self.resolved_kind,
            "resolved_origin": self.resolved_origin,
            "resolved_repository": self.resolved_repository,
            "status": self.status,
            "reason": self.reason,
        }


@dataclass
class DependencyPlan:
    """Result of resolving a package dependency graph."""

    root: str
    packages: dict[str, PackageRecord] = field(default_factory=dict)
    requirements: dict[str, list[DependencyRequirement]] = field(default_factory=dict)
    edges: list[DependencyEdge] = field(default_factory=list)
    order: list[str] = field(default_factory=list)
    cycles: list[list[str]] = field(default_factory=list)
    missing: list[dict[str, Any]] = field(default_factory=list)
    binary_packages: list[str] = field(default_factory=list)
    source_packages: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "root": self.root,
            "packages": {
                name: record.as_dict() for name, record in self.packages.items()
            },
            "requirements": {
                name: [item.as_dict() for item in values]
                for name, values in self.requirements.items()
            },
            "edges": [edge.as_dict() for edge in self.edges],
            "order": self.order,
            "cycles": self.cycles,
            "missing": self.missing,
            "binary_packages": self.binary_packages,
            "source_packages": self.source_packages,
            "notes": self.notes,
        }


def parse_dependency_entry(raw: str, dependency_type: str = "depends") -> DependencyRequirement | None:
    """Parse one dependency entry into a normalized requirement."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text or text.upper() == "N/A":
        return None
    # Remove simple XBPS conditional prefixes/suffixes conservatively.
    if text.startswith("?"):
        text = text[1:].strip()
    if not text:
        return None
    match = DEPENDENCY_NAME_RE.match(text)
    if not match:
        return None
    name = match.group(0)
    constraint_text = text[len(name):].strip()
    constraint = constraint_text or None
    optional = text.startswith("?")
    return DependencyRequirement(
        name=name,
        constraint=constraint,
        dependency_type=dependency_type,
        raw=raw.strip(),
        optional=optional,
    )


def parse_dependencies(value: Any, dependency_type: str = "depends") -> list[DependencyRequirement]:
    """Parse a string, list, or tuple of dependency entries."""
    requirements: list[DependencyRequirement] = []
    seen: set[tuple[str, str | None]] = set()
    entries: list[str] = []
    if isinstance(value, str):
        entries = value.split()
    elif isinstance(value, (list, tuple)):
        for item in value:
            if isinstance(item, str):
                entries.extend(item.split())
            elif isinstance(item, dict):
                name = item.get("name") or item.get("package")
                if isinstance(name, str):
                    entries.append(name)
    for entry in entries:
        requirement = parse_dependency_entry(entry, dependency_type)
        if requirement is None:
            continue
        key = (requirement.name, requirement.constraint)
        if key in seen:
            continue
        seen.add(key)
        requirements.append(requirement)
    return requirements


def dependency_entries_from_record(record: PackageRecord, config: Config) -> dict[str, list[DependencyRequirement]]:
    """Extract normalized dependency requirements from a package record."""
    result: dict[str, list[DependencyRequirement]] = {}
    dep_types = list(config.resolver.dependencies) if config.resolver.enabled else list(DEPENDENCY_TYPES)
    if record.kind == KIND_BINARY:
        dep_types = ["depends"]
    for dep_type in dep_types:
        if dep_type not in DEPENDENCY_TYPES:
            continue
        if record.kind == KIND_BINARY:
            value = record.metadata.get("run_depends")
            parsed = parse_dependencies(value, dep_type)
        else:
            metadata_value = record.metadata.get(dep_type)
            if isinstance(metadata_value, list):
                parsed = parse_dependencies(metadata_value, dep_type)
            elif isinstance(metadata_value, str):
                parsed = parse_dependencies(metadata_value, dep_type)
            else:
                parsed = []
        if parsed:
            result[dep_type] = parsed
    return result


def select_resolved_candidate(
    manager: RepositoryManager, name: str
) -> PackageRecord | None:
    """Select the highest-priority matching package for a dependency name."""
    matches = manager.exact_matches(name)
    if not matches:
        return None
    # Prefer lower priority number; then binary before source; then repository name.
    ordered = sorted(
        matches,
        key=lambda item: (
            item.priority,
            0 if item.kind == KIND_BINARY else 1,
            item.repository,
        ),
    )
    return ordered[0]


class DependencyResolver:
    """Builds a dependency plan using repository metadata only."""

    def __init__(
        self,
        config: Config,
        manager: RepositoryManager | None = None,
    ):
        self.config = config
        self.manager = manager if manager is not None else RepositoryManager(config)

    def resolve(
        self,
        package_name: str,
        *,
        max_depth: int = 64,
        include_build_dependencies: bool = True,
    ) -> DependencyPlan:
        plan = DependencyPlan(root=package_name)
        if not package_name or not isinstance(package_name, str):
            raise CommandError("package name must be a non-empty string")

        root_record = select_resolved_candidate(self.manager, package_name)
        if root_record is None:
            plan.missing.append(
                {
                    "package": package_name,
                    "dependency": package_name,
                    "dependency_type": "root",
                    "checked": [repo.display_name for repo in []],
                    "reason": "package not found in configured repositories",
                }
            )
            plan.notes.append(
                f"Root package '{package_name}' was not found in configured repositories."
            )
            return plan

        plan.packages[root_record.name] = root_record
        self._resolve_package(
            root_record.name, plan, current_path=[], depth=0, max_depth=max_depth
        )

        # Remove duplicate missing entries while preserving order.
        seen_missing: set[tuple[str, str, str]] = set()
        unique_missing: list[dict[str, Any]] = []
        for item in plan.missing:
            key = (item.get("package", ""), item.get("dependency", ""), item.get("dependency_type", ""))
            if key in seen_missing:
                continue
            seen_missing.add(key)
            unique_missing.append(item)
        plan.missing = unique_missing

        for name, record in plan.packages.items():
            if record.kind == KIND_BINARY:
                plan.binary_packages.append(name)
            else:
                plan.source_packages.append(name)
        plan.binary_packages = sorted(set(plan.binary_packages))
        plan.source_packages = sorted(set(plan.source_packages))

        # Topological order based on resolved edges.
        plan.order = self._topological_order(plan)
        plan.cycles = self._detect_cycles(plan)
        if not include_build_dependencies:
            plan.notes.append(
                "Build dependencies were requested but may be required by xbps-src."
            )
        return plan

    def _resolve_package(
        self,
        package_name: str,
        plan: DependencyPlan,
        current_path: list[str],
        depth: int,
        max_depth: int,
    ) -> None:
        if depth > max_depth:
            plan.notes.append(
                f"Stopped resolving '{package_name}' at depth {max_depth}."
            )
            return
        record = plan.packages.get(package_name)
        if record is None:
            record = select_resolved_candidate(self.manager, package_name)
            if record is None:
                return
            plan.packages[package_name] = record

        if package_name in current_path:
            # Cycle detected; do not recurse again.
            cycle = current_path[current_path.index(package_name):] + [package_name]
            if cycle not in plan.cycles:
                plan.cycles.append(cycle)
            return

        requirements = dependency_entries_from_record(record, self.config)
        plan.requirements[package_name] = [
            req
            for values in requirements.values()
            for req in values
        ]

        next_path = [*current_path, package_name]
        for dep_type, reqs in requirements.items():
            for req in reqs:
                candidate = select_resolved_candidate(self.manager, req.name)
                if candidate is None:
                    edge = DependencyEdge(
                        source=package_name,
                        dependency=req.name,
                        dependency_type=dep_type,
                        status="missing",
                        reason=f"checked configured repositories; no match for '{req.name}'",
                    )
                    plan.edges.append(edge)
                    plan.missing.append(
                        {
                            "package": package_name,
                            "dependency": req.name,
                            "dependency_type": dep_type,
                            "constraint": req.constraint,
                            "checked": "configured repositories in priority order",
                            "reason": "dependency not found",
                        }
                    )
                    continue

                edge = DependencyEdge(
                    source=package_name,
                    dependency=req.name,
                    dependency_type=dep_type,
                    resolved_name=candidate.name,
                    resolved_kind=candidate.kind,
                    resolved_origin=candidate.origin,
                    resolved_repository=candidate.repository,
                    status="resolved",
                    reason="found in configured repositories",
                )
                plan.edges.append(edge)

                if candidate.name not in plan.packages:
                    plan.packages[candidate.name] = candidate
                    self._resolve_package(
                        candidate.name, plan, next_path, depth + 1, max_depth
                    )

    def _topological_order(self, plan: DependencyPlan) -> list[str]:
        indegree: dict[str, int] = {name: 0 for name in plan.packages}
        adjacency: dict[str, set[str]] = defaultdict(set)
        for edge in plan.edges:
            if edge.status != "resolved":
                continue
            if edge.source not in indegree or edge.resolved_name not in indegree:
                continue
            if edge.resolved_name not in adjacency[edge.source]:
                adjacency[edge.source].add(edge.resolved_name)
        # indegree counts incoming resolved edges
        for source, targets in adjacency.items():
            for target in targets:
                indegree[target] = indegree.get(target, 0) + 1
        # Ensure all nodes present
        for name in plan.packages:
            indegree.setdefault(name, 0)
        queue = deque(sorted(name for name, degree in indegree.items() if degree == 0))
        order: list[str] = []
        working = dict(indegree)
        while queue:
            node = queue.popleft()
            order.append(node)
            for target in sorted(adjacency.get(node, ())):
                working[target] -= 1
                if working[target] == 0:
                    queue.append(target)
        # Append any remaining nodes (cycle participants) deterministically.
        for name in sorted(plan.packages):
            if name not in order:
                order.append(name)
        return order

    def _detect_cycles(self, plan: DependencyPlan) -> list[list[str]]:
        # Use DFS over resolved edges.
        adjacency: dict[str, set[str]] = defaultdict(set)
        for edge in plan.edges:
            if edge.status == "resolved" and edge.resolved_name:
                adjacency[edge.source].add(edge.resolved_name)
        cycles: list[list[str]] = []
        color: dict[str, int] = defaultdict(int)  # 0 unvisited, 1 visiting, 2 done
        stack: list[str] = []

        def visit(node: str) -> None:
            color[node] = 1
            stack.append(node)
            for target in sorted(adjacency.get(node, ())):
                if color[target] == 0:
                    visit(target)
                elif color[target] == 1:
                    start = stack.index(target)
                    cycle = stack[start:] + [target]
                    if cycle not in cycles:
                        cycles.append(cycle)
            stack.pop()
            color[node] = 2

        for node in sorted(plan.packages):
            if color[node] == 0:
                visit(node)
        # Prefer already detected cycles from recursion if present.
        if plan.cycles and not cycles:
            return plan.cycles
        return cycles


def resolve_dependencies(
    config: Config,
    package_name: str,
    *,
    manager: RepositoryManager | None = None,
    max_depth: int = 64,
    include_build_dependencies: bool = True,
) -> DependencyPlan:
    """Convenience function for dependency resolution."""
    resolver = DependencyResolver(config, manager=manager)
    return resolver.resolve(
        package_name,
        max_depth=max_depth,
        include_build_dependencies=include_build_dependencies,
    )


def build_dependency_graph(
    config: Config,
    package_name: str,
    **kwargs: Any,
) -> DependencyPlan:
    """Alias for resolve_dependencies."""
    return resolve_dependencies(config, package_name, **kwargs)


def detect_cycles(graph: Any) -> list[list[str]]:
    """Detect cycles in a plan or adjacency mapping."""
    if isinstance(graph, DependencyPlan):
        resolver = DependencyResolver.__new__(DependencyResolver)
        return resolver._detect_cycles(graph)
    if isinstance(graph, dict):
        # Assume mapping source -> list of dependency names.
        cycles: list[list[str]] = []
        color: dict[str, int] = {}
        stack: list[str] = []

        def visit(node: str) -> None:
            color[node] = 1
            stack.append(node)
            for target in sorted(graph.get(node, ())):
                if color.get(target, 0) == 0:
                    visit(target)
                elif color.get(target, 0) == 1:
                    start = stack.index(target)
                    cycle = stack[start:] + [target]
                    if cycle not in cycles:
                        cycles.append(cycle)
            stack.pop()
            color[node] = 2

        for node in sorted(graph):
            if color.get(node, 0) == 0:
                visit(node)
        return cycles
    return []


def dependency_plan_to_text(plan: DependencyPlan) -> str:
    """Render a short human-readable dependency plan."""
    lines: list[str] = [f"Dependency plan for '{plan.root}':"]
    if plan.missing:
        lines.append("Missing dependencies:")
        for item in plan.missing:
            lines.append(
                f"  - {item.get('dependency')} ({item.get('dependency_type')}) "
                f"required by {item.get('package')}"
            )
    if plan.cycles:
        lines.append("Cycles detected:")
        for cycle in plan.cycles:
            lines.append("  - " + " -> ".join(cycle))
    lines.append("Resolution order:")
    for name in plan.order:
        record = plan.packages.get(name)
        kind = record.kind if record is not None else "unknown"
        origin = record.origin if record is not None else "unknown"
        lines.append(f"  - {name} ({kind}, {origin})")
    if not plan.order:
        lines.append("  (none)")
    return "\n".join(lines)


# Compatibility aliases.
DependencyGraph = DependencyPlan
resolve = resolve_dependencies
Resolver = DependencyResolver


__all__ = [
    "DEPENDENCY_TYPES",
    "DependencyEdge",
    "DependencyPlan",
    "DependencyRequirement",
    "DependencyResolver",
    "build_dependency_graph",
    "detect_cycles",
    "dependency_entries_from_record",
    "dependency_plan_to_text",
    "parse_dependencies",
    "parse_dependency_entry",
    "resolve",
    "resolve_dependencies",
    "select_resolved_candidate",
]
