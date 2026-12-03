"""Offline acceptance checks for the shared sibling repository scaffold."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


_SCRIPT = Path(__file__).parents[1] / "scripts" / "check_repo_scaffold.py"
_COMMANDS = (
    "poetry install --with dev --with docs",
    "poetry build",
    "poetry run pytest -q",
    "poetry run ruff check src tests",
    "make -C docs html",
)


@pytest.fixture
def checker():
    spec = importlib.util.spec_from_file_location("repo_scaffold", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _scaffold(root: Path, name: str = "dynamic-agent-adapters") -> None:
    files = {
        "pyproject.toml": f'''[project]
name = "{name}"
version = "0.1.0"
[tool.poetry]
packages = [{{include = "{name.replace("-", "_")}", from = "src"}}]
[tool.poetry.dependencies]
python = ">=3.13,<3.15"
[tool.poetry.group.dev.dependencies]
pytest = "*"
ruff = "*"
[tool.poetry.group.docs.dependencies]
sphinx = "*"
[build-system]
requires = ["poetry-core>=2.0.0"]
build-backend = "poetry.core.masonry.api"
''',
        "poetry.lock": "# fixture lockfile\n",
        ".mise.toml": '[tools]\npython = "3.14.6"\n',
        "README.md": "\n".join(_COMMANDS),
        f"src/{name.replace('-', '_')}/__init__.py": "",
        "tests/test_package.py": "",
        "scripts/check_repo_scaffold.py": "",
        "docs/files/index.rst": "Documentation\n=============\n",
        "docs/source/index.rst": "Documentation\n=============\n",
        "docs/source/conf.py": "",
        "docs/Makefile": "html:\n\tpoetry run sphinx-build -M html source build\n",
        ".github/workflows/ci.yml": "\n".join(_COMMANDS),
    }
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def test_empty_repository_reports_missing_scaffold(checker, tmp_path: Path) -> None:
    errors = checker.check_repository(tmp_path)
    assert any("pyproject.toml" in error for error in errors)
    assert any("docs/Makefile" in error for error in errors)
    assert any("CI" in error for error in errors)


def test_complete_scaffold_passes(checker, tmp_path: Path) -> None:
    _scaffold(tmp_path)
    assert checker.check_repository(tmp_path) == []


@pytest.mark.parametrize("location", ["README.md", ".github/workflows/ci.yml"])
def test_missing_lifecycle_command_fails(
    checker, tmp_path: Path, location: str
) -> None:
    _scaffold(tmp_path)
    path = tmp_path / location
    path.write_text(path.read_text().replace("poetry build", ""), encoding="utf-8")
    assert any("poetry build" in error for error in checker.check_repository(tmp_path))


@pytest.mark.parametrize(
    "declaration",
    [
        '\n[project.optional-dependencies]\nexperiment = ["dynamic-agent-examples>=0.1"]\n',
        '\n[tool.poetry.group.dev.dependencies.dynamic_agent_examples]\npath = "../dynamic-agent-examples"\n',
    ],
)
def test_adapters_reject_examples_dependency_without_installing(
    checker, tmp_path: Path, declaration: str
) -> None:
    _scaffold(tmp_path)
    with (tmp_path / "pyproject.toml").open("a") as stream:
        stream.write(declaration)
    assert any(
        "forbidden dependency" in error for error in checker.check_repository(tmp_path)
    )


@pytest.mark.parametrize(
    "statement",
    ["import dynamic_agent_examples", "from dynamic_agent_examples.tools import tool"],
)
def test_adapters_reject_examples_import_without_executing(
    checker, tmp_path: Path, statement: str
) -> None:
    _scaffold(tmp_path)
    (tmp_path / "src/dynamic_agent_adapters/forbidden.py").write_text(
        f'{statement}\nraise RuntimeError("must never execute")\n', encoding="utf-8"
    )
    assert any(
        "forbidden import" in error for error in checker.check_repository(tmp_path)
    )


def test_examples_can_depend_on_adapters(checker, tmp_path: Path) -> None:
    _scaffold(tmp_path, "dynamic-agent-examples")
    with (tmp_path / "pyproject.toml").open("a") as stream:
        stream.write(
            '\n[project.optional-dependencies]\nadapters = ["dynamic-agent-adapters>=0.1"]\n'
        )
    assert checker.check_repository(tmp_path) == []


def test_transformer_must_be_declared(checker, tmp_path: Path) -> None:
    _scaffold(tmp_path)
    (tmp_path / "docs/Makefile").write_text(
        "html:\n\tvaguely-literate files/index.rst\n"
    )
    assert any(
        "vaguely-literate" in error for error in checker.check_repository(tmp_path)
    )
