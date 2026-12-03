#!/usr/bin/env python3
"""Check the shared sibling repository scaffold without installing or importing it."""

from __future__ import annotations

import argparse
import ast
from pathlib import Path
import re
import tomllib


_COMMANDS = (
    "poetry install --with dev --with docs",
    "poetry build",
    "poetry run pytest -q",
    "poetry run ruff check src tests",
    "make -C docs html",
)
_REQUIRED_FILES = (
    "pyproject.toml",
    "poetry.lock",
    ".mise.toml",
    "README.md",
    "scripts/check_repo_scaffold.py",
    "docs/Makefile",
    "docs/source/conf.py",
)
_REQUIRED_DIRECTORIES = ("src", "tests", "scripts", "docs/files", "docs/source")
_FORBIDDEN_DEPENDENCY = re.compile(
    r"(?i)(?<![\w.-])dynamic[-_.]agent[-_.]examples(?![\w.-])"
)


def _dependency_names(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value).union(*(_dependency_names(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(_dependency_names(item) for item in value))
    return {value} if isinstance(value, str) else set()


def check_repository(root: Path) -> list[str]:
    """Return actionable scaffold and dependency-direction errors for one repository."""
    errors = [
        f"missing required file: {path}"
        for path in _REQUIRED_FILES
        if not (root / path).is_file()
    ]
    errors.extend(
        f"missing required directory: {path}"
        for path in _REQUIRED_DIRECTORIES
        if not (root / path).is_dir()
    )
    workflows = sorted((root / ".github/workflows").glob("*.y*ml"))
    if not workflows:
        errors.append("missing CI workflow: .github/workflows/*.yml")
    for label, paths in (("README.md", [root / "README.md"]), ("CI", workflows)):
        text = "\n".join(
            path.read_text(encoding="utf-8") for path in paths if path.is_file()
        )
        errors.extend(
            f"{label} missing lifecycle command: {command}"
            for command in _COMMANDS
            if command not in text
        )
    metadata_path = root / "pyproject.toml"
    if not metadata_path.is_file():
        return errors
    try:
        metadata = tomllib.loads(metadata_path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return errors + [f"invalid pyproject.toml: {exc}"]
    errors.extend(_check_metadata(root, metadata))
    docs_errors, dependencies = _check_docs(root, metadata)
    errors.extend(docs_errors)
    name = metadata.get("project", {}).get(
        "name", metadata.get("tool", {}).get("poetry", {}).get("name")
    )
    if name == "dynamic-agent-adapters":
        errors.extend(_check_dependency_direction(root, dependencies))
    return errors


def _check_metadata(root: Path, metadata: dict) -> list[str]:
    errors: list[str] = []
    project = metadata.get("project", {})
    poetry = metadata.get("tool", {}).get("poetry", {})
    name = project.get("name", poetry.get("name", ""))
    if name not in {"dynamic-agent-adapters", "dynamic-agent-examples"}:
        errors.append("project name must identify a sibling repository")
    if not project.get("version", poetry.get("version")):
        errors.append("missing package version")
    package = name.replace("-", "_")
    if not (root / "src" / package / "__init__.py").is_file():
        errors.append(f"missing importable package: src/{package}/__init__.py")
    if (
        metadata.get("build-system", {}).get("build-backend")
        != "poetry.core.masonry.api"
    ):
        errors.append("build-system must use poetry.core.masonry.api")
    if not any(
        "poetry-core" in item
        for item in metadata.get("build-system", {}).get("requires", [])
    ):
        errors.append("build-system must provision poetry-core")
    if not poetry.get("dependencies", {}).get("python"):
        errors.append("missing Poetry Python compatibility range")
    groups = poetry.get("group", {})
    for group, dependencies in (("dev", ("pytest", "ruff")), ("docs", ("sphinx",))):
        declared = groups.get(group, {}).get("dependencies", {})
        errors.extend(
            f"missing {group} dependency: {dependency}"
            for dependency in dependencies
            if dependency not in declared
        )
    return errors


def _check_docs(root: Path, metadata: dict) -> tuple[list[str], set[str]]:
    errors: list[str] = []
    project = metadata.get("project", {})
    poetry = metadata.get("tool", {}).get("poetry", {})
    groups = poetry.get("group", {})
    dependency_sections = [
        project.get("dependencies", []),
        project.get("optional-dependencies", {}),
        poetry.get("dependencies", {}),
    ]
    dependency_sections.extend(
        group.get("dependencies", {}) for group in groups.values()
    )
    dependencies = _dependency_names(dependency_sections)
    makefile = root / "docs/Makefile"
    if makefile.is_file() and "vaguely-literate" in makefile.read_text(
        encoding="utf-8"
    ):
        if not any(item.startswith("vaguely-literate") for item in dependencies):
            errors.append("docs/Makefile uses undeclared vaguely-literate dependency")
    for directory in ("docs/files", "docs/source"):
        if not any((root / directory).glob("*.rst")):
            errors.append(f"missing documentation pages: {directory}/*.rst")
    return errors, dependencies


def _check_dependency_direction(root: Path, dependencies: set[str]) -> list[str]:
    errors: list[str] = []
    errors.extend(
        f"forbidden dependency on examples: {item}"
        for item in sorted(dependencies)
        if _FORBIDDEN_DEPENDENCY.search(item)
    )
    for directory in ("src", "tests", "scripts"):
        for path in sorted((root / directory).rglob("*.py")):
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except SyntaxError as exc:
                errors.append(
                    f"invalid Python source: {path.relative_to(root)}: {exc.msg}"
                )
                continue
            for node in ast.walk(tree):
                names = (
                    [alias.name for alias in node.names]
                    if isinstance(node, ast.Import)
                    else [node.module or ""]
                    if isinstance(node, ast.ImportFrom) and node.level == 0
                    else []
                )
                if any(
                    item.split(".")[0] == "dynamic_agent_examples" for item in names
                ):
                    errors.append(
                        f"forbidden import of examples: {path.relative_to(root)}:{node.lineno}"
                    )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path.cwd())
    errors = check_repository(parser.parse_args(argv).root)
    if errors:
        print("\n".join(errors))
        return 1
    print("Repository scaffold checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
