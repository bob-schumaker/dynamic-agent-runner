"""Fake-only coverage for host-owned local-model preparation."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

import pytest


def _digest(content: bytes) -> str:
    return sha256(content).hexdigest()


def _transformers_peft_recipe() -> object:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelArtifact,
        LocalModelPreparationRecipe,
        TRANSFORMERS_PEFT_SINGLE_IMAGE_V1,
    )

    base_roles = (
        "base_config",
        "base_generation_config",
        "base_chat_template",
        "base_weight_index",
        "base_weight_1",
        "base_weight_2",
        "processor_config",
        "processor_tokenizer",
        "processor_tokenizer_config",
        "processor_vocab",
        "processor_merges",
    )
    artifacts = tuple(
        LocalModelArtifact(
            role, "test/model", "0" * 40, f"{role}.bin", "0" * 64, "base"
        )
        for role in base_roles
    ) + tuple(
        LocalModelArtifact(
            role, "test/adapter", "1" * 40, f"{role}.bin", "1" * 64, "adapter"
        )
        for role in ("adapter_config", "adapter_weights")
    )
    return LocalModelPreparationRecipe(
        model_id="test-multimodal-model",
        adapter_id="test-transformers-peft-adapter",
        runner_id="transformers-peft-v1",
        artifacts=artifacts,
        transformation=None,
        loader_profile=TRANSFORMERS_PEFT_SINGLE_IMAGE_V1,
    )


QWEN25_VL_3B_FLOORPLAN_GRPO_TRANSFORMERS_PEFT_RECIPE = _transformers_peft_recipe()


def _transformers_materials_mapping() -> dict[str, object]:
    recipe = _transformers_peft_recipe()
    return {
        "format_version": 3,
        "logical_model_id": recipe.model_id,
        "runner_contract": {"id": "transformers-generate-v1", "version": "1"},
        "loader_profile_contract": {
            "id": "transformers-peft-single-image-v1",
            "version": "1",
        },
        "preparation": [],
        "sources": sorted(
            [
                {
                    "filename": artifact.filename,
                    "group": artifact.group,
                    "repository": artifact.repo_id,
                    "revision": artifact.revision,
                    "role": artifact.role,
                    "sha256": artifact.sha256,
                    "source_type": "huggingface_file",
                }
                for artifact in recipe.artifacts
            ],
            key=lambda source: source["role"],
        ),
    }


def _recipe() -> object:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelArtifact,
        LocalModelPreparationRecipe,
        LocalModelTransformation,
    )

    return LocalModelPreparationRecipe(
        model_id="example-floorplan",
        adapter_id="example-vision-adapter",
        artifacts=(
            LocalModelArtifact(
                role="base_model",
                repo_id="example/base",
                revision="base-revision",
                filename="base.gguf",
                sha256=_digest(b"base"),
            ),
            LocalModelArtifact(
                role="vision_projector",
                repo_id="example/base",
                revision="base-revision",
                filename="projector.gguf",
                sha256=_digest(b"projector"),
            ),
            LocalModelArtifact(
                role="source_lora",
                repo_id="example/adapter",
                revision="adapter-revision",
                filename="adapter.safetensors",
                sha256=_digest(b"adapter"),
            ),
            LocalModelArtifact(
                role="lora_metadata",
                repo_id="example/adapter",
                revision="adapter-revision",
                filename="adapter_config.json",
                sha256=_digest(b"metadata"),
            ),
        ),
        transformation=LocalModelTransformation(
            converter_revision="converter-revision",
            output_role="adapter",
            output_filename="adapter.gguf",
            output_sha256=_digest(b"GGUF converted"),
        ),
    )


def test_catalog_requires_unique_runner_aware_recipe_keys() -> None:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelPreparationCatalog,
        LocalModelPreparationUnavailable,
    )

    recipe = _recipe()
    duplicate = _recipe()

    with pytest.raises(LocalModelPreparationUnavailable, match="recipe_invalid"):
        LocalModelPreparationCatalog((recipe, duplicate))  # type: ignore[arg-type]


def test_native_recipe_is_ready_without_a_gguf_transformation(tmp_path: Path) -> None:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelArtifact,
        LocalModelPreparationCatalog,
        LocalModelPreparationRecipe,
        LocalModelPreparationService,
    )

    config = b'{"model_type":"qwen2_5_vl"}'
    weights = b"native weights"
    recipe = LocalModelPreparationRecipe(
        model_id="example-native-floorplan",
        adapter_id="example-native-adapter",
        runner_id="example-native-floorplan-runner-v1",
        recipe_id="example-native-floorplan-v1",
        artifacts=(
            LocalModelArtifact(
                role="base/config.json",
                repo_id="example/base",
                revision="base-revision",
                filename="config.json",
                sha256=_digest(config),
                group="base",
            ),
            LocalModelArtifact(
                role="base/model.safetensors",
                repo_id="example/base",
                revision="base-revision",
                filename="model.safetensors",
                sha256=_digest(weights),
                group="base",
            ),
        ),
        transformation=None,
    )
    service = LocalModelPreparationService(
        catalog=LocalModelPreparationCatalog((recipe,)), cache_root=tmp_path / "cache"
    )
    for artifact, content in zip(recipe.artifacts, (config, weights), strict=True):
        path = service.source_path(recipe, artifact)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    prepared = service.resolve(
        model_id=recipe.model_id,
        adapter_id=recipe.adapter_id,
        runner_id=recipe.runner_id,
    )

    assert prepared.recipe_id == recipe.recipe_id
    assert prepared.recipe_digest == recipe.recipe_digest
    assert prepared.paths["base/config.json"].read_bytes() == config
    assert prepared.group_path("base") == prepared.paths["base/config.json"].parent


def test_qwen_native_recipe_uses_the_closed_transformers_peft_profile() -> None:
    from dynamic_agent_runner.local_model_preparation import (
        TRANSFORMERS_PEFT_SINGLE_IMAGE_V1,
    )

    recipe = QWEN25_VL_3B_FLOORPLAN_GRPO_TRANSFORMERS_PEFT_RECIPE

    assert recipe.runner_id == "transformers-peft-v1"
    assert recipe.loader_profile == TRANSFORMERS_PEFT_SINGLE_IMAGE_V1
    assert {item.role for item in recipe.artifacts if item.group == "adapter"} == {
        "adapter_config",
        "adapter_weights",
    }


def test_sealed_transformers_lock_derives_the_closed_preparation_recipe() -> None:
    from dynamic_agent_runner.local_model_preparation import (
        TRANSFORMERS_PEFT_SINGLE_IMAGE_V1,
        prepared_transformers_peft_recipe,
    )
    from dynamic_agent_runner.workflow_host.model_execution_binding import (
        ModelExecutionBinding,
    )
    from dynamic_agent_runner.workflow_host.model_materials import (
        parse_model_dependency_lock,
    )

    lock = parse_model_dependency_lock(_transformers_materials_mapping())
    binding = ModelExecutionBinding(
        logical_model_id=lock.logical_model_id,
        runner_contract_id=lock.runner_contract.contract_id,
        runner_contract_version=lock.runner_contract.version,
        loader_profile_contract_id=None,
        loader_profile_contract_version=None,
        material_lock_digest=lock.digest,
        capability_requirements_digest="a" * 64,
        runner_capability_id="model.execution.transformers-generate.v1",
        runner_capability_version="1",
        runner_capability_digest="b" * 64,
        execution_descriptor_digest="c" * 64,
        execution_abi_id="transformers-peft-generation-v1",
        execution_abi_version="1",
        execution_abi_contract_digest="d" * 64,
    )

    recipe = prepared_transformers_peft_recipe(lock=lock, binding=binding)

    assert recipe.model_id == lock.logical_model_id
    assert recipe.runner_id == "transformers-peft-v1"
    assert recipe.loader_profile == TRANSFORMERS_PEFT_SINGLE_IMAGE_V1
    assert tuple(item.role for item in recipe.artifacts) == tuple(
        source.role for source in lock.sources
    )


def test_catalog_rejects_incomplete_or_mismatched_transformers_peft_recipes() -> None:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelPreparationCatalog,
        LocalModelPreparationUnavailable,
        LocalModelPreparationRecipe,
        TRANSFORMERS_PEFT_SINGLE_IMAGE_V1,
    )

    recipe = QWEN25_VL_3B_FLOORPLAN_GRPO_TRANSFORMERS_PEFT_RECIPE
    incomplete = LocalModelPreparationRecipe(
        model_id=recipe.model_id,
        adapter_id=recipe.adapter_id,
        runner_id="transformers-peft-v1",
        recipe_id=recipe.recipe_id,
        artifacts=recipe.artifacts[:-1],
        transformation=None,
        loader_profile=TRANSFORMERS_PEFT_SINGLE_IMAGE_V1,
    )
    mismatched = LocalModelPreparationRecipe(
        model_id=recipe.model_id,
        adapter_id=recipe.adapter_id,
        runner_id="llama-cpp-v1",
        recipe_id=recipe.recipe_id,
        artifacts=recipe.artifacts,
        transformation=None,
        loader_profile=TRANSFORMERS_PEFT_SINGLE_IMAGE_V1,
    )

    for candidate in (incomplete, mismatched):
        with pytest.raises(LocalModelPreparationUnavailable, match="recipe_invalid"):
            LocalModelPreparationCatalog((candidate,))


def test_transformers_peft_preparation_materializes_one_private_group_root(
    tmp_path: Path,
) -> None:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelPreparationCatalog,
        LocalModelPreparationService,
    )

    content = b"fixture"
    recipe = replace(
        QWEN25_VL_3B_FLOORPLAN_GRPO_TRANSFORMERS_PEFT_RECIPE,
        artifacts=tuple(
            replace(artifact, sha256=_digest(content))
            for artifact in QWEN25_VL_3B_FLOORPLAN_GRPO_TRANSFORMERS_PEFT_RECIPE.artifacts
        ),
    )
    external_cache = tmp_path / "external-cache"
    for artifact in recipe.artifacts:
        source = (
            external_cache
            / f"models--{artifact.repo_id.replace('/', '--')}"
            / "snapshots"
            / artifact.revision
            / artifact.filename
        )
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(content)
    service = LocalModelPreparationService(
        catalog=LocalModelPreparationCatalog((recipe,)),
        cache_root=tmp_path / "private-cache",
        approved_cache_roots=(external_cache,),
        download_file=lambda *_args: pytest.fail("must reuse verified cache files"),
    )

    assert (
        service.prepare(
            model_id=recipe.model_id,
            adapter_id=recipe.adapter_id,
            runner_id=recipe.runner_id,
            authorized=False,
        ).status
        == "preparation_not_authorized"
    )
    assert (
        service.prepare(
            model_id=recipe.model_id,
            adapter_id=recipe.adapter_id,
            runner_id=recipe.runner_id,
            authorized=True,
        ).status
        == "ready"
    )
    prepared = service.resolve(
        model_id=recipe.model_id,
        adapter_id=recipe.adapter_id,
        runner_id=recipe.runner_id,
    )
    assert all(
        path.parent == service.source_path(recipe, artifact).parent
        for artifact, path in zip(
            recipe.artifacts, prepared.paths.values(), strict=True
        )
    )


def test_public_preparation_status_never_contains_private_paths(tmp_path: Path) -> None:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelPreparationCatalog,
        LocalModelPreparationService,
    )

    result = LocalModelPreparationService(
        catalog=LocalModelPreparationCatalog((_recipe(),)),
        cache_root=tmp_path / "private-model-cache",
    ).prepare(
        model_id="example-floorplan",
        adapter_id="example-vision-adapter",
        authorized=False,
    )

    assert result.status == "preparation_not_authorized"
    assert result.model_id == "example-floorplan"
    assert str(tmp_path) not in repr(result)
    assert not hasattr(result, "paths")


def test_complete_preparation_cache_hits_without_downloading_or_conversion(
    tmp_path: Path,
) -> None:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelPreparationCatalog,
        LocalModelPreparationService,
    )

    downloads: list[object] = []
    conversions: list[object] = []
    service = LocalModelPreparationService(
        catalog=LocalModelPreparationCatalog((_recipe(),)),
        cache_root=tmp_path / "cache",
        download_file=lambda reference, root: downloads.append((reference, root)),
        converter=lambda *_args: conversions.append("called"),
    )
    recipe = _recipe()
    for artifact in recipe.artifacts:  # type: ignore[union-attr]
        target = service.source_path(recipe, artifact)  # type: ignore[arg-type]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(
            {
                "base_model": b"base",
                "vision_projector": b"projector",
                "source_lora": b"adapter",
                "lora_metadata": b"metadata",
            }[artifact.role]
        )
    output = service.output_path(recipe)  # type: ignore[arg-type]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(b"GGUF converted")

    result = service.prepare(
        model_id="example-floorplan",
        adapter_id="example-vision-adapter",
        authorized=False,
    )

    assert result.status == "ready"
    assert downloads == []
    assert conversions == []
    assert (
        service.resolve(
            model_id="example-floorplan", adapter_id="example-vision-adapter"
        ).paths["adapter"]
        == output
    )


def test_preparation_materializes_only_the_matching_host_store_source(
    tmp_path: Path,
) -> None:
    from dynamic_agent_runner.local_model_content_store import LocalModelContentStore
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelArtifact,
        LocalModelPreparationCatalog,
        LocalModelPreparationRecipe,
        LocalModelPreparationService,
        LocalModelPreparationUnavailable,
    )

    source = tmp_path / "weights.safetensors"
    source.write_bytes(b"sealed local weights")
    construction_store = LocalModelContentStore(tmp_path / "construction-store")
    stored = construction_store.add_path(source)[0]
    artifact = LocalModelArtifact(
        role="model_weights",
        repo_id=None,
        revision=None,
        filename=stored.filename,
        sha256=stored.sha256,
        group="model",
        source_type="dar_content_store",
        store_id=construction_store.store_id,
    )
    recipe = LocalModelPreparationRecipe(
        model_id="workflow-model",
        adapter_id="dar-pattern:transformers-causal-lm-v1",
        runner_id="transformers-causal-lm-v1",
        artifacts=(artifact,),
        transformation=None,
    )
    downloads: list[object] = []
    matching = LocalModelPreparationService(
        catalog=LocalModelPreparationCatalog((recipe,)),
        cache_root=tmp_path / "matching-cache",
        local_store=LocalModelContentStore(tmp_path / "construction-store"),
        download_file=lambda *args: downloads.append(args),
    )

    prepared = matching.resolve(
        model_id=recipe.model_id,
        adapter_id=recipe.adapter_id,
        runner_id=recipe.runner_id,
    )
    assert prepared.paths["model_weights"].read_bytes() == b"sealed local weights"
    assert not downloads

    foreign = LocalModelPreparationService(
        catalog=LocalModelPreparationCatalog((recipe,)),
        cache_root=tmp_path / "foreign-cache",
        local_store=LocalModelContentStore(tmp_path / "foreign-store"),
        download_file=lambda *args: pytest.fail("local material must not use Hub"),
    )
    with pytest.raises(LocalModelPreparationUnavailable, match="material_unavailable"):
        foreign.resolve(
            model_id=recipe.model_id,
            adapter_id=recipe.adapter_id,
            runner_id=recipe.runner_id,
        )


def test_prepared_transformers_host_uses_the_host_bound_local_store(
    tmp_path: Path,
) -> None:
    from types import SimpleNamespace

    from dynamic_agent_runner.local_model_content_store import host_model_content_store
    from dynamic_agent_runner.local_model_preparation import (
        prepared_transformers_peft_recipe,
    )
    from dynamic_agent_runner.workflow_host.host import (
        _prepared_transformers_service,
        _write_prepared_transformers_configuration,
    )
    from dynamic_agent_runner.workflow_host.model_execution_binding import (
        ModelExecutionBinding,
    )
    from dynamic_agent_runner.workflow_host.model_materials import (
        MaterialContract,
        ModelDependencyLock,
        ModelMaterialSource,
    )

    original = _transformers_materials_mapping()
    store = host_model_content_store(tmp_path / "host")
    sources = []
    expected_content = {}
    for source in original["sources"]:
        path = tmp_path / source["filename"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source["filename"].encode("utf-8"))
        item = store.add_path(path)[0]
        expected_content[source["role"]] = source["filename"].encode("utf-8")
        sources.append(
            ModelMaterialSource(
                role=source["role"],
                group=source["group"],
                repository=None,
                revision=None,
                filename=item.filename,
                sha256=item.sha256,
                source_type="dar_content_store",
                store_id=store.store_id,
            )
        )
    lock = ModelDependencyLock(
        logical_model_id="sealed-local-image-model",
        runner_contract=MaterialContract("transformers-generate-v1", "1"),
        loader_profile_contract=MaterialContract(
            "transformers-peft-single-image-v1", "1"
        ),
        sources=tuple(sorted(sources, key=lambda item: item.role)),
        preparation=(),
        format_version=3,
    )
    binding = ModelExecutionBinding(
        logical_model_id=lock.logical_model_id,
        runner_contract_id=lock.runner_contract.contract_id,
        runner_contract_version=lock.runner_contract.version,
        loader_profile_contract_id=None,
        loader_profile_contract_version=None,
        material_lock_digest=lock.digest,
        capability_requirements_digest="a" * 64,
        runner_capability_id="model.execution.transformers-generate.v1",
        runner_capability_version="1",
        runner_capability_digest="b" * 64,
        execution_descriptor_digest="c" * 64,
        execution_abi_id="transformers-peft-generation-v1",
        execution_abi_version="1",
        execution_abi_contract_digest="d" * 64,
    )
    recipe = prepared_transformers_peft_recipe(lock=lock, binding=binding)
    _write_prepared_transformers_configuration(
        root=tmp_path / "host",
        binding=binding,
        lock=lock,
        recipe_digest=recipe.recipe_digest,
    )
    profile = SimpleNamespace(
        model_id=lock.logical_model_id,
        adapter_id=recipe.adapter_id,
        runner_id=recipe.runner_id,
    )

    _service, prepared = _prepared_transformers_service(
        root=tmp_path / "host", profile=profile
    )

    assert set(prepared.paths) == {source.role for source in lock.sources}
    assert {
        role: path.read_bytes() for role, path in prepared.paths.items()
    } == expected_content


@pytest.mark.parametrize(
    ("profile_id", "groups"),
    (
        (
            "transformers-causal-lm-v1",
            {"model": ("model_config", "model_weights", "model_tokenizer")},
        ),
        (
            "transformers-causal-lm-peft-v1",
            {
                "base": ("base_config", "base_weights", "base_tokenizer"),
                "adapter": ("adapter_config", "adapter_weights"),
            },
        ),
    ),
)
def test_composition_recipe_accepts_standard_causal_transformers_profiles(
    profile_id: str, groups: dict[str, tuple[str, ...]]
) -> None:
    from dynamic_agent_runner.local_model_preparation import (
        prepared_transformers_composition_recipe,
    )
    from dynamic_agent_runner.workflow_host.model_execution_binding import (
        derive_model_execution_binding,
    )
    from dynamic_agent_runner.workflow_host.capabilities import (
        CapabilityRequirement,
        CapabilityRequirements,
    )
    from dynamic_agent_runner.workflow_host.model_materials import (
        MaterialContract,
        ModelDependencyLock,
        ModelMaterialSource,
    )

    sources = tuple(
        ModelMaterialSource(
            role=role,
            group=group,
            repository="org/model",
            revision="a" * 40,
            filename=f"{role}.safetensors" if "weight" in role else f"{role}.json",
            sha256="b" * 64,
        )
        for group, roles in groups.items()
        for role in roles
    )
    lock = ModelDependencyLock(
        logical_model_id="new-model-identity",
        runner_contract=MaterialContract("transformers-generate-v1", "1"),
        loader_profile_contract=MaterialContract(profile_id, "1"),
        sources=tuple(sorted(sources, key=lambda item: item.role)),
        preparation=(),
        format_version=1,
    )
    requirements = CapabilityRequirements(
        (CapabilityRequirement("model.execution.test", "1", "c" * 64, ()),),
        {"runner": "model.execution.test"},
    )
    binding = derive_model_execution_binding(lock=lock, requirements=requirements)

    recipe = prepared_transformers_composition_recipe(lock=lock, binding=binding)

    assert recipe.runner_id == "transformers-generate-v1"
    assert recipe.loader_profile.profile_id == profile_id
    assert {(item.role, item.group) for item in recipe.artifacts} == {
        (source.role, source.group) for source in sources
    }


def test_causal_composition_configures_host_material_preparation(
    tmp_path: Path,
) -> None:
    from dynamic_agent_runner.local_model_content_store import host_model_content_store
    from dynamic_agent_runner.local_model_preparation import (
        prepared_transformers_composition_recipe,
    )
    from dynamic_agent_runner.workflow_host.host import (
        _create_model_adapter,
        _prepared_transformers_service,
        configure_prepared_transformers_host,
    )
    from dynamic_agent_runner.workflow_host.model_execution_binding import (
        ModelExecutionBinding,
    )
    from dynamic_agent_runner.workflow_host.model_materials import (
        MaterialContract,
        ModelDependencyLock,
        ModelMaterialSource,
    )
    from dynamic_agent_runner.workflow_host.profiles import (
        LocalModelProfileControlPlane,
    )
    from dynamic_agent_runner.workflow_host.state import PrivateStateStore

    root = tmp_path / "host"
    root.mkdir()
    store = host_model_content_store(root)
    sources = []
    for role, filename in (
        ("model_config", "config.json"),
        ("model_weights", "model.safetensors"),
        ("model_tokenizer", "tokenizer.json"),
    ):
        source_path = tmp_path / filename
        source_path.write_bytes(filename.encode())
        item = store.add_path(source_path)[0]
        sources.append(
            ModelMaterialSource(
                role=role,
                group="model",
                repository=None,
                revision=None,
                filename=item.filename,
                sha256=item.sha256,
                source_type="dar_content_store",
                store_id=store.store_id,
            )
        )
    lock = ModelDependencyLock(
        logical_model_id="standalone-causal-model",
        runner_contract=MaterialContract("transformers-generate-v1", "1"),
        loader_profile_contract=MaterialContract("transformers-causal-lm-v1", "1"),
        sources=tuple(sorted(sources, key=lambda source: source.role)),
        preparation=(),
        format_version=3,
    )
    binding = ModelExecutionBinding(
        logical_model_id=lock.logical_model_id,
        runner_contract_id=lock.runner_contract.contract_id,
        runner_contract_version=lock.runner_contract.version,
        loader_profile_contract_id=lock.loader_profile_contract.contract_id,
        loader_profile_contract_version=lock.loader_profile_contract.version,
        material_lock_digest=lock.digest,
        capability_requirements_digest="a" * 64,
        runner_capability_id="model.execution.transformers-generate.v1",
        runner_capability_version="1",
        runner_capability_digest="b" * 64,
    )
    recipe = prepared_transformers_composition_recipe(lock=lock, binding=binding)
    package_root = tmp_path / "package"
    package_root.mkdir()
    configure_prepared_transformers_host(
        root=root,
        package_root=package_root,
        binding=binding,
        lock=lock,
        profile_requirement="local-general-model",
    )
    profile = LocalModelProfileControlPlane(store=PrivateStateStore(root)).load(
        json.loads((root / "host.json").read_text("utf-8"))["profile_id"]
    )

    _service, prepared = _prepared_transformers_service(root=root, profile=profile)
    adapter = _create_model_adapter(profile, resolve_prepared_set=lambda: prepared)

    assert profile.runner_id == "transformers-generate-v1"
    assert profile.adapter_id == "dar-pattern:transformers-causal-lm-v1"
    assert prepared.recipe.recipe_digest == recipe.recipe_digest
    assert set(prepared.paths) == {source.role for source in lock.sources}
    assert adapter.capabilities == {
        "text_generation": True,
        "multimodal_input": False,
        "json_mode": True,
    }


def test_composition_recipe_accepts_the_generic_single_gguf_pattern() -> None:
    from dynamic_agent_runner.local_model_preparation import (
        prepared_transformers_composition_recipe,
    )
    from dynamic_agent_runner.workflow_host.capabilities import (
        CapabilityRequirement,
        CapabilityRequirements,
    )
    from dynamic_agent_runner.workflow_host.model_execution_binding import (
        derive_model_execution_binding,
    )
    from dynamic_agent_runner.workflow_host.model_materials import (
        MaterialContract,
        ModelDependencyLock,
        ModelMaterialSource,
    )

    lock = ModelDependencyLock(
        logical_model_id="another-gguf-identity",
        runner_contract=MaterialContract("llama-cpp-v1", "1"),
        loader_profile_contract=MaterialContract("llama-cpp-single-gguf-v1", "1"),
        sources=(
            ModelMaterialSource(
                role="model_gguf",
                group="model",
                repository=None,
                revision=None,
                filename="model.gguf",
                sha256="b" * 64,
                source_type="dar_content_store",
                store_id="a" * 32,
            ),
        ),
        preparation=(),
        format_version=3,
    )
    requirements = CapabilityRequirements(
        (CapabilityRequirement("model.execution.test", "1", "c" * 64, ()),),
        {"runner": "model.execution.test"},
    )
    binding = derive_model_execution_binding(lock=lock, requirements=requirements)

    recipe = prepared_transformers_composition_recipe(lock=lock, binding=binding)

    assert recipe.runner_id == "llama-cpp-v1"
    assert recipe.adapter_id == "dar-pattern:llama-cpp-single-gguf-v1"
    assert recipe.loader_profile is None
    assert recipe.artifacts[0].role == "model_gguf"


def test_prepared_gguf_adapter_binds_only_the_sealed_model_file(
    tmp_path: Path,
) -> None:
    from types import SimpleNamespace

    from dynamic_agent_runner.local_model_preparation import (
        LocalModelArtifact,
        LocalModelPreparationRecipe,
        PreparedArtifactSet,
    )
    from dynamic_agent_runner.workflow_host.host import _create_model_adapter

    path = tmp_path / "sealed" / "model.gguf"
    path.parent.mkdir()
    path.write_bytes(b"sealed gguf")
    digest = _digest(path.read_bytes())
    recipe = LocalModelPreparationRecipe(
        model_id="another-gguf-identity",
        adapter_id="dar-pattern:llama-cpp-single-gguf-v1",
        runner_id="llama-cpp-v1",
        artifacts=(
            LocalModelArtifact(
                role="model_gguf",
                repo_id=None,
                revision=None,
                filename=path.name,
                sha256=digest,
                group="model",
                source_type="dar_content_store",
                store_id="a" * 32,
            ),
        ),
        transformation=None,
    )
    prepared = PreparedArtifactSet(recipe=recipe, paths={"model_gguf": path})
    profile = SimpleNamespace(
        model_id=recipe.model_id,
        execution_model_id=recipe.model_id,
        adapter_id=recipe.adapter_id,
        runner_id=recipe.runner_id,
    )

    adapter = _create_model_adapter(profile, resolve_prepared_set=lambda: prepared)
    native_adapter = adapter._resolved_adapter()

    assert adapter.models == (recipe.model_id,)
    assert adapter.capabilities == {"text_generation": True}
    assert adapter.execution_profile_adapter_id == recipe.adapter_id
    assert adapter.resolved_model_id(recipe.model_id) == recipe.model_id
    assert native_adapter._config.model_path == path
    assert native_adapter._config.expected_model_sha256 == digest
    assert native_adapter._config.allow_network is False


def test_partial_cache_requires_authority_before_any_download(tmp_path: Path) -> None:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelPreparationCatalog,
        LocalModelPreparationService,
    )

    downloads: list[object] = []
    service = LocalModelPreparationService(
        catalog=LocalModelPreparationCatalog((_recipe(),)),
        cache_root=tmp_path / "cache",
        download_file=lambda reference, root: downloads.append((reference, root)),
    )

    result = service.prepare(
        model_id="example-floorplan",
        adapter_id="example-vision-adapter",
        authorized=False,
    )

    assert result.status == "preparation_not_authorized"
    assert downloads == []


def test_downloads_only_declared_files_and_rejects_bad_conversion(
    tmp_path: Path,
) -> None:
    from dynamic_agent_runner.local_model_preparation import (
        LocalModelPreparationCatalog,
        LocalModelPreparationService,
    )

    recipe = _recipe()
    downloads: list[tuple[object, Path]] = []

    def download(reference: object, root: Path) -> Path:
        downloads.append((reference, root))
        contents = {
            "base.gguf": b"base",
            "projector.gguf": b"projector",
            "adapter.safetensors": b"adapter",
            "adapter_config.json": b"metadata",
        }
        target = root / reference.filename  # type: ignore[union-attr]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(contents[reference.filename])  # type: ignore[union-attr]
        return target

    def bad_converter(_recipe: object, _sources: object, output: Path) -> None:
        output.write_bytes(b"not-a-gguf")

    service = LocalModelPreparationService(
        catalog=LocalModelPreparationCatalog((recipe,)),
        cache_root=tmp_path / "cache",
        download_file=download,
        converter=bad_converter,
    )

    result = service.prepare(
        model_id="example-floorplan",
        adapter_id="example-vision-adapter",
        authorized=True,
    )

    assert result.status == "integrity_failed"
    assert [item[0].filename for item in downloads] == [  # type: ignore[union-attr]
        "base.gguf",
        "projector.gguf",
        "adapter.safetensors",
        "adapter_config.json",
    ]
    assert not service.output_path(recipe).exists()


def test_pinned_converter_uses_uv_launcher_and_declared_inputs_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import dynamic_agent_runner.local_model_preparation as preparation
    from dynamic_agent_runner.local_model_preparation import PinnedLlamaCppLoraConverter

    checkout = tmp_path / "llama.cpp"
    checkout.mkdir()
    launcher = tmp_path / "launcher.py"
    launcher.write_text("# launcher\n", encoding="utf-8")
    sources = {
        "source_lora": tmp_path / "adapter.safetensors",
        "lora_metadata": tmp_path / "adapter_config.json",
        "base_configuration_metadata": tmp_path / "config.json",
    }
    for source in sources.values():
        source.write_bytes(b"source")
    calls: list[tuple[tuple[str, ...], Path]] = []
    monkeypatch.setattr(
        preparation, "_checkout_revision", lambda _checkout: "converter-revision"
    )

    PinnedLlamaCppLoraConverter(
        checkout=checkout,
        launcher=launcher,
        command_runner=lambda command, cwd: calls.append((tuple(command), cwd)),
    )(_recipe(), sources, tmp_path / "output.gguf")

    assert calls == [
        (
            (
                "uv",
                "run",
                "--script",
                str(launcher),
                "--converter-root",
                str(checkout),
                "--lora-model",
                str(sources["source_lora"]),
                "--lora-config",
                str(sources["lora_metadata"]),
                "--base-config",
                str(sources["base_configuration_metadata"]),
                "--output",
                str(tmp_path / "output.gguf"),
            ),
            checkout,
        )
    ]
