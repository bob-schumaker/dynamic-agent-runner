#!/usr/bin/env python3
"""Check DAR's sibling dependency boundary without importing package code."""

from __future__ import annotations

import argparse
import ast
from pathlib import Path
import re
import tomllib


_PACKAGE_NAMES = {
    "dynamic-agent-runner",
    "dynamic-agent-adapters",
    "dynamic-agent-examples",
}
_FORBIDDEN_DAR_DEPENDENCIES = {
    "dynamic-agent-adapters",
    "dynamic-agent-examples",
}


def _normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _metadata(root: Path) -> dict:
    return tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))


def _dependency_names(value: object) -> set[str]:
    if isinstance(value, dict):
        return {_normalize(str(name)) for name in value} | set().union(
            *(_dependency_names(item) for item in value.values())
        )
    if isinstance(value, list):
        return set().union(*(_dependency_names(item) for item in value))
    if isinstance(value, str):
        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9_.-]*)", value)
        return {_normalize(match.group(1))} if match else set()
    return set()


def _declared_dependencies(metadata: dict) -> set[str]:
    project = metadata.get("project", {})
    poetry = metadata.get("tool", {}).get("poetry", {})
    sections: list[object] = [
        project.get("dependencies", []),
        project.get("optional-dependencies", {}),
        poetry.get("dependencies", {}),
    ]
    sections.extend(
        group.get("dependencies", {}) for group in poetry.get("group", {}).values()
    )
    return _dependency_names(sections)


def _python_files(root: Path):
    for directory in ("src", "tests", "scripts"):
        base = root / directory
        if not base.is_dir():
            continue
        yield from sorted(base.rglob("*.py"))


def _imports_sibling(node: ast.AST) -> bool:
    forbidden = {"dynamic_agent_adapters", "dynamic_agent_examples"}
    if isinstance(node, ast.Import):
        modules = [alias.name for alias in node.names]
    elif isinstance(node, ast.ImportFrom) and node.level == 0:
        modules = [node.module or ""]
    elif isinstance(node, ast.Call):
        function = node.func
        dynamic_import = (
            isinstance(function, ast.Name) and function.id == "__import__"
        ) or (isinstance(function, ast.Attribute) and function.attr == "import_module")
        modules = (
            [node.args[0].value]
            if dynamic_import
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
            else []
        )
    else:
        modules = []
    return any(name.split(".")[0] in forbidden for name in modules)


def _import_errors(root: Path) -> list[str]:
    errors: list[str] = []
    for path in _python_files(root):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError) as exc:
            errors.append(f"cannot inspect {path.relative_to(root)}: {exc}")
            continue
        errors.extend(
            f"forbidden sibling import: {path.relative_to(root)}:{node.lineno}"
            for node in ast.walk(tree)
            if _imports_sibling(node)
        )
    return errors


def check_repository(root: Path) -> list[str]:
    """Check DAR metadata and Python sources for sibling dependencies/imports."""
    try:
        metadata = _metadata(root)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return [f"cannot read DAR project metadata: {exc}"]
    name = _normalize(metadata.get("project", {}).get("name", ""))
    errors = (
        []
        if name == "dynamic-agent-runner"
        else ["project metadata is not dynamic-agent-runner"]
    )
    errors.extend(
        f"forbidden sibling dependency: {name}"
        for name in sorted(
            _declared_dependencies(metadata) & _FORBIDDEN_DAR_DEPENDENCIES
        )
    )
    errors.extend(_import_errors(root))
    return errors


def check_dependency_graph(
    dar_root: Path, adapters_root: Path, examples_root: Path
) -> list[str]:
    """Validate the three package edges and reject dependency cycles."""
    roots = {
        "dynamic-agent-runner": dar_root,
        "dynamic-agent-adapters": adapters_root,
        "dynamic-agent-examples": examples_root,
    }
    graph, errors = _dependency_graph(roots)

    allowed = {
        "dynamic-agent-runner": set(),
        "dynamic-agent-adapters": {"dynamic-agent-runner"},
        "dynamic-agent-examples": {
            "dynamic-agent-runner",
            "dynamic-agent-adapters",
        },
    }
    for package, dependencies in graph.items():
        errors.extend(
            f"forbidden dependency edge: {package} -> {dependency}"
            for dependency in sorted(dependencies - allowed[package])
        )
    errors.extend(_cycle_errors(graph))
    return errors


def _dependency_graph(roots: dict[str, Path]) -> tuple[dict[str, set[str]], list[str]]:
    graph: dict[str, set[str]] = {}
    errors: list[str] = []
    for package, root in roots.items():
        try:
            metadata = _metadata(root)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"cannot read {package} project metadata: {exc}")
            continue
        actual_name = _normalize(metadata.get("project", {}).get("name", ""))
        if actual_name != package:
            errors.append(f"expected {package} project at {root}")
        graph[package] = _declared_dependencies(metadata) & _PACKAGE_NAMES

    return graph, errors


def _cycle_errors(graph: dict[str, set[str]]) -> list[str]:
    errors: list[str] = []
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(package: str, path: tuple[str, ...]) -> None:
        if package in visiting:
            cycle = " -> ".join((*path, package))
            errors.append(f"dependency cycle: {cycle}")
            return
        if package in visited:
            return
        visiting.add(package)
        for dependency in sorted(graph.get(package, set())):
            if dependency in graph:
                visit(dependency, (*path, package))
        visiting.remove(package)
        visited.add(package)

    for package in sorted(graph):
        visit(package, ())
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dar_root", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--adapters-root", type=Path)
    parser.add_argument("--examples-root", type=Path)
    args = parser.parse_args(argv)
    errors = check_repository(args.dar_root)
    if bool(args.adapters_root) != bool(args.examples_root):
        errors.append("provide both --adapters-root and --examples-root")
    elif args.adapters_root and args.examples_root:
        errors.extend(
            check_dependency_graph(
                args.dar_root, args.adapters_root, args.examples_root
            )
        )
    if errors:
        print("\n".join(errors))
        return 1
    print("Repository boundary checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
