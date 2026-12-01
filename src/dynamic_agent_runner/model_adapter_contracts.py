"""Provider-neutral contracts for caller-owned model adapters."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
import hashlib
import json
import math
import re
from collections.abc import Iterable
from collections.abc import Mapping
from time import monotonic
from types import MappingProxyType
from typing import Any, Awaitable, Protocol


class ModelAdapterContractError(ValueError):
    """Raised when a model adapter contract value or request is invalid."""


class ModelOperation(str, Enum):
    """Operations a caller-owned model adapter may provide."""

    GENERATION = "generation"
    DECISION = "decision"


class ModelModality(str, Enum):
    """Provider-neutral input and output modalities."""

    TEXT = "text"
    JSON = "json"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"


class ModelExecutionMode(str, Enum):
    """How an adapter operation is invoked."""

    SYNC = "sync"
    ASYNC = "async"


_CLOSED_ANSWER_KINDS = frozenset({
    "choice", "score_vector", "abstention", "text_extraction", "date_extraction",
    "numeric_estimate", "option_selection", "ordinal_rating", "probability", "spatial",
})


@dataclass(frozen=True)
class ModelAdapterIdentity:
    """Exact host assertion for an adapter, profile, model, revision, runtime."""

    adapter_id: str
    profile_id: str
    model_id: str
    model_revision: str
    runtime_id: str

    def __post_init__(self) -> None:
        for name in (
            "adapter_id",
            "profile_id",
            "model_id",
            "model_revision",
            "runtime_id",
        ):
            _require_text(getattr(self, name), name)


@dataclass(frozen=True)
class ModelMaterialIdentity:
    """Host-asserted immutable identity for one model/runtime material."""

    role: str
    revision: str
    digest: str

    def __post_init__(self) -> None:
        _require_text(self.role, "material role")
        _require_text(self.revision, "material revision")
        _require_text(self.digest, "material digest")
        if not _SHA256.fullmatch(self.digest):
            raise ModelAdapterContractError("material digest is invalid")


@dataclass(frozen=True)
class ModelAdapterLimits:
    """Declared per-variant bounds, including host-enforced runtime limits."""

    max_input_bytes: int | None = None
    max_input_tokens: int | None = None
    max_input_parts: int | None = None
    max_image_pixels: int | None = None
    max_audio_duration_ms: int | None = None
    max_audio_items: int | None = None
    max_video_duration_ms: int | None = None
    max_video_frames: int | None = None
    max_output_tokens: int | None = None
    max_output_bytes: int | None = None
    max_output_audio_samples: int | None = None
    max_output_audio_duration_ms: int | None = None
    max_decision_questions: int | None = None
    max_options_per_question: int | None = None
    max_result_bytes: int | None = None
    max_runtime_working_set_bytes: int | None = None
    max_runtime_execution_time_ms: int | None = None

    def __post_init__(self) -> None:
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, int) or isinstance(value, bool) or value < 0
            ):
                raise ModelAdapterContractError("model adapter limit is invalid")


@dataclass(frozen=True)
class ModelCapabilityVariant:
    """One exact operation/input-combination/output-mode capability row."""

    operation: ModelOperation | str
    input_modalities: frozenset[ModelModality | str]
    output_mode: str
    output_modalities: frozenset[ModelModality | str]
    limits: ModelAdapterLimits
    output_formats: frozenset[str] = frozenset()
    response_formats: frozenset[str] = frozenset()
    capabilities: frozenset[str] = frozenset()
    execution_modes: frozenset[ModelExecutionMode | str] = frozenset(
        {ModelExecutionMode.SYNC}
    )
    answer_kinds: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        try:
            operation = ModelOperation(self.operation)
            input_modalities = _normalize_enum_set(
                self.input_modalities, ModelModality, "input modalities"
            )
            output_modalities = _normalize_enum_set(
                self.output_modalities, ModelModality, "output modalities"
            )
            execution_modes = _normalize_enum_set(
                self.execution_modes, ModelExecutionMode, "execution modes"
            )
        except (TypeError, ValueError) as exc:
            raise ModelAdapterContractError("capability variant is invalid") from exc

        if not input_modalities:
            raise ModelAdapterContractError("input modalities are required")
        if not output_modalities and operation is ModelOperation.GENERATION:
            raise ModelAdapterContractError("generation output modalities are required")
        _require_text(self.output_mode, "output mode")
        if not isinstance(self.limits, ModelAdapterLimits):
            raise ModelAdapterContractError("capability limits are invalid")
        if not execution_modes:
            raise ModelAdapterContractError("execution modes are required")

        output_formats = _normalize_text_set(self.output_formats, "output formats")
        response_formats = _normalize_text_set(
            self.response_formats, "response formats"
        )
        capabilities = _normalize_text_set(self.capabilities, "capabilities")
        answer_kinds = _normalize_text_set(self.answer_kinds, "answer kinds")
        if operation is ModelOperation.DECISION and not answer_kinds:
            raise ModelAdapterContractError("decision answer kinds are required")
        if operation is ModelOperation.DECISION and not answer_kinds <= _CLOSED_ANSWER_KINDS:
            raise ModelAdapterContractError("decision answer kind is unsupported")
        if operation is ModelOperation.GENERATION and answer_kinds:
            raise ModelAdapterContractError("generation answer kinds are invalid")

        object.__setattr__(self, "operation", operation)
        object.__setattr__(self, "input_modalities", input_modalities)
        object.__setattr__(self, "output_modalities", output_modalities)
        object.__setattr__(self, "execution_modes", execution_modes)
        object.__setattr__(self, "output_formats", output_formats)
        object.__setattr__(self, "response_formats", response_formats)
        object.__setattr__(self, "capabilities", capabilities)
        object.__setattr__(self, "answer_kinds", answer_kinds)


@dataclass(frozen=True)
class ModelCapabilityProfile:
    """Immutable permitted uses and exact capability variants."""

    permitted_uses: frozenset[str]
    variants: tuple[ModelCapabilityVariant, ...]

    def __post_init__(self) -> None:
        permitted_uses = _normalize_text_set(self.permitted_uses, "permitted uses")
        if not permitted_uses:
            raise ModelAdapterContractError("permitted uses are required")
        if not isinstance(self.variants, tuple) or not self.variants:
            raise ModelAdapterContractError("capability variants are required")
        if not all(isinstance(item, ModelCapabilityVariant) for item in self.variants):
            raise ModelAdapterContractError("capability variants are invalid")
        variant_keys = tuple(_variant_key(item) for item in self.variants)
        if len(set(variant_keys)) != len(variant_keys):
            raise ModelAdapterContractError("duplicate capability variant")
        object.__setattr__(self, "permitted_uses", permitted_uses)


@dataclass(frozen=True)
class ModelAdapterDescriptor:
    """Immutable adapter declaration with a canonical admission digest."""

    identity: ModelAdapterIdentity
    profile: ModelCapabilityProfile
    materials: tuple[ModelMaterialIdentity, ...]
    contract_version: str

    def __post_init__(self) -> None:
        if not isinstance(self.identity, ModelAdapterIdentity):
            raise ModelAdapterContractError("adapter identity is invalid")
        if not isinstance(self.profile, ModelCapabilityProfile):
            raise ModelAdapterContractError("capability profile is invalid")
        if not isinstance(self.materials, tuple):
            raise ModelAdapterContractError("material identities are invalid")
        if not all(isinstance(item, ModelMaterialIdentity) for item in self.materials):
            raise ModelAdapterContractError("material identities are invalid")
        _require_text(self.contract_version, "contract version")

    @property
    def descriptor_digest(self) -> str:
        """Canonical SHA-256 over every field that affects admission."""

        return hashlib.sha256(_canonical_json(_descriptor_payload(self))).hexdigest()


@dataclass(frozen=True)
class ModelMediaInputReference:
    """Opaque receiver-created reference; it carries no media payload or path."""

    reference_id: str
    modality: ModelModality | str
    media_type: str
    size_bytes: int
    digest: str
    pixel_count: int | None = None
    duration_ms: int | None = None
    frame_count: int | None = None

    def __post_init__(self) -> None:
        _require_text(self.reference_id, "media reference")
        _require_text(self.media_type, "media type")
        try:
            modality = ModelModality(self.modality)
        except (TypeError, ValueError) as exc:
            raise ModelAdapterContractError("media modality is invalid") from exc
        if modality not in {ModelModality.IMAGE, ModelModality.AUDIO, ModelModality.VIDEO}:
            raise ModelAdapterContractError("media modality is invalid")
        if not self.media_type.startswith(f"{modality.value}/"):
            raise ModelAdapterContractError("media type does not match modality")
        if not isinstance(self.size_bytes, int) or isinstance(self.size_bytes, bool) or self.size_bytes <= 0:
            raise ModelAdapterContractError("media size is invalid")
        if not isinstance(self.digest, str) or not _SHA256.fullmatch(self.digest):
            raise ModelAdapterContractError("media digest is invalid")
        for name in ("pixel_count", "duration_ms", "frame_count"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value <= 0):
                raise ModelAdapterContractError("media dimensions are invalid")
        object.__setattr__(self, "modality", modality)


class ModelInputResolver(Protocol):
    """Invocation-scoped authority to read receiver-owned model media."""

    def resolve(self, reference: ModelMediaInputReference) -> bytes: ...

    def revoke(self) -> None: ...


@dataclass(frozen=True)
class ModelMediaOutputHandle:
    """Opaque receiver-owned handle for one validated generated media output."""

    reference_id: str
    modality: ModelModality | str
    media_type: str
    size_bytes: int
    digest: str
    sample_count: int | None = None
    duration_ms: int | None = None
    pixel_count: int | None = None
    frame_count: int | None = None

    def __post_init__(self) -> None:
        _require_text(self.reference_id, "output reference")
        _require_text(self.media_type, "output media type")
        try:
            modality = ModelModality(self.modality)
        except (TypeError, ValueError) as exc:
            raise ModelAdapterContractError("output modality is invalid") from exc
        if modality not in {ModelModality.IMAGE, ModelModality.AUDIO, ModelModality.VIDEO}:
            raise ModelAdapterContractError("output modality is invalid")
        if not self.media_type.startswith(f"{modality.value}/"):
            raise ModelAdapterContractError("output media type does not match modality")
        if not isinstance(self.size_bytes, int) or isinstance(self.size_bytes, bool) or self.size_bytes <= 0:
            raise ModelAdapterContractError("output size is invalid")
        if not isinstance(self.digest, str) or not _SHA256.fullmatch(self.digest):
            raise ModelAdapterContractError("output digest is invalid")
        for name in ("sample_count", "duration_ms", "pixel_count", "frame_count"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, int) or isinstance(value, bool) or value <= 0
            ):
                raise ModelAdapterContractError(f"output {name.replace('_', ' ')} is invalid")
        object.__setattr__(self, "modality", modality)


class ModelOutputPublisher(Protocol):
    """Stage receiver-owned media outputs for validation by the DAR host."""

    def stage(
        self,
        *,
        modality: ModelModality | str,
        media_type: str,
        content: bytes,
        sample_count: int | None = None,
        duration_ms: int | None = None,
        pixel_count: int | None = None,
        frame_count: int | None = None,
    ) -> ModelMediaOutputHandle: ...


class ModelCancellationToken(Protocol):
    """Host-controlled cooperative cancellation signal for an invocation."""

    @property
    def cancelled(self) -> bool: ...

    def cancel(self) -> None: ...

    def raise_if_cancelled(self) -> None: ...


@dataclass(frozen=True)
class ModelAdapterBinding:
    """One host-selected adapter object and its immutable DAR declaration."""

    descriptor: ModelAdapterDescriptor
    adapter: object
    material: ModelMaterialIdentity | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.descriptor, ModelAdapterDescriptor):
            raise ModelAdapterContractError("adapter binding descriptor is invalid")
        if not callable(getattr(self.adapter, "generate", None)) and not callable(
            getattr(self.adapter, "decide", None)
        ):
            raise ModelAdapterContractError("adapter binding object is invalid")
        adapter_identity = getattr(self.adapter, "identity", None)
        if adapter_identity is not None and adapter_identity != self.descriptor.identity:
            raise ModelAdapterContractError("adapter binding identity does not match")
        if self.material is not None and self.material not in self.descriptor.materials:
            raise ModelAdapterContractError("adapter binding material is invalid")


@dataclass(frozen=True)
class ModelAdapterExecutionContext:
    """Invocation-scoped cancellation, limits, and media authorities."""

    invocation_id: str
    correlation_id: str
    deadline_monotonic: float | None
    cancellation: ModelCancellationToken
    effective_limits: ModelAdapterLimits
    input_resolver: ModelInputResolver
    output_publisher: ModelOutputPublisher

    def __post_init__(self) -> None:
        _require_text(self.invocation_id, "invocation ID")
        _require_text(self.correlation_id, "correlation ID")
        if self.deadline_monotonic is not None and (
            not isinstance(self.deadline_monotonic, (int, float))
            or isinstance(self.deadline_monotonic, bool)
            or not math.isfinite(self.deadline_monotonic)
        ):
            raise ModelAdapterContractError("invocation deadline is invalid")
        if not isinstance(self.effective_limits, ModelAdapterLimits):
            raise ModelAdapterContractError("effective limits are invalid")
        if not callable(getattr(self.cancellation, "raise_if_cancelled", None)):
            raise ModelAdapterContractError("cancellation signal is invalid")
        if not callable(getattr(self.input_resolver, "resolve", None)):
            raise ModelAdapterContractError("input resolver is invalid")
        if not callable(getattr(self.output_publisher, "stage", None)):
            raise ModelAdapterContractError("output publisher is invalid")

    def raise_if_cancelled(self) -> None:
        """Raise one redacted error when cancellation or the deadline applies."""

        if (
            self.deadline_monotonic is not None
            and monotonic() >= self.deadline_monotonic
        ):
            raise ModelAdapterContractError("model adapter deadline expired")
        try:
            self.cancellation.raise_if_cancelled()
        except Exception:
            raise ModelAdapterContractError("model adapter invocation cancelled") from None

    def discard(self) -> None: ...


@dataclass(frozen=True)
class ModelInputPart:
    """One ordered text, JSON-state, or opaque media request part."""

    part_id: str
    kind: str
    text: str | None = None
    json_value: Any = None
    rendered_text: str | None = None
    media: ModelMediaInputReference | None = None

    def __post_init__(self) -> None:
        _require_text(self.part_id, "input part ID")
        if self.kind == "text":
            if not isinstance(self.text, str) or self.json_value is not None or self.rendered_text is not None or self.media is not None:
                raise ModelAdapterContractError("text input part is invalid")
        elif self.kind == "json":
            if self.text is not None or self.rendered_text is None or self.media is not None:
                raise ModelAdapterContractError("JSON input part is invalid")
            _require_text(self.rendered_text, "JSON rendered text")
            object.__setattr__(self, "json_value", _freeze_json(self.json_value))
        elif self.kind == "media":
            if self.text is not None or self.json_value is not None or self.rendered_text is not None or not isinstance(self.media, ModelMediaInputReference):
                raise ModelAdapterContractError("media input part is invalid")
        else:
            raise ModelAdapterContractError("input part kind is invalid")


@dataclass(frozen=True)
class ModelGenerationRequest:
    identity: ModelAdapterIdentity
    input_parts: tuple[ModelInputPart, ...]
    output_mode: str
    output_format: str | None = None
    input_tokens: int | None = None
    parameters: Mapping[str, Any] = MappingProxyType({})

    def __post_init__(self) -> None:
        _validate_request_parts(self.identity, self.input_parts)
        _require_text(self.output_mode, "output mode")
        if self.output_format is not None:
            _require_text(self.output_format, "output format")
        if self.input_tokens is not None and (
            not isinstance(self.input_tokens, int)
            or isinstance(self.input_tokens, bool)
            or self.input_tokens < 0
        ):
            raise ModelAdapterContractError("input token count is invalid")
        if not isinstance(self.parameters, Mapping):
            raise ModelAdapterContractError("generation parameters are invalid")
        object.__setattr__(self, "parameters", _freeze_json(self.parameters))


@dataclass(frozen=True)
class ModelGenerationResult:
    identity: ModelAdapterIdentity
    text: str | None = None
    media_outputs: tuple[ModelMediaOutputHandle, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.identity, ModelAdapterIdentity):
            raise ModelAdapterContractError("result identity is invalid")
        if self.text is not None and not isinstance(self.text, str):
            raise ModelAdapterContractError("generation text is invalid")
        if not isinstance(self.media_outputs, tuple) or not all(
            isinstance(item, ModelMediaOutputHandle) for item in self.media_outputs
        ):
            raise ModelAdapterContractError("generation outputs are invalid")
        if len({item.reference_id for item in self.media_outputs}) != len(self.media_outputs):
            raise ModelAdapterContractError("duplicate media output handle")


@dataclass(frozen=True)
class ModelDecisionQuestion:
    question_id: str
    text: str
    options: tuple[tuple[str, str], ...]
    answer_kinds: frozenset[str]
    units: tuple[str, ...] = ()
    bounds: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        _require_text(self.question_id, "question ID")
        _require_text(self.text, "question text")
        if not isinstance(self.options, tuple):
            raise ModelAdapterContractError("decision options are invalid")
        option_ids: list[str] = []
        for option in self.options:
            if not isinstance(option, tuple) or len(option) != 2:
                raise ModelAdapterContractError("decision option is invalid")
            option_id, label = option
            _require_text(option_id, "option ID")
            if not isinstance(label, str):
                raise ModelAdapterContractError("option label is invalid")
            option_ids.append(option_id)
        if len(set(option_ids)) != len(option_ids):
            raise ModelAdapterContractError("decision option IDs must be unique")
        answer_kinds = _normalize_text_set(self.answer_kinds, "answer kinds")
        if not answer_kinds or not answer_kinds <= _CLOSED_ANSWER_KINDS:
            raise ModelAdapterContractError("decision answer kinds are required")
        if answer_kinds & {"choice", "score_vector", "option_selection"} and not self.options:
            raise ModelAdapterContractError("decision options are required")
        object.__setattr__(self, "answer_kinds", answer_kinds)
        _validate_unique_text_tuple(self.units, "decision units", non_empty=False)
        if self.bounds is not None and (
            not isinstance(self.bounds, tuple) or len(self.bounds) != 2
            or any(not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) for value in self.bounds)
            or self.bounds[0] > self.bounds[1]
        ):
            raise ModelAdapterContractError("decision bounds are invalid")


@dataclass(frozen=True)
class ModelOptionScore:
    option_id: str
    value: float

    def __post_init__(self) -> None:
        _require_text(self.option_id, "score option ID")
        if not isinstance(self.value, (int, float)) or isinstance(self.value, bool):
            raise ModelAdapterContractError("score value is invalid")
        if not -float("inf") < self.value < float("inf"):
            raise ModelAdapterContractError("score value is invalid")


@dataclass(frozen=True)
class ModelChoiceAnswer:
    question_id: str
    option_id: str
    kind: str = "choice"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_text(self.option_id, "choice option ID")
        if self.kind != "choice":
            raise ModelAdapterContractError("choice answer kind is invalid")


@dataclass(frozen=True)
class ModelScoreVectorAnswer:
    question_id: str
    scores: tuple[ModelOptionScore, ...]
    score_semantics: str
    calibration_id: str | None = None
    kind: str = "score_vector"
    calibration_basis: ModelMaterialIdentity | None = None

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_kind(self.kind, "score_vector")
        if not isinstance(self.scores, tuple) or not self.scores or not all(
            isinstance(score, ModelOptionScore) for score in self.scores
        ):
            raise ModelAdapterContractError("score vector is invalid")
        if len({score.option_id for score in self.scores}) != len(self.scores):
            raise ModelAdapterContractError("score option IDs must be unique")
        if self.score_semantics not in {
            "ranking_score", "probability", "calibrated_probability"
        }:
            raise ModelAdapterContractError("score semantics are invalid")
        if self.calibration_id is not None:
            _require_text(self.calibration_id, "calibration ID")
        if (self.score_semantics == "calibrated_probability") != (
            self.calibration_id is not None
        ):
            raise ModelAdapterContractError("calibration binding is invalid")
        if self.calibration_basis is not None and not isinstance(self.calibration_basis, ModelMaterialIdentity):
            raise ModelAdapterContractError("calibration basis is invalid")
        if self.score_semantics in {"probability", "calibrated_probability"} and (
            any(not 0 <= score.value <= 1 for score in self.scores)
            or not math.isclose(sum(score.value for score in self.scores), 1.0, abs_tol=1e-6)
        ):
            raise ModelAdapterContractError("probability scores are invalid")


@dataclass(frozen=True)
class ModelAbstentionAnswer:
    question_id: str
    kind: str = "abstention"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        if self.kind != "abstention":
            raise ModelAdapterContractError("abstention answer kind is invalid")


@dataclass(frozen=True)
class ModelDecisionMeasure:
    kind: str
    value: float
    calibration_id: str | None = None
    calibration_basis: ModelMaterialIdentity | None = None

    def __post_init__(self) -> None:
        if self.kind not in {"probability", "calibrated_probability", "confidence", "ranking_score"}:
            raise ModelAdapterContractError("decision measure kind is invalid")
        if not isinstance(self.value, (int, float)) or isinstance(self.value, bool) or not math.isfinite(self.value):
            raise ModelAdapterContractError("decision measure value is invalid")
        if self.kind in {"probability", "calibrated_probability", "confidence"} and not 0 <= self.value <= 1:
            raise ModelAdapterContractError("decision measure value is invalid")
        if self.kind == "calibrated_probability":
            _require_text(self.calibration_id, "calibration ID")
            if not isinstance(self.calibration_basis, ModelMaterialIdentity):
                raise ModelAdapterContractError("calibration basis is required")
        elif self.calibration_id is not None or self.calibration_basis is not None:
            raise ModelAdapterContractError("calibration binding is invalid")


@dataclass(frozen=True)
class ModelTextSpanEvidence:
    part_id: str
    start: int
    end: int
    json_pointer: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.part_id, "evidence part ID")
        if not isinstance(self.start, int) or isinstance(self.start, bool) or self.start < 0 or not isinstance(self.end, int) or isinstance(self.end, bool) or self.end <= self.start:
            raise ModelAdapterContractError("text evidence span is invalid")
        if self.json_pointer is not None and not isinstance(self.json_pointer, str):
            raise ModelAdapterContractError("text evidence pointer is invalid")

    def validate(self, input_parts: tuple[ModelInputPart, ...]) -> bool:
        part = next((item for item in input_parts if item.part_id == self.part_id), None)
        text = (part.text if part.kind == "text" else part.rendered_text) if part else None
        if not isinstance(text, str) or self.end > len(text):
            raise ModelAdapterContractError("text evidence is outside the request")
        if self.json_pointer is not None and (
            part.kind != "json" or not _valid_json_pointer(self.json_pointer)
        ):
            raise ModelAdapterContractError("text evidence JSON pointer is invalid")
        return True


@dataclass(frozen=True)
class ModelImageRegionEvidence:
    part_id: str
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        _require_text(self.part_id, "evidence part ID")
        values = (self.x, self.y, self.width, self.height)
        if any(not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) for value in values):
            raise ModelAdapterContractError("image region is invalid")
        if self.x < 0 or self.y < 0 or self.width <= 0 or self.height <= 0 or self.x + self.width > 1 or self.y + self.height > 1:
            raise ModelAdapterContractError("image region is outside normalized bounds")

    def validate(self, input_parts: tuple[ModelInputPart, ...]) -> bool:
        if not any(item.part_id == self.part_id and item.kind == "media" and item.media.modality is ModelModality.IMAGE for item in input_parts):
            raise ModelAdapterContractError("image evidence is outside the request")
        return True


@dataclass(frozen=True)
class ModelAudioIntervalEvidence:
    part_id: str
    start_ms: int
    end_ms: int

    def __post_init__(self) -> None:
        _require_text(self.part_id, "evidence part ID")
        if not isinstance(self.start_ms, int) or isinstance(self.start_ms, bool) or self.start_ms < 0 or not isinstance(self.end_ms, int) or isinstance(self.end_ms, bool) or self.end_ms <= self.start_ms:
            raise ModelAdapterContractError("audio evidence interval is invalid")

    def validate(self, input_parts: tuple[ModelInputPart, ...]) -> bool:
        if not any(item.part_id == self.part_id and item.kind == "media" and item.media.modality is ModelModality.AUDIO for item in input_parts):
            raise ModelAdapterContractError("audio evidence is outside the request")
        part = next(item for item in input_parts if item.part_id == self.part_id)
        if part.media.duration_ms is not None and self.end_ms > part.media.duration_ms:
            raise ModelAdapterContractError("audio evidence exceeds media duration")
        return True


@dataclass(frozen=True)
class ModelVideoRegionEvidence:
    part_id: str
    timestamp_ms: int
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        _require_text(self.part_id, "evidence part ID")
        if not isinstance(self.timestamp_ms, int) or isinstance(self.timestamp_ms, bool) or self.timestamp_ms < 0:
            raise ModelAdapterContractError("video evidence timestamp is invalid")
        ModelImageRegionEvidence(self.part_id, self.x, self.y, self.width, self.height)

    def validate(self, input_parts: tuple[ModelInputPart, ...]) -> bool:
        part = next((item for item in input_parts if item.part_id == self.part_id and item.kind == "media" and item.media.modality is ModelModality.VIDEO), None)
        if part is None:
            raise ModelAdapterContractError("video evidence is outside the request")
        if part.media.duration_ms is not None and self.timestamp_ms > part.media.duration_ms:
            raise ModelAdapterContractError("video evidence exceeds media duration")
        return True


@dataclass(frozen=True)
class ModelTextExtractionAnswer:
    question_id: str
    value: str | None
    found_probability: float | None = None
    evidence: tuple[ModelTextSpanEvidence, ...] = ()
    json_pointer: str | None = None
    kind: str = "text_extraction"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_kind(self.kind, "text_extraction")
        if self.value is not None and not isinstance(self.value, str):
            raise ModelAdapterContractError("text extraction value is invalid")
        if self.json_pointer is not None and not isinstance(self.json_pointer, str):
            raise ModelAdapterContractError("text extraction pointer is invalid")
        _validate_probability(self.found_probability)
        if not isinstance(self.evidence, tuple) or not all(isinstance(item, ModelTextSpanEvidence) for item in self.evidence):
            raise ModelAdapterContractError("text extraction evidence is invalid")


@dataclass(frozen=True)
class ModelDateExtractionAnswer:
    question_id: str
    value: str | None
    raw_text: str | None = None
    found_probability: float | None = None
    parse_state: str = "parsed"
    evidence: tuple[ModelTextSpanEvidence | ModelImageRegionEvidence | ModelVideoRegionEvidence | ModelAudioIntervalEvidence, ...] = ()
    kind: str = "date_extraction"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_kind(self.kind, "date_extraction")
        if self.parse_state not in {"parsed", "missing", "parse_failed"} or (self.parse_state == "parsed") != (self.value is not None):
            raise ModelAdapterContractError("date extraction parse state is invalid")
        if self.value is not None:
            try:
                date.fromisoformat(self.value)
            except ValueError as error:
                raise ModelAdapterContractError("date extraction value is invalid") from error
        _validate_probability(self.found_probability)
        if self.value is not None and not isinstance(self.value, str):
            raise ModelAdapterContractError("date extraction value is invalid")
        if self.raw_text is not None and not isinstance(self.raw_text, str):
            raise ModelAdapterContractError("date raw text is invalid")
        if not isinstance(self.evidence, tuple) or not all(isinstance(item, (ModelTextSpanEvidence, ModelImageRegionEvidence, ModelVideoRegionEvidence, ModelAudioIntervalEvidence)) for item in self.evidence):
            raise ModelAdapterContractError("date evidence is invalid")


@dataclass(frozen=True)
class ModelNumericInterval:
    kind: str
    lower: float
    upper: float
    lower_quantile: float | None = None
    upper_quantile: float | None = None

    def __post_init__(self) -> None:
        if self.kind not in {"inclusive_bounds", "central_quantiles"} or any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in (self.lower, self.upper)) or self.lower > self.upper:
            raise ModelAdapterContractError("numeric interval is invalid")
        if self.kind == "central_quantiles":
            if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or not 0 <= v <= 1 for v in (self.lower_quantile, self.upper_quantile)) or self.lower_quantile >= self.upper_quantile:
                raise ModelAdapterContractError("numeric quantiles are invalid")
        elif self.lower_quantile is not None or self.upper_quantile is not None:
            raise ModelAdapterContractError("numeric interval quantiles are invalid")


@dataclass(frozen=True)
class ModelOrdinalRatingAnswer:
    question_id: str
    value: float
    levels: tuple[str, ...]
    readout: str
    distribution: tuple[ModelOptionScore, ...] = ()
    confidence: ModelDecisionMeasure | None = None
    kind: str = "ordinal_rating"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_kind(self.kind, "ordinal_rating")
        if not isinstance(self.value, (int, float)) or isinstance(self.value, bool) or not math.isfinite(self.value):
            raise ModelAdapterContractError("ordinal value is invalid")
        _validate_unique_text_tuple(self.levels, "ordinal levels", non_empty=True)
        if self.readout not in {"median", "mean", "argmax"}:
            raise ModelAdapterContractError("ordinal readout is invalid")
        if self.distribution and tuple(item.option_id for item in self.distribution) != self.levels:
            raise ModelAdapterContractError("ordinal distribution levels are invalid")
        if self.distribution and (
            any(not 0 <= item.value <= 1 for item in self.distribution)
            or not math.isclose(sum(item.value for item in self.distribution), 1.0, abs_tol=1e-6)
        ):
            raise ModelAdapterContractError("ordinal distribution is invalid")


@dataclass(frozen=True)
class ModelProbabilityAnswer:
    question_id: str
    measure: ModelDecisionMeasure
    event: str = "yes"
    kind: str = "probability"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_kind(self.kind, "probability")
        if not isinstance(self.measure, ModelDecisionMeasure) or self.measure.kind not in {"probability", "calibrated_probability"}:
            raise ModelAdapterContractError("probability answer measure is invalid")
        _require_text(self.event, "probability event")


@dataclass(frozen=True)
class ModelSpatialRegion:
    region_id: str
    box: ModelImageRegionEvidence | ModelVideoRegionEvidence | None = None
    presence: ModelDecisionMeasure | None = None
    localization_confidence: ModelDecisionMeasure | None = None

    def __post_init__(self) -> None:
        _require_text(self.region_id, "spatial region ID")
        if self.box is not None and not isinstance(self.box, (ModelImageRegionEvidence, ModelVideoRegionEvidence)):
            raise ModelAdapterContractError("spatial region evidence is invalid")
        if self.presence is not None and not isinstance(self.presence, ModelDecisionMeasure):
            raise ModelAdapterContractError("spatial presence measure is invalid")
        if self.localization_confidence is not None and not isinstance(self.localization_confidence, ModelDecisionMeasure):
            raise ModelAdapterContractError("spatial localization confidence is invalid")
        if self.presence is not None and self.presence.kind not in {"probability", "calibrated_probability"}:
            raise ModelAdapterContractError("spatial presence measure is invalid")
        if self.localization_confidence is not None and self.localization_confidence.kind != "confidence":
            raise ModelAdapterContractError("spatial localization confidence is invalid")


@dataclass(frozen=True)
class ModelSpatialAnswer:
    question_id: str
    regions: tuple[ModelSpatialRegion, ...]
    count: int | None = None
    at_least: bool = False
    count_probabilities: tuple[ModelOptionScore, ...] = ()
    kind: str = "spatial"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_kind(self.kind, "spatial")
        if not isinstance(self.regions, tuple) or not all(isinstance(item, ModelSpatialRegion) for item in self.regions) or len({item.region_id for item in self.regions}) != len(self.regions):
            raise ModelAdapterContractError("spatial regions are invalid")
        if self.count is not None and (not isinstance(self.count, int) or isinstance(self.count, bool) or self.count < 0):
            raise ModelAdapterContractError("spatial count is invalid")
        if self.at_least and self.count is None:
            raise ModelAdapterContractError("spatial lower bound is missing")
        if self.count_probabilities:
            thresholds: list[int] = []
            values: list[float] = []
            for score in self.count_probabilities:
                match = re.fullmatch(r"k=(\d+)", score.option_id)
                if match is None or int(match.group(1)) < 1 or not 0 <= score.value <= 1:
                    raise ModelAdapterContractError("spatial count probabilities are invalid")
                thresholds.append(int(match.group(1)))
                values.append(score.value)
            if thresholds != sorted(set(thresholds)) or any(a < b for a, b in zip(values, values[1:], strict=False)):
                raise ModelAdapterContractError("spatial count probabilities are invalid")


@dataclass(frozen=True)
class ModelNumericEstimateAnswer:
    question_id: str
    value: float | None
    unit: str
    parse_state: str
    raw_text: str | None = None
    found_probability: float | None = None
    interval: ModelNumericInterval | None = None
    evidence: tuple[ModelTextSpanEvidence | ModelImageRegionEvidence | ModelAudioIntervalEvidence, ...] = ()
    kind: str = "numeric_estimate"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_kind(self.kind, "numeric_estimate")
        _require_text(self.unit, "estimate unit")
        if self.parse_state not in {"parsed", "missing", "parse_failed"} or (self.parse_state == "parsed") != (self.value is not None):
            raise ModelAdapterContractError("numeric estimate parse state is invalid")
        if self.value is not None and (not isinstance(self.value, (int, float)) or isinstance(self.value, bool) or not math.isfinite(self.value)):
            raise ModelAdapterContractError("numeric estimate value is invalid")
        _validate_probability(self.found_probability)
        if self.raw_text is not None and not isinstance(self.raw_text, str):
            raise ModelAdapterContractError("numeric estimate raw text is invalid")
        if self.interval is not None and not isinstance(self.interval, ModelNumericInterval):
            raise ModelAdapterContractError("numeric estimate interval is invalid")
        if self.interval is not None and self.value is not None and not self.interval.lower <= self.value <= self.interval.upper:
            raise ModelAdapterContractError("numeric estimate is outside its interval")
        if not isinstance(self.evidence, tuple) or not all(isinstance(item, (ModelTextSpanEvidence, ModelImageRegionEvidence, ModelVideoRegionEvidence, ModelAudioIntervalEvidence)) for item in self.evidence):
            raise ModelAdapterContractError("numeric estimate evidence is invalid")


@dataclass(frozen=True)
class ModelOptionSelectionAnswer:
    question_id: str
    option_ids: tuple[str, ...]
    probabilities: tuple[ModelOptionScore, ...] = ()
    probability_semantics: str | None = None
    kind: str = "option_selection"

    def __post_init__(self) -> None:
        _require_text(self.question_id, "answer question ID")
        _require_kind(self.kind, "option_selection")
        _validate_unique_text_tuple(self.option_ids, "selected option IDs", non_empty=True)
        if self.probability_semantics not in {None, "normalized", "independent"}:
            raise ModelAdapterContractError("selection probability semantics are invalid")
        if bool(self.probabilities) != (self.probability_semantics is not None) or not isinstance(self.probabilities, tuple) or not all(isinstance(item, ModelOptionScore) for item in self.probabilities):
            raise ModelAdapterContractError("selection probabilities are invalid")
        if self.probability_semantics == "normalized" and not math.isclose(sum(item.value for item in self.probabilities), 1.0, abs_tol=1e-6):
            raise ModelAdapterContractError("selection probabilities are not normalized")
        if any(item.value < 0 or item.value > 1 for item in self.probabilities):
            raise ModelAdapterContractError("selection probability is invalid")


ModelDecisionAnswer = ModelChoiceAnswer | ModelScoreVectorAnswer | ModelAbstentionAnswer | ModelNumericEstimateAnswer | ModelOptionSelectionAnswer | ModelTextExtractionAnswer | ModelDateExtractionAnswer | ModelOrdinalRatingAnswer | ModelProbabilityAnswer | ModelSpatialAnswer


def _validate_probability(value: float | None) -> None:
    if value is not None and (
        not isinstance(value, (int, float)) or isinstance(value, bool)
        or not math.isfinite(value) or not 0 <= value <= 1
    ):
        raise ModelAdapterContractError("probability is invalid")


@dataclass(frozen=True)
class ModelDecisionRequest:
    identity: ModelAdapterIdentity
    input_parts: tuple[ModelInputPart, ...]
    questions: tuple[ModelDecisionQuestion, ...]
    decision_id: str = "decision"
    mode: str = "choice"
    task_profile_id: str | None = None
    input_tokens: int | None = None
    limits: ModelAdapterLimits = ModelAdapterLimits()

    def __post_init__(self) -> None:
        _validate_request_parts(self.identity, self.input_parts)
        if not isinstance(self.questions, tuple) or not self.questions or not all(
            isinstance(item, ModelDecisionQuestion) for item in self.questions
        ):
            raise ModelAdapterContractError("decision questions are invalid")
        _validate_unique_text_tuple(
            tuple(item.question_id for item in self.questions),
            "question IDs",
            non_empty=True,
        )
        _require_text(self.decision_id, "decision ID")
        _require_text(self.mode, "decision mode")
        if self.task_profile_id is not None:
            _require_text(self.task_profile_id, "task profile ID")
        if self.input_tokens is not None and (
            not isinstance(self.input_tokens, int)
            or isinstance(self.input_tokens, bool)
            or self.input_tokens < 0
        ):
            raise ModelAdapterContractError("input token count is invalid")
        if not isinstance(self.limits, ModelAdapterLimits):
            raise ModelAdapterContractError("request limits are invalid")

    @property
    def question_ids(self) -> tuple[str, ...]:
        return tuple(question.question_id for question in self.questions)


@dataclass(frozen=True)
class ModelDecisionResult:
    identity: ModelAdapterIdentity
    question_ids: tuple[str, ...]
    answers: tuple[ModelDecisionAnswer, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.identity, ModelAdapterIdentity):
            raise ModelAdapterContractError("result identity is invalid")
        _validate_unique_text_tuple(self.question_ids, "result question IDs", non_empty=True)
        if not isinstance(self.answers, tuple) or len(self.answers) != len(self.question_ids) or not all(
            isinstance(answer, (ModelChoiceAnswer, ModelScoreVectorAnswer, ModelAbstentionAnswer, ModelNumericEstimateAnswer, ModelOptionSelectionAnswer, ModelTextExtractionAnswer, ModelDateExtractionAnswer, ModelOrdinalRatingAnswer, ModelProbabilityAnswer, ModelSpatialAnswer))
            for answer in self.answers
        ):
            raise ModelAdapterContractError("decision answers are invalid")
        if self.answers and tuple(answer.question_id for answer in self.answers) != self.question_ids:
            raise ModelAdapterContractError("decision answer order does not match question IDs")


class ModelGenerationAdapterProtocol(Protocol):
    def generate(
        self, request: ModelGenerationRequest, *, context: object
    ) -> ModelGenerationResult | Awaitable[ModelGenerationResult]: ...


class ModelDecisionAdapterProtocol(Protocol):
    def decide(
        self, request: ModelDecisionRequest, *, context: object
    ) -> ModelDecisionResult | Awaitable[ModelDecisionResult]: ...


def validate_model_adapter_result_identity(
    expected: ModelAdapterIdentity, actual: ModelAdapterIdentity
) -> bool:
    """Reject a result from an adapter identity other than the selected one."""

    if not isinstance(expected, ModelAdapterIdentity) or actual != expected:
        raise ModelAdapterContractError("model adapter result identity mismatch")
    return True


def validate_model_decision_result(  # noqa: C901 - validates the closed answer union in one pass.
    request: ModelDecisionRequest,
    result: ModelDecisionResult,
    descriptor: ModelAdapterDescriptor | None = None,
) -> bool:
    """Require exact identity and ordered question cardinality preservation."""

    if not isinstance(request, ModelDecisionRequest) or not isinstance(result, ModelDecisionResult):
        raise ModelAdapterContractError("decision result is invalid")
    validate_model_adapter_result_identity(request.identity, result.identity)
    if descriptor is not None and descriptor.identity != request.identity:
        raise ModelAdapterContractError("decision descriptor identity mismatch")
    if result.question_ids != request.question_ids:
        raise ModelAdapterContractError("decision result question IDs mismatch")
    for question, answer in zip(request.questions, result.answers, strict=True):
        if answer.kind not in question.answer_kinds:
            raise ModelAdapterContractError("decision answer kind is undeclared")
        if isinstance(answer, ModelChoiceAnswer):
            if answer.option_id not in {item[0] for item in question.options}:
                raise ModelAdapterContractError("choice option is undeclared")
        elif isinstance(answer, ModelOptionSelectionAnswer):
            if not set(answer.option_ids) <= {item[0] for item in question.options}:
                raise ModelAdapterContractError("selection option is undeclared")
            if answer.probabilities and tuple(score.option_id for score in answer.probabilities) != tuple(item[0] for item in question.options):
                raise ModelAdapterContractError("selection probability option is undeclared")
        elif isinstance(answer, ModelScoreVectorAnswer):
            if tuple(score.option_id for score in answer.scores) != tuple(
                item[0] for item in question.options
            ):
                raise ModelAdapterContractError("score option order is invalid")
        if isinstance(answer, ModelTextExtractionAnswer | ModelDateExtractionAnswer | ModelNumericEstimateAnswer):
            for evidence in answer.evidence:
                evidence.validate(request.input_parts)
        if isinstance(answer, ModelSpatialAnswer):
            for region in answer.regions:
                if region.box is not None:
                    region.box.validate(request.input_parts)
        if isinstance(answer, ModelNumericEstimateAnswer):
            if question.units and answer.unit not in question.units:
                raise ModelAdapterContractError("numeric estimate unit is undeclared")
            if question.bounds is not None:
                if answer.value is not None and not question.bounds[0] <= answer.value <= question.bounds[1]:
                    raise ModelAdapterContractError("numeric estimate is outside declared bounds")
                if answer.interval is not None and not question.bounds[0] <= answer.interval.lower <= answer.interval.upper <= question.bounds[1]:
                    raise ModelAdapterContractError("numeric interval is outside declared bounds")
        if descriptor is not None:
            if any(
                measure.calibration_basis not in descriptor.materials
                for measure in _answer_measures(answer)
                if measure.kind == "calibrated_probability"
            ):
                raise ModelAdapterContractError("calibration basis is undeclared")
            if isinstance(answer, ModelScoreVectorAnswer) and answer.score_semantics == "calibrated_probability" and answer.calibration_basis not in descriptor.materials:
                raise ModelAdapterContractError("calibration basis is undeclared")
    return True


def _answer_measures(answer: ModelDecisionAnswer) -> tuple[ModelDecisionMeasure, ...]:
    if isinstance(answer, ModelProbabilityAnswer):
        return (answer.measure,)
    if isinstance(answer, ModelOrdinalRatingAnswer) and answer.confidence is not None:
        return (answer.confidence,)
    if isinstance(answer, ModelSpatialAnswer):
        return tuple(
            measure
            for region in answer.regions
            for measure in (region.presence, region.localization_confidence)
            if measure is not None
        )
    return ()


def _valid_json_pointer(value: str) -> bool:
    return value == "" or (
        value.startswith("/")
        and all(re.search(r"~(?![01])", part) is None for part in value.split("/"))
    )


def validate_model_capability_request(
    descriptor: ModelAdapterDescriptor,
    *,
    operation: ModelOperation | str,
    input_modalities: Iterable[ModelModality | str],
    output_mode: str,
) -> ModelCapabilityVariant:
    """Return the single exact capability variant matching a request."""

    if not isinstance(descriptor, ModelAdapterDescriptor):
        raise ModelAdapterContractError("adapter descriptor is invalid")
    try:
        selected_operation = ModelOperation(operation)
        selected_modalities = _normalize_enum_set(
            input_modalities, ModelModality, "input modalities"
        )
    except (TypeError, ValueError) as exc:
        raise ModelAdapterContractError("model capability request is invalid") from exc
    _require_text(output_mode, "output mode")

    matches = tuple(
        variant
        for variant in descriptor.profile.variants
        if variant.operation is selected_operation
        and variant.input_modalities == selected_modalities
        and variant.output_mode == output_mode
    )
    if len(matches) != 1:
        raise ModelAdapterContractError("model capability request is unsupported")
    return matches[0]


def _descriptor_payload(descriptor: ModelAdapterDescriptor) -> dict[str, Any]:
    return {
        "identity": {
            "adapter_id": descriptor.identity.adapter_id,
            "profile_id": descriptor.identity.profile_id,
            "model_id": descriptor.identity.model_id,
            "model_revision": descriptor.identity.model_revision,
            "runtime_id": descriptor.identity.runtime_id,
        },
        "profile": {
            "permitted_uses": sorted(descriptor.profile.permitted_uses),
            "variants": sorted(
                (_variant_payload(variant) for variant in descriptor.profile.variants),
                key=_canonical_json,
            ),
        },
        "materials": sorted(
            (
                {
                    "role": material.role,
                    "revision": material.revision,
                    "digest": material.digest,
                }
                for material in descriptor.materials
            ),
            key=_canonical_json,
        ),
        "contract_version": descriptor.contract_version,
    }


def _variant_payload(variant: ModelCapabilityVariant) -> dict[str, Any]:
    return {
        "operation": variant.operation.value,
        "input_modalities": sorted(item.value for item in variant.input_modalities),
        "output_mode": variant.output_mode,
        "output_modalities": sorted(item.value for item in variant.output_modalities),
        "output_formats": sorted(variant.output_formats),
        "response_formats": sorted(variant.response_formats),
        "capabilities": sorted(variant.capabilities),
        "execution_modes": sorted(item.value for item in variant.execution_modes),
        "answer_kinds": sorted(variant.answer_kinds),
        "limits": {
            name: getattr(variant.limits, name)
            for name in variant.limits.__dataclass_fields__
        },
    }


def _variant_key(variant: ModelCapabilityVariant) -> tuple[Any, ...]:
    return (
        variant.operation,
        variant.input_modalities,
        variant.output_mode,
    )


def _normalize_enum_set(
    values: Iterable[Enum | str], enum_type: type[Enum], label: str
) -> frozenset[Any]:
    if isinstance(values, (str, bytes)):
        raise TypeError(f"{label} must be a collection")
    items = tuple(values)
    result = frozenset(enum_type(value) for value in items)
    if len(result) != len(items):
        raise ValueError(f"duplicate {label}")
    return result


def _normalize_text_set(values: Iterable[str], label: str) -> frozenset[str]:
    if isinstance(values, (str, bytes)):
        raise ModelAdapterContractError(f"{label} must be a collection")
    try:
        items = tuple(values)
        result = frozenset(items)
    except TypeError as exc:
        raise ModelAdapterContractError(f"{label} are invalid") from exc
    for value in result:
        _require_text(value, label)
    if len(result) != len(items):
        raise ModelAdapterContractError(f"duplicate {label}")
    return result


def _validate_request_parts(
    identity: ModelAdapterIdentity, input_parts: tuple[ModelInputPart, ...]
) -> None:
    if not isinstance(identity, ModelAdapterIdentity):
        raise ModelAdapterContractError("request identity is invalid")
    if not isinstance(input_parts, tuple) or not input_parts:
        raise ModelAdapterContractError("input parts are required")
    if not all(isinstance(part, ModelInputPart) for part in input_parts):
        raise ModelAdapterContractError("input parts are invalid")
    _validate_unique_text_tuple(
        tuple(part.part_id for part in input_parts), "input part IDs", non_empty=True
    )


def _validate_unique_text_tuple(
    values: tuple[str, ...], label: str, *, non_empty: bool
) -> None:
    if not isinstance(values, tuple) or (non_empty and not values):
        raise ModelAdapterContractError(f"{label} are invalid")
    for value in values:
        _require_text(value, label)
    if len(set(values)) != len(values):
        raise ModelAdapterContractError(f"{label} must be unique")


def _freeze_json(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not (float("-inf") < value < float("inf")):
            raise ModelAdapterContractError("JSON value is invalid")
        return value
    if isinstance(value, Mapping):
        if not all(isinstance(key, str) for key in value):
            raise ModelAdapterContractError("JSON object keys are invalid")
        return MappingProxyType({key: _freeze_json(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_json(item) for item in value)
    raise ModelAdapterContractError("JSON value is invalid")


def _require_text(value: object, label: str) -> None:
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ModelAdapterContractError(f"{label} is invalid")


def _require_kind(actual: str, expected: str) -> None:
    if actual != expected:
        raise ModelAdapterContractError("decision answer kind is invalid")


def _canonical_json(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


__all__ = [
    "ModelAdapterContractError",
    "ModelAdapterDescriptor",
    "ModelAdapterIdentity",
    "ModelAdapterBinding",
    "ModelAdapterExecutionContext",
    "ModelAdapterLimits",
    "ModelCapabilityProfile",
    "ModelCapabilityVariant",
    "ModelCancellationToken",
    "ModelExecutionMode",
    "ModelGenerationAdapterProtocol",
    "ModelGenerationRequest",
    "ModelGenerationResult",
    "ModelDecisionAdapterProtocol",
    "ModelDecisionAnswer",
    "ModelDecisionMeasure",
    "ModelTextSpanEvidence",
    "ModelImageRegionEvidence",
    "ModelAudioIntervalEvidence",
    "ModelVideoRegionEvidence",
    "ModelNumericEstimateAnswer",
    "ModelOptionSelectionAnswer",
    "ModelTextExtractionAnswer",
    "ModelDateExtractionAnswer",
    "ModelNumericInterval",
    "ModelOrdinalRatingAnswer",
    "ModelProbabilityAnswer",
    "ModelSpatialRegion",
    "ModelSpatialAnswer",
    "ModelDecisionQuestion",
    "ModelDecisionRequest",
    "ModelDecisionResult",
    "ModelInputPart",
    "ModelInputResolver",
    "ModelMediaInputReference",
    "ModelMediaOutputHandle",
    "ModelOutputPublisher",
    "ModelChoiceAnswer",
    "ModelScoreVectorAnswer",
    "ModelAbstentionAnswer",
    "ModelOptionScore",
    "ModelMaterialIdentity",
    "ModelModality",
    "ModelOperation",
    "validate_model_capability_request",
    "validate_model_adapter_result_identity",
    "validate_model_decision_result",
]
