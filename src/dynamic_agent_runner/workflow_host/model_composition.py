"""DAR-owned pattern resolution for trusted workflow-construction inputs."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
from pathlib import PurePosixPath
import re
import secrets
from typing import Literal, Protocol

from dynamic_agent_runner.hugging_face_support import load_hugging_face_hub
from dynamic_agent_runner.local_model_content_store import LocalModelContentStore
from dynamic_agent_runner.workflow_host.model_materials import (
    MaterialContract,
    ModelDependencyLock,
    ModelMaterialSource,
)


SourceType = Literal["huggingface_repo", "local_path"]
_REPOSITORY_ID = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)?$"
)
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_STORE_ID = re.compile(r"^[0-9a-f]{32}$")
_MAX_INDEX_METADATA_BYTES = 8 * 1024 * 1024


class ModelCompositionError(ValueError):
    """Raised with a stable model-pattern construction classification."""


@dataclass(frozen=True)
class ModelSourceReference:
    """One explicit source selected by the trusted workflow author."""

    source_type: SourceType
    reference: str
    filename: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.reference, str) or not self.reference:
            raise ModelCompositionError("source_invalid")
        if self.source_type == "huggingface_repo":
            if not _REPOSITORY_ID.fullmatch(self.reference) or (
                self.filename is not None
                and (
                    not isinstance(self.filename, str)
                    or "\x00" in self.filename
                    or not _safe_filename(self.filename)
                )
            ):
                raise ModelCompositionError("source_invalid")
        elif self.source_type == "local_path":
            if "\x00" in self.reference or self.filename is not None:
                raise ModelCompositionError("source_invalid")
        else:
            raise ModelCompositionError("source_invalid")


@dataclass(frozen=True)
class ModelCompositionRequest:
    """Pattern plus its ordered explicit source references."""

    pattern: str
    sources: Sequence[ModelSourceReference]

    def __post_init__(self) -> None:
        if not isinstance(self.pattern, str) or not self.pattern:
            raise ModelCompositionError("pattern_invalid")
        if (
            not isinstance(self.sources, Sequence)
            or isinstance(self.sources, (str, bytes))
            or any(
                not isinstance(source, ModelSourceReference) for source in self.sources
            )
        ):
            raise ModelCompositionError("source_invalid")
        object.__setattr__(self, "sources", tuple(self.sources))


@dataclass(frozen=True)
class ModelSourceFile:
    """One source-file identity selected by a DAR-owned pattern."""

    filename: str
    sha256: str

    def __post_init__(self) -> None:
        if not _safe_filename(self.filename) or not _SHA256.fullmatch(self.sha256):
            raise ModelCompositionError("source_invalid")


@dataclass(frozen=True)
class ModelSourceSnapshot:
    """Resolved metadata for exactly one caller-listed source."""

    source_type: SourceType
    reference: str
    files: tuple[ModelSourceFile, ...]
    revision: str | None = None
    store_id: str | None = None
    metadata: Mapping[str, bytes] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if (
            not isinstance(self.reference, str)
            or not self.reference
            or not self.files
            or any(not isinstance(item, ModelSourceFile) for item in self.files)
            or len({item.filename for item in self.files}) != len(self.files)
            or not isinstance(self.metadata, Mapping)
            or any(
                filename not in {item.filename for item in self.files}
                or not isinstance(content, bytes)
                or len(content) > _MAX_INDEX_METADATA_BYTES
                for filename, content in self.metadata.items()
            )
        ):
            raise ModelCompositionError("source_invalid")
        if self.source_type == "huggingface_repo":
            if (
                not _REPOSITORY_ID.fullmatch(self.reference)
                or not isinstance(self.revision, str)
                or not re.fullmatch(r"[0-9a-f]{40}", self.revision)
                or self.store_id is not None
            ):
                raise ModelCompositionError("source_invalid")
        elif self.source_type == "local_path":
            if (
                self.revision is not None
                or not isinstance(self.store_id, str)
                or not _STORE_ID.fullmatch(self.store_id)
            ):
                raise ModelCompositionError("source_invalid")
        else:
            raise ModelCompositionError("source_invalid")


@dataclass(frozen=True)
class ModelSourceInventory:
    """Path-free source metadata available before selected files are fetched."""

    source_type: SourceType
    reference: str
    filenames: tuple[str, ...]
    revision: str | None = None
    store_id: str | None = None

    def __post_init__(self) -> None:
        if (
            not self.reference
            or not self.filenames
            or any(not _safe_filename(name) for name in self.filenames)
            or len(set(self.filenames)) != len(self.filenames)
        ):
            raise ModelCompositionError("source_invalid")
        if self.source_type == "huggingface_repo":
            if (
                not _REPOSITORY_ID.fullmatch(self.reference)
                or not isinstance(self.revision, str)
                or not re.fullmatch(r"[0-9a-f]{40}", self.revision)
                or self.store_id is not None
            ):
                raise ModelCompositionError("source_invalid")
        elif self.source_type == "local_path":
            if (
                self.revision is not None
                or not isinstance(self.store_id, str)
                or not _STORE_ID.fullmatch(self.store_id)
            ):
                raise ModelCompositionError("source_invalid")
        else:
            raise ModelCompositionError("source_invalid")


class ModelSourceResolver(Protocol):
    """List an explicit source, then resolve only pattern-selected files."""

    def inventory(self, source: ModelSourceReference) -> ModelSourceInventory: ...

    def resolve(
        self,
        source: ModelSourceReference,
        inventory: ModelSourceInventory,
        filenames: Sequence[str],
    ) -> ModelSourceSnapshot: ...


class LocalPathModelSourceResolver:
    """Resolve only explicitly named local paths into the host-owned CAS."""

    def __init__(self, store: LocalModelContentStore) -> None:
        self._store = store

    def inventory(self, source: ModelSourceReference) -> ModelSourceInventory:
        if source.source_type != "local_path":
            raise ModelCompositionError("source_invalid")
        try:
            entries = self._store.list_path(Path(source.reference))
        except Exception as error:  # noqa: BLE001 - paths stay out of errors.
            raise ModelCompositionError("source_unavailable") from error
        return ModelSourceInventory(
            source_type="local_path",
            reference=source.reference,
            filenames=tuple(name for name, _ in entries),
            store_id=self._store.store_id,
        )

    def resolve(
        self,
        source: ModelSourceReference,
        inventory: ModelSourceInventory,
        filenames: Sequence[str],
    ) -> ModelSourceSnapshot:
        selected = _select_inventory_files(inventory, filenames)
        if (
            source.source_type != "local_path"
            or inventory.reference != source.reference
        ):
            raise ModelCompositionError("source_invalid")
        try:
            objects = self._store.add_selected_path(Path(source.reference), selected)
            metadata = {}
            for item in objects:
                if item.filename.endswith(".index.json"):
                    path = self._store.resolve_file(
                        store_id=self._store.store_id,
                        sha256_digest=item.sha256,
                    )
                    if path is None:
                        raise ModelCompositionError("source_unavailable")
                    metadata[item.filename] = _read_bounded(path)
        except Exception as error:  # noqa: BLE001 - source paths stay redacted.
            raise ModelCompositionError("source_unavailable") from error
        return ModelSourceSnapshot(
            source_type="local_path",
            reference=source.reference,
            files=tuple(
                ModelSourceFile(item.filename, item.sha256) for item in objects
            ),
            store_id=inventory.store_id,
            metadata=metadata,
        )


class HuggingFaceModelSourceResolver:
    """Resolve Hub metadata and download only pattern-selected files."""

    def __init__(
        self,
        *,
        hub_loader: Callable[[], object] = load_hugging_face_hub,
    ) -> None:
        self._hub_loader = hub_loader

    def inventory(self, source: ModelSourceReference) -> ModelSourceInventory:
        if source.source_type != "huggingface_repo":
            raise ModelCompositionError("source_invalid")
        try:
            hub = self._hub_loader()
            info = hub.HfApi().model_info(source.reference)
            revision = info.sha
            filenames = tuple(sorted(item.rfilename for item in info.siblings))
            return ModelSourceInventory(
                source_type="huggingface_repo",
                reference=source.reference,
                filenames=filenames,
                revision=revision,
            )
        except ModelCompositionError:
            raise
        except Exception as error:  # noqa: BLE001 - Hub failures stay redacted.
            raise ModelCompositionError("source_unavailable") from error

    def resolve(
        self,
        source: ModelSourceReference,
        inventory: ModelSourceInventory,
        filenames: Sequence[str],
    ) -> ModelSourceSnapshot:
        selected = _select_inventory_files(inventory, filenames)
        if (
            source.source_type != "huggingface_repo"
            or inventory.reference != source.reference
            or inventory.revision is None
        ):
            raise ModelCompositionError("source_invalid")
        try:
            hub = self._hub_loader()
            files = []
            metadata = {}
            for filename in selected:
                path = Path(
                    hub.hf_hub_download(
                        repo_id=source.reference,
                        filename=filename,
                        revision=inventory.revision,
                    )
                )
                files.append(ModelSourceFile(filename, _sha256_file(path)))
                if filename.endswith(".index.json"):
                    metadata[filename] = _read_bounded(path)
            return ModelSourceSnapshot(
                source_type="huggingface_repo",
                reference=source.reference,
                revision=inventory.revision,
                files=tuple(files),
                metadata=metadata,
            )
        except ModelCompositionError:
            raise
        except Exception as error:  # noqa: BLE001 - Hub failures stay redacted.
            raise ModelCompositionError("source_unavailable") from error


class DARModelSourceResolver:
    """Dispatch source resolution to DAR's built-in local and Hub loaders."""

    def __init__(
        self,
        *,
        local_store: LocalModelContentStore | None,
        hub_loader: Callable[[], object] = load_hugging_face_hub,
    ) -> None:
        self._local = (
            None if local_store is None else LocalPathModelSourceResolver(local_store)
        )
        self._hub = HuggingFaceModelSourceResolver(hub_loader=hub_loader)

    def inventory(self, source: ModelSourceReference) -> ModelSourceInventory:
        return self._resolver(source).inventory(source)

    def resolve(
        self,
        source: ModelSourceReference,
        inventory: ModelSourceInventory,
        filenames: Sequence[str],
    ) -> ModelSourceSnapshot:
        return self._resolver(source).resolve(source, inventory, filenames)

    def _resolver(self, source: ModelSourceReference) -> ModelSourceResolver:
        if source.source_type == "huggingface_repo":
            return self._hub
        if source.source_type == "local_path" and self._local is not None:
            return self._local
        raise ModelCompositionError("source_unavailable")


PatternFileSelector = Callable[[str, ModelSourceInventory], Sequence[str]]
PatternExplicitFileSelector = Callable[[str, ModelSourceInventory], Sequence[str]]
PatternRoleResolver = Callable[[str, str], str]


@dataclass(frozen=True)
class ModelCompositionPattern:
    """One DAR-owned loader pattern and its ordered input slots."""

    pattern_id: str
    source_slots: tuple[str, ...]
    runner_contract: MaterialContract
    loader_profile_contract: MaterialContract
    select_files: PatternFileSelector
    role_for_file: PatternRoleResolver | None = None
    select_explicit_file: PatternExplicitFileSelector | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.pattern_id, str)
            or not self.pattern_id
            or not self.source_slots
            or any(not isinstance(slot, str) or not slot for slot in self.source_slots)
            or len(set(self.source_slots)) != len(self.source_slots)
            or not callable(self.select_files)
            or (self.role_for_file is not None and not callable(self.role_for_file))
            or (
                self.select_explicit_file is not None
                and not callable(self.select_explicit_file)
            )
        ):
            raise ModelCompositionError("pattern_invalid")


class ModelCompositionRegistry:
    """Resolve requests through unique DAR-owned patterns, with no fallback."""

    def __init__(self, patterns: Sequence[ModelCompositionPattern]) -> None:
        resolved: dict[str, ModelCompositionPattern] = {}
        for pattern in patterns:
            if not isinstance(pattern, ModelCompositionPattern):
                raise ModelCompositionError("pattern_invalid")
            if pattern.pattern_id in resolved:
                raise ModelCompositionError("pattern_invalid")
            resolved[pattern.pattern_id] = pattern
        self._patterns = resolved

    def resolve(
        self,
        request: ModelCompositionRequest,
        *,
        logical_model_id: str,
        source_resolver: ModelSourceResolver,
    ) -> ModelDependencyLock:
        """Build a canonical lock from one pattern and its ordered sources."""

        try:
            pattern = self._patterns[request.pattern]
        except KeyError as error:
            raise ModelCompositionError("unsupported_pattern") from error
        if len(request.sources) != len(pattern.source_slots):
            raise ModelCompositionError("source_count_mismatch")
        selected: list[ModelMaterialSource] = []
        local_source = False
        for slot, source in zip(pattern.source_slots, request.sources, strict=True):
            resolved = _resolve_pattern_source(source_resolver, pattern, slot, source)
            local_source = local_source or source.source_type == "local_path"
            selected.extend(resolved)
        if len({item.role for item in selected}) != len(selected):
            raise ModelCompositionError("source_incompatible")
        return ModelDependencyLock(
            logical_model_id=logical_model_id,
            runner_contract=pattern.runner_contract,
            loader_profile_contract=pattern.loader_profile_contract,
            sources=tuple(sorted(selected, key=lambda item: item.role)),
            preparation=(),
            format_version=3 if local_source else 1,
        )


def _role(slot: str, filename: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9]+", "_", filename).strip("_")
    return f"{slot}_{stem}"


def _select_pattern_files(
    pattern: ModelCompositionPattern, slot: str, inventory: ModelSourceInventory
) -> tuple[str, ...]:
    try:
        filenames = tuple(pattern.select_files(slot, inventory))
    except ModelCompositionError:
        raise
    except Exception as error:  # noqa: BLE001 - pattern errors stay redacted.
        raise ModelCompositionError("source_incompatible") from error
    return _select_inventory_files(inventory, filenames)


def _select_pattern_explicit_file(
    pattern: ModelCompositionPattern,
    filename: str,
    inventory: ModelSourceInventory,
) -> tuple[str, ...]:
    if pattern.select_explicit_file is None:
        raise ModelCompositionError("source_incompatible")
    try:
        filenames = tuple(pattern.select_explicit_file(filename, inventory))
    except ModelCompositionError:
        raise
    except Exception as error:  # noqa: BLE001 - pattern errors stay redacted.
        raise ModelCompositionError("source_incompatible") from error
    return _select_inventory_files(inventory, filenames)


def _select_inventory_files(
    inventory: ModelSourceInventory, filenames: Sequence[str]
) -> tuple[str, ...]:
    selected = tuple(filenames)
    if (
        not selected
        or any(
            not isinstance(item, str) or item not in inventory.filenames
            for item in selected
        )
        or len(set(selected)) != len(selected)
    ):
        raise ModelCompositionError("source_incompatible")
    return selected


def _resolve_slot(
    pattern: ModelCompositionPattern, slot: str, snapshot: ModelSourceSnapshot
) -> tuple[ModelMaterialSource, ...]:
    result = []
    for item in snapshot.files:
        role = (
            pattern.role_for_file(slot, item.filename)
            if pattern.role_for_file is not None
            else _default_role(slot, item.filename)
        )
        if snapshot.source_type == "huggingface_repo":
            assert snapshot.revision is not None
            result.append(
                ModelMaterialSource(
                    role=role,
                    group=slot,
                    repository=snapshot.reference,
                    revision=snapshot.revision,
                    filename=item.filename,
                    sha256=item.sha256,
                )
            )
        else:
            assert snapshot.store_id is not None
            result.append(
                ModelMaterialSource(
                    role=role,
                    group=slot,
                    repository=None,
                    revision=None,
                    filename=item.filename,
                    sha256=item.sha256,
                    source_type="dar_content_store",
                    store_id=snapshot.store_id,
                )
            )
    return tuple(result)


def _resolve_pattern_source(
    resolver: ModelSourceResolver,
    pattern: ModelCompositionPattern,
    slot: str,
    source: ModelSourceReference,
) -> tuple[ModelMaterialSource, ...]:
    try:
        inventory = resolver.inventory(source)
    except ModelCompositionError:
        raise
    except Exception as error:  # noqa: BLE001 - source failures stay redacted.
        raise ModelCompositionError("source_unavailable") from error
    if (
        inventory.source_type != source.source_type
        or inventory.reference != source.reference
    ):
        raise ModelCompositionError("source_invalid")
    filenames = (
        _select_pattern_explicit_file(pattern, source.filename, inventory)
        if source.filename is not None
        else _select_pattern_files(pattern, slot, inventory)
    )
    try:
        snapshot = resolver.resolve(source, inventory, filenames)
    except ModelCompositionError:
        raise
    except Exception as error:  # noqa: BLE001 - source errors stay redacted.
        raise ModelCompositionError("source_unavailable") from error
    if (
        snapshot.source_type != source.source_type
        or snapshot.reference != source.reference
        or tuple(item.filename for item in snapshot.files) != filenames
        or snapshot.revision != inventory.revision
        or snapshot.store_id != inventory.store_id
    ):
        raise ModelCompositionError("source_invalid")
    _validate_weight_indexes(snapshot)
    return _resolve_slot(pattern, slot, snapshot)


def default_model_composition_registry() -> ModelCompositionRegistry:
    """Return DAR's closed registry of initially supported model patterns."""

    transformer_runner = MaterialContract("transformers-generate-v1", "1")
    return ModelCompositionRegistry(
        (
            ModelCompositionPattern(
                pattern_id="transformers-causal-lm-v1",
                source_slots=("model",),
                runner_contract=transformer_runner,
                loader_profile_contract=MaterialContract(
                    "transformers-causal-lm-v1", "1"
                ),
                select_files=_select_causal_lm_files,
            ),
            ModelCompositionPattern(
                pattern_id="transformers-causal-lm-peft-v1",
                source_slots=("base", "adapter"),
                runner_contract=transformer_runner,
                loader_profile_contract=MaterialContract(
                    "transformers-causal-lm-peft-v1", "1"
                ),
                select_files=_select_peft_files,
            ),
            ModelCompositionPattern(
                pattern_id="transformers-peft-single-image-v1",
                source_slots=("base", "adapter"),
                runner_contract=transformer_runner,
                loader_profile_contract=MaterialContract(
                    "transformers-peft-single-image-v1", "1"
                ),
                select_files=_select_image_peft_files,
                role_for_file=_image_file_role,
            ),
            ModelCompositionPattern(
                pattern_id="llama-cpp-single-gguf-v1",
                source_slots=("model",),
                runner_contract=MaterialContract("llama-cpp-v1", "1"),
                loader_profile_contract=MaterialContract(
                    "llama-cpp-single-gguf-v1", "1"
                ),
                select_files=_select_single_gguf,
                role_for_file=lambda _slot, _filename: "model_gguf",
                select_explicit_file=_select_single_gguf_file,
            ),
        )
    )


def resolve_model_composition(
    request: ModelCompositionRequest,
    *,
    logical_model_id: str,
    local_store: LocalModelContentStore | None = None,
    hub_loader: Callable[[], object] = load_hugging_face_hub,
) -> ModelDependencyLock:
    """Resolve a client pattern request with DAR-owned loaders and rules."""

    return default_model_composition_registry().resolve(
        request,
        logical_model_id=logical_model_id,
        source_resolver=DARModelSourceResolver(
            local_store=local_store, hub_loader=hub_loader
        ),
    )


def write_model_composition_lock(
    package_root: Path,
    request: ModelCompositionRequest,
    *,
    logical_model_id: str,
    local_store: LocalModelContentStore | None = None,
    hub_loader: Callable[[], object] = load_hugging_face_hub,
) -> ModelDependencyLock:
    """Resolve and atomically bind model sources before package finalization."""

    if (
        not isinstance(package_root, Path)
        or package_root.is_symlink()
        or not package_root.is_dir()
    ):
        raise ModelCompositionError("package_binding_unavailable")
    manifest = package_root / "package-manifest.json"
    destination = package_root / "model-materials.json"
    if manifest.exists() or manifest.is_symlink():
        raise ModelCompositionError("package_already_finalized")
    if destination.is_symlink() or (destination.exists() and not destination.is_file()):
        raise ModelCompositionError("package_binding_unavailable")
    lock = resolve_model_composition(
        request,
        logical_model_id=logical_model_id,
        local_store=local_store,
        hub_loader=hub_loader,
    )
    temporary = package_root / f".model-materials-{secrets.token_hex(16)}.tmp"
    try:
        descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(lock.canonical_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise ModelCompositionError("package_binding_unavailable") from error
    return lock


def _select_causal_lm_files(
    slot: str, inventory: ModelSourceInventory
) -> tuple[str, ...]:
    names = set(inventory.filenames)
    selected = {"config.json", *_weight_files(names, "model")}
    tokenizer_files = names & {
        "tokenizer.json",
        "tokenizer.model",
        "spiece.model",
        "vocab.json",
        "merges.txt",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "added_tokens.json",
        "chat_template.jinja",
    }
    if not (
        {"tokenizer.json", "tokenizer.model", "spiece.model"} & tokenizer_files
        or {"vocab.json", "merges.txt"} <= tokenizer_files
    ):
        raise ModelCompositionError("source_incompatible")
    selected.update(tokenizer_files)
    optional = {"generation_config.json"}
    selected.update(names & optional)
    if not selected <= names:
        raise ModelCompositionError("source_incompatible")
    return tuple(sorted(selected))


def _select_peft_files(slot: str, inventory: ModelSourceInventory) -> tuple[str, ...]:
    if slot == "base":
        return _select_causal_lm_files(slot, inventory)
    if slot == "adapter":
        names = set(inventory.filenames)
        selected = {"adapter_config.json", *_weight_files(names, "adapter_model")}
        if not selected <= names:
            raise ModelCompositionError("source_incompatible")
        return tuple(sorted(selected))
    raise ModelCompositionError("pattern_invalid")


def _weight_files(names: set[str], prefix: str) -> tuple[str, ...]:
    stems = (
        {"safetensors": prefix, "bin": "pytorch_model"}
        if prefix == "model"
        else {"safetensors": prefix, "bin": prefix}
    )
    indexes = {
        extension: f"{stem}.{extension}.index.json" for extension, stem in stems.items()
    }
    standalone = {extension: f"{stem}.{extension}" for extension, stem in stems.items()}
    available_indexes = {
        extension: filename
        for extension, filename in indexes.items()
        if filename in names
    }
    standalone_weights = {
        extension: filename
        for extension, filename in standalone.items()
        if filename in names
    }
    shards_by_extension: dict[str, dict[str, re.Match[str]]] = {}
    for extension, stem in stems.items():
        pattern = re.compile(
            rf"^{re.escape(stem)}-(\d{{5}})-of-(\d{{5}})\.{extension}$"
        )
        shards_by_extension[extension] = {
            name: match
            for name in names
            if (match := pattern.fullmatch(name)) is not None
        }
    shard_extensions = {
        extension for extension, shards in shards_by_extension.items() if shards
    }
    if len(available_indexes) > 1 or len(standalone_weights) > 1:
        raise ModelCompositionError("source_incompatible")
    if available_indexes:
        extension, index_name = next(iter(available_indexes.items()))
        shard_matches = shards_by_extension[extension]
        if standalone_weights or not shard_matches or shard_extensions != {extension}:
            raise ModelCompositionError("source_incompatible")
        totals = {int(match.group(2)) for match in shard_matches.values()}
        indices = {int(match.group(1)) for match in shard_matches.values()}
        if len(totals) != 1 or next(iter(totals)) != len(shard_matches):
            raise ModelCompositionError("source_incompatible")
        total = next(iter(totals))
        if indices != set(range(1, total + 1)):
            raise ModelCompositionError("source_incompatible")
        return tuple(sorted((index_name, *shard_matches)))
    if shard_extensions or len(standalone_weights) != 1:
        raise ModelCompositionError("source_incompatible")
    return tuple(standalone_weights.values())


def _select_image_peft_files(
    slot: str, inventory: ModelSourceInventory
) -> tuple[str, ...]:
    if slot == "adapter":
        names = set(inventory.filenames)
        selected = {"adapter_config.json", "adapter_model.safetensors"}
        if not selected <= names:
            raise ModelCompositionError("source_incompatible")
        return tuple(sorted(selected))
    if slot != "base":
        raise ModelCompositionError("pattern_invalid")
    names = set(inventory.filenames)
    required = {
        "chat_template.json",
        "preprocessor_config.json",
        "tokenizer_config.json",
        "tokenizer.json",
        "vocab.json",
        "merges.txt",
    }
    if not required <= names:
        raise ModelCompositionError("source_incompatible")
    weights = _weight_files(names, "model")
    expected_weights = {
        "model.safetensors.index.json",
        "model-00001-of-00002.safetensors",
        "model-00002-of-00002.safetensors",
    }
    if set(weights) != expected_weights:
        raise ModelCompositionError("source_incompatible")
    selected = {"config.json", "generation_config.json", *required, *weights}
    return tuple(sorted(selected))


def _select_single_gguf(_slot: str, inventory: ModelSourceInventory) -> tuple[str, ...]:
    candidates = tuple(name for name in inventory.filenames if name.endswith(".gguf"))
    if len(candidates) != 1:
        raise ModelCompositionError("source_incompatible")
    return candidates


def _select_single_gguf_file(
    filename: str, inventory: ModelSourceInventory
) -> tuple[str, ...]:
    if not filename.endswith(".gguf") or filename not in inventory.filenames:
        raise ModelCompositionError("source_incompatible")
    return (filename,)


def _default_role(slot: str, filename: str) -> str:
    name = Path(filename).name
    if name == "config.json":
        return f"{slot}_config"
    if name == "generation_config.json":
        return f"{slot}_generation_config"
    if name in {
        "model.safetensors.index.json",
        "pytorch_model.bin.index.json",
        "adapter_model.safetensors.index.json",
        "adapter_model.bin.index.json",
    }:
        return f"{slot}_weight_index"
    if name in {"model.safetensors", "pytorch_model.bin"}:
        return f"{slot}_weights"
    match = re.fullmatch(
        r"(?:model|pytorch_model)-(\d{5})-of-\d{5}\.(?:safetensors|bin)", name
    )
    if match:
        return f"{slot}_weight_shard_{match.group(1)}"
    if name == "adapter_config.json":
        return "adapter_config"
    if name in {"adapter_model.safetensors", "adapter_model.bin"}:
        return "adapter_weights"
    match = re.fullmatch(r"adapter_model-(\d{5})-of-\d{5}\.(?:safetensors|bin)", name)
    if match:
        return f"adapter_weight_shard_{match.group(1)}"
    known = {
        "tokenizer.json": "tokenizer",
        "tokenizer.model": "tokenizer_model",
        "spiece.model": "tokenizer_model",
        "tokenizer_config.json": "tokenizer_config",
        "vocab.json": "vocab",
        "merges.txt": "merges",
        "special_tokens_map.json": "special_tokens",
        "added_tokens.json": "added_tokens",
        "chat_template.jinja": "chat_template",
    }
    if name in known:
        return f"{slot}_{known[name]}"
    return _role(slot, filename)


def _image_file_role(slot: str, filename: str) -> str:
    names = {
        ("base", "config.json"): "base_config",
        ("base", "generation_config.json"): "base_generation_config",
        ("base", "chat_template.json"): "base_chat_template",
        ("base", "model.safetensors.index.json"): "base_weight_index",
        ("base", "model-00001-of-00002.safetensors"): "base_weight_1",
        ("base", "model-00002-of-00002.safetensors"): "base_weight_2",
        ("base", "preprocessor_config.json"): "processor_config",
        ("base", "tokenizer.json"): "processor_tokenizer",
        ("base", "tokenizer_config.json"): "processor_tokenizer_config",
        ("base", "vocab.json"): "processor_vocab",
        ("base", "merges.txt"): "processor_merges",
        ("adapter", "adapter_config.json"): "adapter_config",
        ("adapter", "adapter_model.safetensors"): "adapter_weights",
    }
    try:
        return names[(slot, filename)]
    except KeyError as error:
        raise ModelCompositionError("source_incompatible") from error


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_bounded(path: Path) -> bytes:
    if path.stat().st_size > _MAX_INDEX_METADATA_BYTES:
        raise ModelCompositionError("source_incompatible")
    content = path.read_bytes()
    if len(content) > _MAX_INDEX_METADATA_BYTES:
        raise ModelCompositionError("source_incompatible")
    return content


def _validate_weight_indexes(snapshot: ModelSourceSnapshot) -> None:
    files = {item.filename for item in snapshot.files}
    for index_filename in (
        filename for filename in files if filename.endswith(".index.json")
    ):
        content = snapshot.metadata.get(index_filename)
        if content is None:
            raise ModelCompositionError("source_incompatible")
        try:
            value = json.loads(content, object_pairs_hook=_unique_json_object)
            weight_map = value["weight_map"]
            if (
                not isinstance(weight_map, dict)
                or not weight_map
                or any(
                    not isinstance(filename, str) for filename in weight_map.values()
                )
            ):
                raise ValueError
            referenced = {
                PurePosixPath(filename).as_posix() for filename in weight_map.values()
            }
            prefix, extension = _weight_index_prefix(index_filename)
            shards = {
                filename
                for filename in files
                if re.fullmatch(
                    rf"{re.escape(prefix)}-\d{{5}}-of-\d{{5}}\.{extension}",
                    filename,
                )
            }
            if referenced != shards or any(
                not _safe_filename(filename) for filename in referenced
            ):
                raise ValueError
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            raise ModelCompositionError("source_incompatible") from error


def _weight_index_prefix(filename: str) -> tuple[str, str]:
    prefixes = {
        "model.safetensors.index.json": ("model", "safetensors"),
        "pytorch_model.bin.index.json": ("pytorch_model", "bin"),
        "adapter_model.safetensors.index.json": ("adapter_model", "safetensors"),
        "adapter_model.bin.index.json": ("adapter_model", "bin"),
    }
    try:
        return prefixes[PurePosixPath(filename).name]
    except KeyError as error:
        raise ModelCompositionError("source_incompatible") from error


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _safe_filename(value: str) -> bool:
    from pathlib import PurePosixPath

    path = PurePosixPath(value)
    return (
        bool(value)
        and not value.startswith("/")
        and "\\" not in value
        and path.as_posix() == value
        and all(part not in {"", ".", ".."} for part in path.parts)
    )
