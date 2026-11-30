"""Tests for host-owned authored-package output directories."""

from __future__ import annotations

import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from dynamic_agent_runner.workflow_host.authoring_outputs import (  # noqa: E402
    AuthoringOutputError,
    AuthoringOutputService,
)
from dynamic_agent_runner.workflow_host.state import PrivateStateStore  # noqa: E402


NOW = datetime(2026, 8, 24, tzinfo=UTC)


def _service(tmp_path: Path) -> tuple[AuthoringOutputService, Path]:
    output_root = tmp_path / "packages"
    output_root.mkdir()
    return (
        AuthoringOutputService(
            store=PrivateStateStore(tmp_path / "state"),
            owner="local-user",
            output_root=output_root,
            max_file_bytes=1024,
            output_ttl=timedelta(hours=1),
        ),
        output_root,
    )


def test_creates_an_opaque_output_and_atomically_writes_only_relative_files(
    tmp_path: Path,
) -> None:
    service, output_root = _service(tmp_path)
    output = service.create(package_name="document-helper", now=NOW)

    written = service.write_file(
        output_id=output.output_id,
        relative_path="skill-bundle/answer.md",
        content="answer the document",
        now=NOW,
    )

    assert output.output_id.startswith("v1.")
    assert output.package_name == "document-helper"
    assert written.relative_path == "skill-bundle/answer.md"
    assert written.byte_count == len("answer the document")
    assert len(written.content_hash) == 64
    assert written.executable is False
    assert (output_root / "document-helper" / "skill-bundle" / "answer.md").read_text(
        encoding="utf-8"
    ) == "answer the document"
    assert (
        stat.S_IMODE(
            (output_root / "document-helper" / "skill-bundle" / "answer.md")
            .stat()
            .st_mode
        )
        == 0o600
    )


def test_writes_an_executable_tool_asset_when_requested(tmp_path: Path) -> None:
    service, output_root = _service(tmp_path)
    output = service.create(package_name="document-helper", now=NOW)

    written = service.write_file(
        output_id=output.output_id,
        relative_path="tools/normalize_report",
        content="#!/usr/bin/env python3\n",
        executable=True,
        now=NOW,
    )

    asset = output_root / "document-helper" / "tools" / "normalize_report"
    assert written.executable is True
    assert stat.S_IMODE(asset.stat().st_mode) == 0o700


def test_executable_authored_files_must_be_under_tools(tmp_path: Path) -> None:
    service, _output_root = _service(tmp_path)
    output = service.create(package_name="document-helper", now=NOW)

    with pytest.raises(AuthoringOutputError, match="executable asset path is invalid"):
        service.write_file(
            output_id=output.output_id,
            relative_path="agent-runtime.yaml",
            content="not an executable asset",
            executable=True,
            now=NOW,
        )


@pytest.mark.parametrize("relative_path", ("../escape.txt", "/escape.txt", ".hidden"))
def test_rejects_paths_outside_the_owned_output_directory(
    tmp_path: Path, relative_path: str
) -> None:
    service, output_root = _service(tmp_path)
    output = service.create(package_name="document-helper", now=NOW)

    with pytest.raises(AuthoringOutputError, match="output path is invalid"):
        service.write_file(
            output_id=output.output_id,
            relative_path=relative_path,
            content="escape",
            now=NOW,
        )

    assert not (output_root.parent / "escape.txt").exists()


def test_rejects_symlinked_output_directories(tmp_path: Path) -> None:
    service, output_root = _service(tmp_path)
    output = service.create(package_name="document-helper", now=NOW)
    package = output_root / "document-helper"
    package.rmdir()
    package.symlink_to(tmp_path)

    with pytest.raises(AuthoringOutputError, match="authoring output is unavailable"):
        service.write_file(
            output_id=output.output_id,
            relative_path="agent-design.md",
            content="escape",
            now=NOW,
        )


def test_consumed_output_cannot_be_written_through_a_fresh_service(
    tmp_path: Path,
) -> None:
    service, output_root = _service(tmp_path)
    output = service.create(package_name="document-helper", now=NOW)

    package_path = service.consume_package_path(output.output_id, now=NOW)
    fresh_service = AuthoringOutputService(
        store=PrivateStateStore(tmp_path / "state"),
        owner="local-user",
        output_root=output_root,
        max_file_bytes=1024,
        output_ttl=timedelta(hours=1),
    )

    assert package_path == output_root / "document-helper"
    with pytest.raises(AuthoringOutputError, match="authoring output is unavailable"):
        fresh_service.write_file(
            output_id=output.output_id,
            relative_path="agent-design.md",
            content="must not write after finalization",
            now=NOW,
        )
