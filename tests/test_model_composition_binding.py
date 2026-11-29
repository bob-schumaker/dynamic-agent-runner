"""Tests for construction-time model-composition package binding."""

from __future__ import annotations

from pathlib import Path
import json
import shutil

import pytest

from dynamic_agent_runner import (
    LocalModelContentStore as PublicLocalModelContentStore,
    ModelCompositionRequest as PublicModelCompositionRequest,
    ModelSourceReference as PublicModelSourceReference,
    write_model_composition_lock as public_write_model_composition_lock,
)
from dynamic_agent_runner.local_model_content_store import LocalModelContentStore
from dynamic_agent_runner.workflow_host.model_composition import (
    ModelCompositionError,
    ModelCompositionRequest,
    ModelSourceReference,
    write_model_composition_lock,
)
from dynamic_agent_runner.workflow_host.model_materials import (
    parse_model_dependency_lock,
)
from dynamic_agent_runner.workflow_host.authoring_output import (
    build_authored_package_manifest,
)


def test_construction_model_composition_api_is_public() -> None:
    assert PublicLocalModelContentStore is LocalModelContentStore
    assert PublicModelCompositionRequest is ModelCompositionRequest
    assert PublicModelSourceReference is ModelSourceReference
    assert public_write_model_composition_lock is write_model_composition_lock


def test_construction_binds_path_free_lock_before_package_manifest(
    tmp_path: Path,
) -> None:
    model_file = tmp_path / "model.Q4_K_M.gguf"
    model_file.write_bytes(b"GGUF fake weights")
    package_root = tmp_path / "package"
    package_root.mkdir()
    store = LocalModelContentStore(tmp_path / "host-store")

    lock = write_model_composition_lock(
        package_root,
        ModelCompositionRequest(
            "llama-cpp-single-gguf-v1",
            [ModelSourceReference("local_path", str(model_file))],
        ),
        logical_model_id="workflow-model",
        local_store=store,
    )

    lock_path = package_root / "model-materials.json"
    assert lock_path.read_bytes() == lock.canonical_bytes
    assert parse_model_dependency_lock(lock_path.read_bytes()).digest == lock.digest
    assert str(model_file).encode() not in lock_path.read_bytes()
    assert not (package_root / "package-manifest.json").exists()


def test_construction_refuses_model_change_after_package_identity(
    tmp_path: Path,
) -> None:
    package_root = tmp_path / "package"
    package_root.mkdir()
    (package_root / "package-manifest.json").write_text("{}", encoding="utf-8")
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"GGUF fake weights")
    store = LocalModelContentStore(tmp_path / "host-store")

    with pytest.raises(ModelCompositionError, match="package_already_finalized"):
        write_model_composition_lock(
            package_root,
            ModelCompositionRequest(
                "llama-cpp-single-gguf-v1",
                [ModelSourceReference("local_path", str(model_file))],
            ),
            logical_model_id="workflow-model",
            local_store=store,
        )


def test_construction_refuses_symlinked_package_lock_target(tmp_path: Path) -> None:
    package_root = tmp_path / "package"
    package_root.mkdir()
    target = tmp_path / "outside.json"
    target.write_text("{}", encoding="utf-8")
    (package_root / "model-materials.json").symlink_to(target)
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"GGUF fake weights")
    store = LocalModelContentStore(tmp_path / "host-store")

    with pytest.raises(ModelCompositionError, match="package_binding_unavailable"):
        write_model_composition_lock(
            package_root,
            ModelCompositionRequest(
                "llama-cpp-single-gguf-v1",
                [ModelSourceReference("local_path", str(model_file))],
            ),
            logical_model_id="workflow-model",
            local_store=store,
        )

    assert target.read_text(encoding="utf-8") == "{}"


def test_model_lock_is_included_in_final_package_identity(tmp_path: Path) -> None:
    package_root = tmp_path / "package"
    shutil.copytree(
        Path(__file__).resolve().parent
        / ".."
        / "specs"
        / "agent-engineering-plugin-migration"
        / "legacy-dar-authoring"
        / "templates",
        package_root,
    )
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"GGUF fake weights")
    store = LocalModelContentStore(tmp_path / "host-store")
    lock = write_model_composition_lock(
        package_root,
        ModelCompositionRequest(
            "llama-cpp-single-gguf-v1",
            [ModelSourceReference("local_path", str(model_file))],
        ),
        logical_model_id="workflow-model",
        local_store=store,
    )

    manifest = json.loads(build_authored_package_manifest(package_root))

    assert manifest["model_materials_digest"] == lock.digest
    assert any(item["path"] == "model-materials.json" for item in manifest["files"])
