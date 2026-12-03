"""Tests for deterministic validation of external authoring package output."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from dynamic_agent_runner.workflow_host.authoring_materials import (  # noqa: E402
    AuthoringMaterialProjectionMember,
    AuthoringMaterialSetProjection,
)
from dynamic_agent_runner.workflow_host.authoring_output import (  # noqa: E402
    AuthoringOutputError,
    build_authored_package_manifest,
    finalize_authored_package,
    validate_authored_package,
    write_authored_package_manifest,
)
from dynamic_agent_runner.workflow_host.capabilities import (  # noqa: E402
    CapabilityRequirements,
)
from dynamic_agent_runner.workflow_host.package_sources import (  # noqa: E402
    PackageSourceSelectionPolicy,
)
from dynamic_agent_runner.workflow_host.staging import PrivatePackageStager  # noqa: E402
from dynamic_agent_runner.workflow_host.state import PrivateStateStore  # noqa: E402


NOW = datetime(2026, 8, 24, tzinfo=UTC)
TEMPLATE_ROOT = (
    Path(__file__).resolve().parents[1]
    / "specs"
    / "agent-engineering-plugin-migration"
    / "legacy-dar-authoring"
    / "templates"
)


def _projection(
    *members: AuthoringMaterialProjectionMember,
) -> AuthoringMaterialSetProjection:
    return AuthoringMaterialSetProjection(
        material_set_id="v1.material-set.authoring",
        members=members,
        expires_at=NOW,
    )


def _member(*, content: str, disposition: str) -> AuthoringMaterialProjectionMember:
    return AuthoringMaterialProjectionMember(
        artifact_id="v1.material.example",
        digest="a" * 64,
        role="example",
        disposition=disposition,
        content=content,
    )


def test_validates_a_dar_package_without_exposing_paths_or_material_content(
    tmp_path: Path,
) -> None:
    package = tmp_path / "generated-package"
    shutil.copytree(TEMPLATE_ROOT, package)
    write_authored_package_manifest(package)

    result = validate_authored_package(
        package_root=package,
        materials=_projection(
            _member(content="private design brief", disposition="reference_only")
        ),
    )

    assert result.package_id == "dar-authoring-no-tool-template"
    assert len(result.package_digest) == 64
    assert len(result.descriptor_digest) == 64
    assert result.file_count == 4
    assert str(package) not in repr(result)
    assert "private design brief" not in repr(result)


def test_rejects_reference_only_authoring_material_in_generated_package(
    tmp_path: Path,
) -> None:
    package = tmp_path / "generated-package"
    shutil.copytree(TEMPLATE_ROOT, package)
    design = package / "agent-design.md"
    design.write_text(
        design.read_text(encoding="utf-8") + "\nsecret design brief\n",
        encoding="utf-8",
    )

    with pytest.raises(AuthoringOutputError, match="reference-only"):
        finalize_authored_package(
            package_root=package,
            materials=_projection(
                _member(content="secret design brief", disposition="reference_only")
            ),
        )
    assert not (package / "package-manifest.json").exists()


def test_rejects_a_generated_package_without_its_canonical_manifest(
    tmp_path: Path,
) -> None:
    package = tmp_path / "generated-package"
    shutil.copytree(TEMPLATE_ROOT, package)

    with pytest.raises(AuthoringOutputError, match="manifest"):
        validate_authored_package(package_root=package, materials=_projection())


def test_authoring_manifest_writer_matches_the_deterministic_package_manifest(
    tmp_path: Path,
) -> None:
    package = tmp_path / "generated-package"
    shutil.copytree(TEMPLATE_ROOT, package)

    assert write_authored_package_manifest(package) == (
        build_authored_package_manifest(package)
    )
    assert (package / "package-manifest.json").read_bytes() == (
        build_authored_package_manifest(package)
    )


def test_authored_manifest_binds_capability_requirements_for_host_staging(
    tmp_path: Path,
) -> None:
    package = tmp_path / "generated-package"
    shutil.copytree(TEMPLATE_ROOT, package)
    requirements = CapabilityRequirements()
    descriptor_path = package / "workflow-descriptor.yaml"
    descriptor = yaml.safe_load(descriptor_path.read_text(encoding="utf-8"))
    descriptor["capability_requirements"] = {
        "format_version": 1,
        "required_capabilities": [],
        "capability_requirements_digest": requirements.digest,
        "bindings": {},
    }
    descriptor_path.write_text(yaml.safe_dump(descriptor), encoding="utf-8")

    finalize_authored_package(package_root=package, materials=_projection())

    store = PrivateStateStore(tmp_path / "state")
    source = PackageSourceSelectionPolicy(allowed_root=tmp_path, store=store)
    handle = source.select_directory(package, now=NOW)
    staged = PrivatePackageStager(store=store, private_root=tmp_path / "staged").stage(
        handle, now=NOW
    )

    manifest = json.loads((staged.root / "package-manifest.json").read_text())
    assert manifest["capability_requirements_digest"] == requirements.digest


def test_rejects_symlinked_or_invalid_generated_package_files(tmp_path: Path) -> None:
    package = tmp_path / "generated-package"
    shutil.copytree(TEMPLATE_ROOT, package)
    (package / "agent-design.md").unlink()
    (package / "agent-design.md").symlink_to("agent-runtime.yaml")

    with pytest.raises(AuthoringOutputError, match="package structure"):
        validate_authored_package(package_root=package, materials=_projection())
