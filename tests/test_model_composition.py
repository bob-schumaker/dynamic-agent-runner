"""Tests for construction-time model-pattern resolution."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re
import pytest

from dynamic_agent_runner.workflow_host.model_composition import (
    ModelCompositionError,
    ModelCompositionPattern,
    ModelCompositionRegistry,
    ModelCompositionRequest,
    ModelSourceInventory,
    HuggingFaceModelSourceResolver,
    LocalPathModelSourceResolver,
    ModelSourceFile,
    ModelSourceReference,
    ModelSourceSnapshot,
    default_model_composition_registry,
)
from dynamic_agent_runner.workflow_host.model_materials import MaterialContract
from dynamic_agent_runner.local_model_content_store import LocalModelContentStore


@dataclass
class _Resolver:
    snapshots: dict[str, ModelSourceSnapshot]
    calls: list[str]
    resolved: list[str] = field(default_factory=list)

    def inventory(self, source: ModelSourceReference) -> ModelSourceInventory:
        self.calls.append(source.reference)
        snapshot = self.snapshots[source.reference]
        return ModelSourceInventory(
            source_type=snapshot.source_type,
            reference=snapshot.reference,
            filenames=tuple(item.filename for item in snapshot.files),
            revision=snapshot.revision,
            store_id=snapshot.store_id,
        )

    def resolve(
        self,
        source: ModelSourceReference,
        inventory: ModelSourceInventory,
        filenames: tuple[str, ...],
    ) -> ModelSourceSnapshot:
        self.resolved.append(source.reference)
        snapshot = self.snapshots[source.reference]
        by_filename = {item.filename: item for item in snapshot.files}
        return ModelSourceSnapshot(
            source_type=snapshot.source_type,
            reference=snapshot.reference,
            files=tuple(by_filename[name] for name in filenames),
            revision=snapshot.revision,
            store_id=snapshot.store_id,
            metadata={
                name: snapshot.metadata[name]
                for name in filenames
                if name in snapshot.metadata
            },
        )


def _pattern(*, pattern_id: str = "base-plus-lora") -> ModelCompositionPattern:
    return ModelCompositionPattern(
        pattern_id=pattern_id,
        source_slots=("base", "adapter"),
        runner_contract=MaterialContract("transformers-peft-v1", "1"),
        loader_profile_contract=MaterialContract("transformers-causal-lm-v1", "1"),
        select_files=lambda _slot, inventory: inventory.filenames,
    )


def _snapshot(
    *,
    reference: str,
    source_type: str = "huggingface_repo",
    revision: str | None = "a" * 40,
    store_id: str | None = None,
    filename: str = "config.json",
    sha256_digest: str = "b" * 64,
) -> ModelSourceSnapshot:
    return ModelSourceSnapshot(
        source_type=source_type,
        reference=reference,
        revision=revision,
        store_id=store_id,
        files=(ModelSourceFile(filename=filename, sha256=sha256_digest),),
    )


def test_pattern_source_order_maps_to_internal_slots_and_builds_v1_lock() -> None:
    resolver = _Resolver(
        snapshots={
            "org/base": _snapshot(reference="org/base", filename="config.json"),
            "org/adapter": _snapshot(
                reference="org/adapter",
                filename="adapter_config.json",
                sha256_digest="c" * 64,
            ),
        },
        calls=[],
    )
    registry = ModelCompositionRegistry((_pattern(),))

    lock = registry.resolve(
        ModelCompositionRequest(
            "base-plus-lora",
            (
                ModelSourceReference("huggingface_repo", "org/base"),
                ModelSourceReference("huggingface_repo", "org/adapter"),
            ),
        ),
        logical_model_id="workflow-model",
        source_resolver=resolver,
    )

    assert resolver.calls == ["org/base", "org/adapter"]
    assert lock.format_version == 1
    assert lock.runner_contract.contract_id == "transformers-peft-v1"
    assert {source.group for source in lock.sources} == {"base", "adapter"}
    assert lock.logical_model_id == "workflow-model"
    assert all(source.source_type == "huggingface_file" for source in lock.sources)


def test_client_ordered_list_is_normalized_to_an_immutable_request() -> None:
    sources = [
        ModelSourceReference("huggingface_repo", "org/base"),
        ModelSourceReference("huggingface_repo", "org/adapter"),
    ]
    request = ModelCompositionRequest("base-plus-lora", sources)

    sources.reverse()

    assert isinstance(request.sources, tuple)
    assert [source.reference for source in request.sources] == [
        "org/base",
        "org/adapter",
    ]


def test_pattern_source_order_rejects_missing_or_extra_sources() -> None:
    registry = ModelCompositionRegistry((_pattern(),))
    resolver = _Resolver({}, [])
    for sources in (
        (ModelSourceReference("huggingface_repo", "org/base"),),
        (
            ModelSourceReference("huggingface_repo", "org/base"),
            ModelSourceReference("huggingface_repo", "org/adapter"),
            ModelSourceReference("huggingface_repo", "org/third"),
        ),
    ):
        with pytest.raises(ModelCompositionError, match="source_count_mismatch"):
            registry.resolve(
                ModelCompositionRequest("base-plus-lora", sources),
                logical_model_id="workflow-model",
                source_resolver=resolver,
            )
    assert resolver.calls == []


@pytest.mark.parametrize(
    "repository", ("", "/org/model", "org/model/extra", "org name/model")
)
def test_hugging_face_source_rejects_malformed_repository_id(repository: str) -> None:
    with pytest.raises(ModelCompositionError, match="source_invalid"):
        ModelSourceReference("huggingface_repo", repository)


def test_pattern_rejects_a_selected_file_outside_explicit_source_inventory() -> None:
    pattern = ModelCompositionPattern(
        pattern_id="base-plus-lora",
        source_slots=("base", "adapter"),
        runner_contract=MaterialContract("transformers-peft-v1", "1"),
        loader_profile_contract=MaterialContract("transformers-causal-lm-v1", "1"),
        select_files=lambda _slot, _inventory: ("unlisted.safetensors",),
    )
    resolver = _Resolver(
        snapshots={
            "org/base": _snapshot(reference="org/base"),
            "org/adapter": _snapshot(reference="org/adapter"),
        },
        calls=[],
    )

    with pytest.raises(ModelCompositionError, match="source_incompatible"):
        ModelCompositionRegistry((pattern,)).resolve(
            ModelCompositionRequest(
                "base-plus-lora",
                (
                    ModelSourceReference("huggingface_repo", "org/base"),
                    ModelSourceReference("huggingface_repo", "org/adapter"),
                ),
            ),
            logical_model_id="workflow-model",
            source_resolver=resolver,
        )

    assert resolver.calls == ["org/base"]


def test_default_standalone_transformers_pattern_selects_standard_closure() -> None:
    inventory = (
        "README.md",
        "config.json",
        "generation_config.json",
        "model.safetensors",
        "special_tokens_map.json",
        "tokenizer.json",
        "tokenizer_config.json",
    )
    resolver = _Resolver(
        snapshots={
            "org/model": _snapshot_with_files("org/model", inventory),
        },
        calls=[],
    )

    lock = default_model_composition_registry().resolve(
        ModelCompositionRequest(
            "transformers-causal-lm-v1",
            [ModelSourceReference("huggingface_repo", "org/model")],
        ),
        logical_model_id="workflow-model",
        source_resolver=resolver,
    )

    assert {source.filename for source in lock.sources} == set(inventory) - {
        "README.md"
    }
    assert {source.role for source in lock.sources} >= {
        "model_config",
        "model_weights",
        "model_tokenizer",
    }


def test_default_peft_pattern_selects_base_and_adapter_in_declared_order() -> None:
    base_files = (
        "config.json",
        "model.safetensors.index.json",
        "model-00001-of-00002.safetensors",
        "model-00002-of-00002.safetensors",
        "tokenizer.json",
    )
    adapter_files = ("adapter_config.json", "adapter_model.safetensors")
    resolver = _Resolver(
        snapshots={
            "org/base": _snapshot_with_files("org/base", base_files),
            "org/adapter": _snapshot_with_files(
                "org/adapter", adapter_files, revision="c" * 40
            ),
        },
        calls=[],
    )

    lock = default_model_composition_registry().resolve(
        ModelCompositionRequest(
            "transformers-causal-lm-peft-v1",
            [
                ModelSourceReference("huggingface_repo", "org/base"),
                ModelSourceReference("huggingface_repo", "org/adapter"),
            ],
        ),
        logical_model_id="workflow-model",
        source_resolver=resolver,
    )

    assert resolver.calls == ["org/base", "org/adapter"]
    assert {source.group for source in lock.sources} == {"base", "adapter"}
    assert {source.role for source in lock.sources} >= {
        "base_weight_index",
        "base_weight_shard_00001",
        "base_weight_shard_00002",
        "adapter_config",
        "adapter_weights",
    }


def test_default_image_and_gguf_patterns_have_closed_file_sets() -> None:
    image_files = (
        "config.json",
        "generation_config.json",
        "chat_template.json",
        "model.safetensors.index.json",
        "model-00001-of-00002.safetensors",
        "model-00002-of-00002.safetensors",
        "preprocessor_config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "vocab.json",
        "merges.txt",
    )
    adapter_files = ("adapter_config.json", "adapter_model.safetensors")
    registry = default_model_composition_registry()
    image_resolver = _Resolver(
        snapshots={
            "org/base": _snapshot_with_files("org/base", image_files),
            "org/adapter": _snapshot_with_files("org/adapter", adapter_files),
        },
        calls=[],
    )
    image_lock = registry.resolve(
        ModelCompositionRequest(
            "transformers-peft-single-image-v1",
            [
                ModelSourceReference("huggingface_repo", "org/base"),
                ModelSourceReference("huggingface_repo", "org/adapter"),
            ],
        ),
        logical_model_id="workflow-model",
        source_resolver=image_resolver,
    )
    gguf_resolver = _Resolver(
        snapshots={
            "org/gguf": _snapshot_with_files(
                "org/gguf", ("README.md", "model.Q4_K_M.gguf")
            )
        },
        calls=[],
    )
    gguf_lock = registry.resolve(
        ModelCompositionRequest(
            "llama-cpp-single-gguf-v1",
            [ModelSourceReference("huggingface_repo", "org/gguf")],
        ),
        logical_model_id="workflow-model",
        source_resolver=gguf_resolver,
    )

    assert {source.role for source in image_lock.sources} == {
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
        "adapter_config",
        "adapter_weights",
    }
    assert [source.filename for source in gguf_lock.sources] == ["model.Q4_K_M.gguf"]


@pytest.mark.parametrize(
    "filenames",
    (
        (
            "config.json",
            "model.safetensors.index.json",
            "model-00001-of-00002.safetensors",
            "tokenizer.json",
        ),
        (
            "config.json",
            "model.safetensors",
            "pytorch_model.bin",
            "tokenizer.json",
        ),
    ),
)
def test_default_transformers_pattern_rejects_incomplete_or_ambiguous_weights(
    filenames: tuple[str, ...],
) -> None:
    resolver = _Resolver(
        snapshots={"org/model": _snapshot_with_files("org/model", filenames)},
        calls=[],
    )

    with pytest.raises(ModelCompositionError, match="source_incompatible"):
        default_model_composition_registry().resolve(
            ModelCompositionRequest(
                "transformers-causal-lm-v1",
                [ModelSourceReference("huggingface_repo", "org/model")],
            ),
            logical_model_id="workflow-model",
            source_resolver=resolver,
        )

    assert resolver.resolved == []


def test_default_gguf_pattern_rejects_ambiguous_quantizations() -> None:
    resolver = _Resolver(
        snapshots={
            "org/gguf": _snapshot_with_files(
                "org/gguf", ("model.Q4_K_M.gguf", "model.Q8_0.gguf")
            )
        },
        calls=[],
    )

    with pytest.raises(ModelCompositionError, match="source_incompatible"):
        default_model_composition_registry().resolve(
            ModelCompositionRequest(
                "llama-cpp-single-gguf-v1",
                [ModelSourceReference("huggingface_repo", "org/gguf")],
            ),
            logical_model_id="workflow-model",
            source_resolver=resolver,
        )

    assert resolver.resolved == []


def test_default_gguf_pattern_accepts_explicit_hub_filename() -> None:
    resolver = _Resolver(
        snapshots={
            "org/gguf": _snapshot_with_files(
                "org/gguf", ("model.Q4_K_M.gguf", "model.Q8_0.gguf")
            )
        },
        calls=[],
    )

    lock = default_model_composition_registry().resolve(
        ModelCompositionRequest(
            "llama-cpp-single-gguf-v1",
            [
                ModelSourceReference(
                    "huggingface_repo",
                    "org/gguf",
                    filename="model.Q4_K_M.gguf",
                )
            ],
        ),
        logical_model_id="workflow-model",
        source_resolver=resolver,
    )

    assert [source.filename for source in lock.sources] == ["model.Q4_K_M.gguf"]
    assert resolver.resolved == ["org/gguf"]


@pytest.mark.parametrize(
    "filename",
    ("../model.gguf", "/model.gguf", "nested\\model.gguf", "bad\x00name.gguf"),
)
def test_hub_filename_selection_rejects_unsafe_paths(filename: str) -> None:
    with pytest.raises(ModelCompositionError, match="source_invalid"):
        ModelSourceReference("huggingface_repo", "org/gguf", filename=filename)


def test_gguf_pattern_rejects_missing_explicit_hub_filename() -> None:
    resolver = _Resolver(
        snapshots={
            "org/gguf": _snapshot_with_files(
                "org/gguf", ("model.Q4_K_M.gguf", "model.Q8_0.gguf")
            )
        },
        calls=[],
    )

    with pytest.raises(ModelCompositionError, match="source_incompatible"):
        default_model_composition_registry().resolve(
            ModelCompositionRequest(
                "llama-cpp-single-gguf-v1",
                [
                    ModelSourceReference(
                        "huggingface_repo",
                        "org/gguf",
                        filename="missing.gguf",
                    )
                ],
            ),
            logical_model_id="workflow-model",
            source_resolver=resolver,
        )

    assert resolver.resolved == []


def test_hub_filename_selection_is_rejected_by_patterns_without_selector() -> None:
    resolver = _Resolver(
        snapshots={"org/model": _snapshot(reference="org/model")},
        calls=[],
    )

    with pytest.raises(ModelCompositionError, match="source_incompatible"):
        default_model_composition_registry().resolve(
            ModelCompositionRequest(
                "transformers-causal-lm-v1",
                [
                    ModelSourceReference(
                        "huggingface_repo", "org/model", filename="config.json"
                    )
                ],
            ),
            logical_model_id="workflow-model",
            source_resolver=resolver,
        )

    assert resolver.resolved == []


def test_default_pattern_rejects_weight_index_that_names_other_shards() -> None:
    filenames = (
        "config.json",
        "model.safetensors.index.json",
        "model-00001-of-00002.safetensors",
        "model-00002-of-00002.safetensors",
        "tokenizer.json",
    )
    resolver = _Resolver(
        snapshots={
            "org/model": _snapshot_with_files(
                "org/model",
                filenames,
                index_metadata={
                    "model.safetensors.index.json": json.dumps(
                        {"weight_map": {"weight": "other.safetensors"}}
                    ).encode()
                },
            )
        },
        calls=[],
    )

    with pytest.raises(ModelCompositionError, match="source_incompatible"):
        default_model_composition_registry().resolve(
            ModelCompositionRequest(
                "transformers-causal-lm-v1",
                [ModelSourceReference("huggingface_repo", "org/model")],
            ),
            logical_model_id="workflow-model",
            source_resolver=resolver,
        )


def _snapshot_with_files(
    reference: str,
    filenames: tuple[str, ...],
    *,
    revision: str = "a" * 40,
    index_metadata: dict[str, bytes] | None = None,
) -> ModelSourceSnapshot:
    files = tuple(
        ModelSourceFile(filename, f"{index:064x}")
        for index, filename in enumerate(filenames, start=1)
    )
    metadata = {}
    for index_name in (name for name in filenames if name.endswith(".index.json")):
        shards = [
            name
            for name in filenames
            if re.fullmatch(
                r"(?:model|pytorch_model|adapter_model)-\d{5}-of-\d{5}\.(?:safetensors|bin)",
                name,
            )
        ]
        metadata[index_name] = json.dumps(
            {"weight_map": {f"tensor_{i}": name for i, name in enumerate(shards)}}
        ).encode()
    if index_metadata is not None:
        metadata.update(index_metadata)
    return ModelSourceSnapshot(
        source_type="huggingface_repo",
        reference=reference,
        revision=revision,
        files=files,
        metadata=metadata,
    )


def test_local_sources_produce_path_free_v3_lock() -> None:
    resolver = _Resolver(
        snapshots={
            "/models/base": _snapshot(
                reference="/models/base",
                source_type="local_path",
                revision=None,
                store_id="d" * 32,
            ),
            "/models/adapter": _snapshot(
                reference="/models/adapter",
                source_type="local_path",
                revision=None,
                store_id="d" * 32,
                filename="adapter_config.json",
                sha256_digest="c" * 64,
            ),
        },
        calls=[],
    )
    registry = ModelCompositionRegistry((_pattern(),))

    lock = registry.resolve(
        ModelCompositionRequest(
            "base-plus-lora",
            (
                ModelSourceReference("local_path", "/models/base"),
                ModelSourceReference("local_path", "/models/adapter"),
            ),
        ),
        logical_model_id="workflow-model",
        source_resolver=resolver,
    )

    assert lock.format_version == 3
    assert all(source.source_type == "dar_content_store" for source in lock.sources)
    assert all(source.store_id == "d" * 32 for source in lock.sources)
    assert b"/models/" not in lock.canonical_bytes


def test_local_path_resolver_binds_explicit_directory_to_host_store(tmp_path) -> None:
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "config.json").write_bytes(b"config")
    (model_dir / "weights.safetensors").write_bytes(b"weights")
    store = LocalModelContentStore(tmp_path / "store")
    resolver = LocalPathModelSourceResolver(store)

    source = ModelSourceReference("local_path", str(model_dir))
    inventory = resolver.inventory(source)
    assert (
        store.resolve_file(
            store_id=store.store_id,
            sha256_digest=hashlib.sha256(b"config").hexdigest(),
        )
        is None
    )
    snapshot = resolver.resolve(source, inventory, ("config.json",))

    assert snapshot.store_id == store.store_id
    assert {item.filename for item in snapshot.files} == {"config.json"}
    assert all(
        store.resolve_file(store_id=store.store_id, sha256_digest=item.sha256)
        is not None
        for item in snapshot.files
    )
    assert (
        store.resolve_file(
            store_id=store.store_id,
            sha256_digest=hashlib.sha256(b"weights").hexdigest(),
        )
        is None
    )


def test_new_model_repositories_use_same_pattern_without_identity_registration() -> (
    None
):
    patterns = ModelCompositionRegistry((_pattern(),))
    for index, revision in enumerate(("a" * 40, "f" * 40)):
        base = f"org/base-{index}"
        adapter = f"org/adapter-{index}"
        resolver = _Resolver(
            snapshots={
                base: _snapshot(reference=base, revision=revision),
                adapter: _snapshot(
                    reference=adapter,
                    revision=revision,
                    filename="adapter_config.json",
                ),
            },
            calls=[],
        )
        lock = patterns.resolve(
            ModelCompositionRequest(
                "base-plus-lora",
                (
                    ModelSourceReference("huggingface_repo", base),
                    ModelSourceReference("huggingface_repo", adapter),
                ),
            ),
            logical_model_id="workflow-model",
            source_resolver=resolver,
        )
        assert lock.runner_contract.contract_id == "transformers-peft-v1"
        assert lock.loader_profile_contract.contract_id == "transformers-causal-lm-v1"


def test_model_source_cannot_override_pattern_registry_or_repository_set() -> None:
    registry = ModelCompositionRegistry((_pattern(),))
    resolver = _Resolver({"org/base": _snapshot(reference="org/base")}, [])
    with pytest.raises(ModelCompositionError, match="unsupported_pattern"):
        registry.resolve(
            ModelCompositionRequest(
                "unregistered-model",
                (ModelSourceReference("huggingface_repo", "org/base"),),
            ),
            logical_model_id="workflow-model",
            source_resolver=resolver,
        )
    assert resolver.calls == []


def test_hugging_face_resolver_pins_and_fetches_only_selected_files(tmp_path) -> None:
    commit = "a" * 40
    files = {
        "config.json": b"config",
        "model.safetensors": b"weights",
        "README.md": b"not selected",
    }

    class Hub:
        def __init__(self) -> None:
            self.downloads: list[tuple[str, str]] = []

        def HfApi(self) -> object:
            class Api:
                def model_info(
                    self, repo_id: str, *, revision: str | None = None
                ) -> object:
                    assert repo_id == "org/model"
                    assert revision is None
                    return type(
                        "Info",
                        (),
                        {
                            "sha": commit,
                            "siblings": [
                                type("Sibling", (), {"rfilename": name})()
                                for name in files
                            ],
                        },
                    )()

            return Api()

        def hf_hub_download(self, *, repo_id: str, filename: str, revision: str) -> str:
            assert repo_id == "org/model"
            assert revision == commit
            self.downloads.append((repo_id, filename))
            path = tmp_path / filename
            path.write_bytes(files[filename])
            return str(path)

    hub = Hub()
    resolver = HuggingFaceModelSourceResolver(hub_loader=lambda: hub)
    pattern = ModelCompositionPattern(
        pattern_id="standalone",
        source_slots=("model",),
        runner_contract=MaterialContract("transformers-generate-v1", "1"),
        loader_profile_contract=MaterialContract("transformers-causal-lm-v1", "1"),
        select_files=lambda _slot, inventory: ("config.json",),
        select_explicit_file=lambda filename, _inventory: (filename,),
    )
    lock = ModelCompositionRegistry((pattern,)).resolve(
        ModelCompositionRequest(
            "standalone",
            [
                ModelSourceReference(
                    "huggingface_repo", "org/model", filename="model.safetensors"
                )
            ],
        ),
        logical_model_id="workflow-model",
        source_resolver=resolver,
    )

    assert hub.downloads == [("org/model", "model.safetensors")]
    assert len(lock.sources) == 1
    assert lock.sources[0].repository == "org/model"
    assert lock.sources[0].revision == commit
    assert lock.sources[0].filename == "model.safetensors"
