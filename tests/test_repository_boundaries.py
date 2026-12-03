from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


_SCRIPT = Path(__file__).parents[1] / "scripts" / "check_repository_boundaries.py"
_SPEC = importlib.util.spec_from_file_location("repository_boundaries", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
checker = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(checker)


def _project(root: Path, name: str, dependencies: list[str] | None = None) -> Path:
    package = name.replace("-", "_")
    root.mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text(
        "[project]\n"
        f'name = "{name}"\n'
        "version = '0.1.0'\n"
        f"dependencies = {dependencies or []!r}\n",
        encoding="utf-8",
    )
    source = root / "src" / package
    source.mkdir(parents=True)
    (source / "__init__.py").write_text("", encoding="utf-8")
    return root


def test_current_dar_has_no_sibling_import_or_dependency() -> None:
    errors = checker.check_repository(Path(__file__).parents[1])
    assert errors == []


def test_dar_rejects_sibling_import_without_executing_source(tmp_path: Path) -> None:
    dar = _project(tmp_path / "dar", "dynamic-agent-runner")
    module = dar / "src/dynamic_agent_runner/forbidden.py"
    module.write_text(
        'import dynamic_agent_examples\nraise RuntimeError("must not execute")\n',
        encoding="utf-8",
    )
    assert any(
        "forbidden sibling import" in error for error in checker.check_repository(dar)
    )


@pytest.mark.parametrize(
    "sibling", ["dynamic-agent-adapters", "dynamic-agent-examples"]
)
def test_dar_rejects_sibling_dependency(tmp_path: Path, sibling: str) -> None:
    dar = _project(tmp_path / "dar", "dynamic-agent-runner", [sibling])
    assert any(
        "forbidden sibling dependency" in error
        for error in checker.check_repository(dar)
    )


def test_dependency_graph_allows_only_downstream_edges(tmp_path: Path) -> None:
    dar = _project(tmp_path / "dar", "dynamic-agent-runner")
    adapters = _project(
        tmp_path / "adapters", "dynamic-agent-adapters", ["dynamic-agent-runner"]
    )
    examples = _project(
        tmp_path / "examples",
        "dynamic-agent-examples",
        ["dynamic-agent-runner", "dynamic-agent-adapters"],
    )
    assert checker.check_dependency_graph(dar, adapters, examples) == []


def test_dependency_graph_rejects_cycle(tmp_path: Path) -> None:
    dar = _project(tmp_path / "dar", "dynamic-agent-runner", ["dynamic-agent-examples"])
    adapters = _project(
        tmp_path / "adapters", "dynamic-agent-adapters", ["dynamic-agent-runner"]
    )
    examples = _project(
        tmp_path / "examples",
        "dynamic-agent-examples",
        ["dynamic-agent-adapters"],
    )
    assert any(
        "dependency cycle" in error
        for error in checker.check_dependency_graph(dar, adapters, examples)
    )
