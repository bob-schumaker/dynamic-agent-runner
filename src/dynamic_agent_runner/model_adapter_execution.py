"""Receiver-owned input media handles for caller-owned model adapters."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import asdict, dataclass
import json
from datetime import UTC, datetime
import hashlib
import inspect
import re
from threading import RLock
from typing import Callable
from uuid import uuid4

from dynamic_agent_runner.model_adapter_contracts import (
    ModelAdapterBinding,
    ModelAdapterContractError,
    ModelAdapterDescriptor,
    ModelAdapterExecutionContext,
    ModelAdapterLimits,
    ModelCapabilityVariant,
    ModelInputPart,
    ModelInputResolver,
    ModelGenerationRequest,
    ModelGenerationResult,
    ModelDecisionRequest,
    ModelDecisionResult,
    ModelMaterialIdentity,
    ModelMediaOutputHandle,
    ModelMediaInputReference,
    ModelModality,
    ModelExecutionMode,
    ModelOperation,
    ModelOutputPublisher,
    validate_model_adapter_result_identity,
    validate_model_capability_request,
    validate_model_decision_result,
)


class ModelInputHandleError(ValueError):
    """Redacted failure for model input handle preparation or resolution."""


class ModelOutputHandleError(ValueError):
    """Redacted failure for media output staging or publication."""


class ModelAdapterExecutionError(ValueError):
    """Stable, redacted failure at the provider-neutral adapter boundary."""


@dataclass
class _ModelMediaRecord:
    adapter_identity: tuple[str, ...]
    descriptor_digest: str
    issuer_id: str
    invocation_id: str
    material: tuple[str, ...]
    part_id: str
    modality: ModelModality
    media_type: str
    content: bytes
    digest: str
    expires_at: datetime
    media_metrics: tuple[int | None, int | None, int | None]
    state: str = "active"


class ModelInputHandleService:
    """Issue and reserve media references bound to an exact adapter invocation."""

    def __init__(
        self,
        *,
        owner: str,
        max_retained_bytes: int,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if (
            not isinstance(owner, str)
            or not owner.strip()
            or "\x00" in owner
            or not isinstance(max_retained_bytes, int)
            or isinstance(max_retained_bytes, bool)
            or max_retained_bytes <= 0
        ):
            raise ModelInputHandleError("model input handle service is unavailable")
        self._owner = owner
        self._max_retained_bytes = max_retained_bytes
        self._clock = clock or (lambda: datetime.now(UTC))
        self._records: dict[str, _ModelMediaRecord] = {}
        self._lock = RLock()

    def prepare(
        self,
        *,
        descriptor: ModelAdapterDescriptor,
        issuer_id: str,
        invocation_id: str,
        part_id: str,
        material: ModelMaterialIdentity,
        modality: str,
        media_type: str,
        content: bytes,
        pixel_count: int | None = None,
        duration_ms: int | None = None,
        frame_count: int | None = None,
        expires_at: datetime,
        now: datetime,
    ) -> ModelMediaInputReference:
        selected_modality = _validate_prepare_request(
            descriptor=descriptor,
            owner=self._owner,
            issuer_id=issuer_id,
            invocation_id=invocation_id,
            part_id=part_id,
            material=material,
            modality=modality,
            media_type=media_type,
            content=content,
            pixel_count=pixel_count,
            duration_ms=duration_ms,
            frame_count=frame_count,
        )
        issued_at = _utc(now)
        expiry = _utc(expires_at)
        if expiry <= issued_at:
            raise ModelInputHandleError("model input expiry is invalid")
        digest = hashlib.sha256(content).hexdigest()
        handle = uuid4().hex
        record = _ModelMediaRecord(
            adapter_identity=_identity_tuple(descriptor),
            descriptor_digest=descriptor.descriptor_digest,
            issuer_id=issuer_id,
            invocation_id=invocation_id,
            material=_material_tuple(material),
            part_id=part_id,
            modality=selected_modality,
            media_type=media_type,
            content=content,
            digest=digest,
            expires_at=expiry,
            media_metrics=(pixel_count, duration_ms, frame_count),
        )
        with self._lock:
            self._prune_expired(issued_at)
            retained = sum(len(item.content) for item in self._records.values())
            if len(content) > self._max_retained_bytes - retained:
                raise ModelInputHandleError("receiver media capacity is full")
            while handle in self._records:
                handle = uuid4().hex
            self._records[handle] = record
        return ModelMediaInputReference(
            reference_id=handle,
            modality=selected_modality,
            media_type=media_type,
            size_bytes=len(content),
            digest=digest,
            pixel_count=pixel_count,
            duration_ms=duration_ms,
            frame_count=frame_count,
        )

    def _prune_expired(self, now: datetime) -> None:
        expired = tuple(
            handle
            for handle, record in self._records.items()
            if record.expires_at <= now
        )
        for handle in expired:
            del self._records[handle]

    def create_resolver(
        self,
        *,
        references: tuple[ModelMediaInputReference, ...],
        input_parts: tuple[ModelInputPart, ...],
        descriptor: ModelAdapterDescriptor,
        operation: ModelOperation | str,
        output_mode: str,
        issuer_id: str,
        invocation_id: str,
        material: ModelMaterialIdentity,
        now: datetime,
        effective_limits: ModelAdapterLimits | None = None,
    ) -> ModelInputResolver:
        media_parts = _validate_resolver_request(
            references=references,
            input_parts=input_parts,
            descriptor=descriptor,
            operation=operation,
            output_mode=output_mode,
            issuer_id=issuer_id,
            owner=self._owner,
            material=material,
            effective_limits=effective_limits,
        )
        expected = (
            _identity_tuple(descriptor),
            descriptor.descriptor_digest,
            issuer_id,
            invocation_id,
            _material_tuple(material),
        )
        instant = _utc(now)
        handles = tuple(reference.reference_id for reference in references)
        with self._lock:
            records: list[_ModelMediaRecord] = []
            for reference, part in zip(references, media_parts, strict=True):
                record = self._records.get(reference.reference_id)
                if not _matches_record(record, reference, part, expected, instant):
                    raise ModelInputHandleError(
                        "model input references are unavailable"
                    )
                records.append(record)
            for record in records:
                record.state = "reserved"
        return _ScopedModelInputResolver(
            service=self, handles=handles, references=references
        )

    def _resolve(self, reference: ModelMediaInputReference) -> bytes:
        instant = _utc(self._clock())
        with self._lock:
            record = self._records.get(reference.reference_id)
            if (
                record is None
                or record.state != "reserved"
                or record.expires_at <= instant
                or record.modality is not reference.modality
                or record.media_type != reference.media_type
                or len(record.content) != reference.size_bytes
                or record.digest != reference.digest
                or hashlib.sha256(record.content).hexdigest() != reference.digest
            ):
                raise ModelInputHandleError("model input reference is unavailable")
            return record.content

    def _revoke(self, handles: tuple[str, ...]) -> None:
        with self._lock:
            for handle in handles:
                self._records.pop(handle, None)


@dataclass
class _ModelOutputRecord:
    invocation_id: str
    content: bytes
    handle: ModelMediaOutputHandle
    state: str = "staged"


class ModelOutputHandleService:
    """Bounded receiver-owned staging and atomic publication of media outputs."""

    def __init__(
        self,
        *,
        owner: str,
        max_staged_bytes: int,
    ) -> None:
        if (
            not isinstance(owner, str)
            or not owner.strip()
            or "\x00" in owner
            or not isinstance(max_staged_bytes, int)
            or isinstance(max_staged_bytes, bool)
            or max_staged_bytes <= 0
        ):
            raise ModelOutputHandleError("model output handle service is unavailable")
        self._owner = owner
        self._max_staged_bytes = max_staged_bytes
        self._records: dict[str, _ModelOutputRecord] = {}
        self._lock = RLock()

    def create_publisher(
        self,
        *,
        descriptor: ModelAdapterDescriptor,
        operation: ModelOperation | str,
        input_modalities: set[ModelModality | str] | frozenset[ModelModality | str],
        output_mode: str,
        invocation_id: str,
        now: datetime,
        effective_limits: ModelAdapterLimits | None = None,
    ) -> ModelOutputPublisher:
        if not isinstance(descriptor, ModelAdapterDescriptor):
            raise ModelOutputHandleError("model output descriptor is invalid")
        try:
            variant = validate_model_capability_request(
                descriptor,
                operation=operation,
                input_modalities=input_modalities,
                output_mode=output_mode,
            )
        except ModelAdapterContractError as error:
            raise ModelOutputHandleError("model output capability is unsupported") from error
        if variant.operation is not ModelOperation.GENERATION:
            raise ModelOutputHandleError("model output operation is unsupported")
        if not isinstance(invocation_id, str) or not invocation_id.strip() or "\x00" in invocation_id:
            raise ModelOutputHandleError("model output invocation is invalid")
        return _ScopedModelOutputPublisher(
            service=self,
            descriptor=descriptor,
            variant=variant,
            limits=_intersect_limits(variant.limits, effective_limits),
            invocation_id=invocation_id,
            created_at=_utc(now),
        )

    def _stage(  # noqa: C901 - validates each media output's modality-specific bounds.
        self,
        *,
        publisher: _ScopedModelOutputPublisher,
        modality: ModelModality | str,
        media_type: str,
        content: bytes,
        sample_count: int | None,
        duration_ms: int | None,
        pixel_count: int | None,
        frame_count: int | None,
    ) -> ModelMediaOutputHandle:
        try:
            selected_modality = ModelModality(modality)
        except (TypeError, ValueError) as error:
            raise ModelOutputHandleError("model output modality is invalid") from error
        if (
            selected_modality not in {ModelModality.IMAGE, ModelModality.AUDIO, ModelModality.VIDEO}
            or selected_modality not in publisher.variant.output_modalities
            or not isinstance(media_type, str)
            or not media_type.startswith(f"{selected_modality.value}/")
            or media_type not in publisher.variant.output_formats
            or not isinstance(content, bytes)
            or not content
        ):
            raise ModelOutputHandleError("model output is undeclared or invalid")
        limits = publisher.limits
        if limits.max_output_bytes is None or len(content) > limits.max_output_bytes:
            raise ModelOutputHandleError("model output exceeds declared limits")
        if selected_modality is ModelModality.AUDIO:
            if limits.max_output_audio_samples is None or limits.max_output_audio_duration_ms is None:
                raise ModelOutputHandleError("model output bounds are unavailable")
            _enforce_output_metric(sample_count, limits.max_output_audio_samples, "audio samples")
            _enforce_output_metric(duration_ms, limits.max_output_audio_duration_ms, "audio duration")
            if pixel_count is not None or frame_count is not None:
                raise ModelOutputHandleError("model output metadata is invalid")
        elif selected_modality is ModelModality.IMAGE:
            if limits.max_image_pixels is None:
                raise ModelOutputHandleError("model output bounds are unavailable")
            _enforce_output_metric(pixel_count, limits.max_image_pixels, "image pixels")
            if sample_count is not None or duration_ms is not None or frame_count is not None:
                raise ModelOutputHandleError("model output metadata is invalid")
        elif selected_modality is ModelModality.VIDEO:
            if limits.max_video_duration_ms is None or limits.max_video_frames is None:
                raise ModelOutputHandleError("model output bounds are unavailable")
            _enforce_output_metric(duration_ms, limits.max_video_duration_ms, "video duration")
            _enforce_output_metric(frame_count, limits.max_video_frames, "video frames")
            if sample_count is not None or pixel_count is not None:
                raise ModelOutputHandleError("model output metadata is invalid")
        if selected_modality is not ModelModality.IMAGE and pixel_count is not None:
            raise ModelOutputHandleError("model output metadata is invalid")
        digest = hashlib.sha256(content).hexdigest()
        handle = ModelMediaOutputHandle(
            reference_id=uuid4().hex,
            modality=selected_modality,
            media_type=media_type,
            size_bytes=len(content),
            digest=digest,
            sample_count=sample_count,
            duration_ms=duration_ms,
            pixel_count=pixel_count,
            frame_count=frame_count,
        )
        with self._lock:
            if not publisher.active:
                raise ModelOutputHandleError("model output publisher is unavailable")
            current = sum(len(item.content) for item in self._records.values())
            if len(content) > self._max_staged_bytes - current:
                raise ModelOutputHandleError("receiver output capacity is full")
            if len(content) > limits.max_output_bytes - publisher.staged_bytes:
                raise ModelOutputHandleError("model output exceeds declared limits")
            self._records[handle.reference_id] = _ModelOutputRecord(
                invocation_id=publisher.invocation_id,
                content=content,
                handle=handle,
            )
            publisher.handles.append(handle)
            publisher.staged_bytes += len(content)
        return handle

    def _publish(
        self,
        publisher: _ScopedModelOutputPublisher,
        handles: tuple[ModelMediaOutputHandle, ...],
    ) -> tuple[ModelMediaOutputHandle, ...]:
        if not publisher.active or not isinstance(handles, tuple):
            raise ModelOutputHandleError("model output publication is invalid")
        if not all(isinstance(handle, ModelMediaOutputHandle) for handle in handles):
            raise ModelOutputHandleError("model output publication is invalid")
        if handles != tuple(publisher.handles):
            raise ModelOutputHandleError("model output set is incomplete")
        if len({handle.reference_id for handle in handles}) != len(handles):
            raise ModelOutputHandleError("duplicate model output handle")
        media_modalities = publisher.variant.output_modalities & {
            ModelModality.IMAGE,
            ModelModality.AUDIO,
            ModelModality.VIDEO,
        }
        actual_modalities = {handle.modality for handle in handles}
        if not media_modalities <= actual_modalities:
            raise ModelOutputHandleError("model output set is incomplete")
        with self._lock:
            records: list[_ModelOutputRecord] = []
            for handle in handles:
                record = self._records.get(handle.reference_id)
                if (
                    not isinstance(handle, ModelMediaOutputHandle)
                    or record is None
                    or record.state != "staged"
                    or record.invocation_id != publisher.invocation_id
                    or record.handle != handle
                    or handle not in publisher.handles
                ):
                    raise ModelOutputHandleError("model output handle is unavailable")
                records.append(record)
            for record in records:
                record.state = "published"
            publisher.active = False
        return handles

    def resolve_published(
        self, handle: ModelMediaOutputHandle, *, invocation_id: str
    ) -> bytes:
        with self._lock:
            record = self._records.get(handle.reference_id)
            if (
                record is None
                or record.state != "published"
                or record.invocation_id != invocation_id
                or record.handle != handle
                or len(record.content) != handle.size_bytes
                or hashlib.sha256(record.content).hexdigest() != handle.digest
            ):
                raise ModelOutputHandleError("model output handle is unavailable")
            del self._records[handle.reference_id]
            return record.content

    def _discard(self, publisher: _ScopedModelOutputPublisher) -> None:
        with self._lock:
            for handle in publisher.handles:
                record = self._records.get(handle.reference_id)
                if record is not None and record.state == "staged":
                    del self._records[handle.reference_id]
            publisher.handles.clear()
            publisher.staged_bytes = 0
            publisher.active = False


@dataclass
class _ScopedModelOutputPublisher:
    service: ModelOutputHandleService
    descriptor: ModelAdapterDescriptor
    variant: ModelCapabilityVariant
    limits: ModelAdapterLimits
    invocation_id: str
    created_at: datetime
    handles: list[ModelMediaOutputHandle]
    staged_bytes: int = 0
    active: bool = True

    def __init__(self, *, service, descriptor, variant, limits, invocation_id, created_at):
        self.service = service
        self.descriptor = descriptor
        self.variant = variant
        self.limits = limits
        self.invocation_id = invocation_id
        self.created_at = created_at
        self.handles = []
        self.staged_bytes = 0
        self.active = True

    @property
    def staged_count(self) -> int:
        return len(self.handles)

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
    ) -> ModelMediaOutputHandle:
        return self.service._stage(
            publisher=self,
            modality=modality,
            media_type=media_type,
            content=content,
            sample_count=sample_count,
            duration_ms=duration_ms,
            pixel_count=pixel_count,
            frame_count=frame_count,
        )

    def publish(
        self, handles: tuple[ModelMediaOutputHandle, ...]
    ) -> tuple[ModelMediaOutputHandle, ...]:
        return self.service._publish(self, handles)

    def discard(self) -> None:
        self.service._discard(self)

def _validate_resolver_request(
    *,
    references: tuple[ModelMediaInputReference, ...],
    input_parts: tuple[ModelInputPart, ...],
    descriptor: ModelAdapterDescriptor,
    operation: ModelOperation | str,
    output_mode: str,
    issuer_id: str,
    owner: str,
    material: ModelMaterialIdentity,
    effective_limits: ModelAdapterLimits | None,
) -> tuple[ModelInputPart, ...]:
    if (
        not isinstance(references, tuple)
        or not references
        or not all(isinstance(item, ModelMediaInputReference) for item in references)
        or len({item.reference_id for item in references}) != len(references)
        or not isinstance(input_parts, tuple)
        or not all(isinstance(item, ModelInputPart) for item in input_parts)
        or not isinstance(descriptor, ModelAdapterDescriptor)
        or not isinstance(material, ModelMaterialIdentity)
        or material not in descriptor.materials
        or issuer_id != owner
    ):
        raise ModelInputHandleError("model input references are invalid")
    modalities = frozenset(
        ModelModality.TEXT
        if part.kind == "text"
        else ModelModality.JSON
        if part.kind == "json"
        else part.media.modality
        for part in input_parts
    )
    try:
        variant = validate_model_capability_request(
            descriptor,
            operation=operation,
            input_modalities=modalities,
            output_mode=output_mode,
        )
    except ValueError as error:
        raise ModelInputHandleError(
            "model input capability is unsupported"
        ) from error
    limits = _intersect_limits(variant.limits, effective_limits)
    if len({part.part_id for part in input_parts}) != len(input_parts):
        raise ModelInputHandleError("duplicate model input part")
    max_input_bytes = limits.max_input_bytes
    if max_input_bytes is None:
        raise ModelInputHandleError("model input byte limit is unavailable")
    input_size = sum(
        len(part.text.encode("utf-8"))
        if part.kind == "text"
        else len(part.rendered_text.encode("utf-8"))
        if part.kind == "json"
        else part.media.size_bytes
        for part in input_parts
    )
    if input_size > max_input_bytes:
        raise ModelInputHandleError("model input exceeds declared limits")
    media_parts = tuple(part for part in input_parts if part.kind == "media")
    if len(media_parts) != len(references):
        raise ModelInputHandleError("model input references do not match request")
    if tuple(part.media for part in media_parts) != references:
        raise ModelInputHandleError("model input references do not match request")
    _validate_media_limits(media_parts, limits)
    return media_parts


def _validate_prepare_request(  # noqa: C901 - validates receiver media authority and declared bounds.
    *,
    descriptor: ModelAdapterDescriptor,
    owner: str,
    issuer_id: str,
    invocation_id: str,
    part_id: str,
    material: ModelMaterialIdentity,
    modality: str,
    media_type: str,
    content: bytes,
    pixel_count: int | None,
    duration_ms: int | None,
    frame_count: int | None,
) -> ModelModality:
    if (
        not isinstance(descriptor, ModelAdapterDescriptor)
        or not isinstance(material, ModelMaterialIdentity)
        or material not in descriptor.materials
        or not isinstance(content, bytes)
        or not content
        or issuer_id != owner
    ):
        raise ModelInputHandleError("model input handle is invalid")
    for value in (issuer_id, invocation_id, part_id, media_type):
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise ModelInputHandleError("model input handle is invalid")
    if not re.fullmatch(r"[a-z0-9!#$&^_.+-]+/[a-z0-9!#$&^_.+-]+", media_type):
        raise ModelInputHandleError("model input handle is invalid")
    try:
        selected_modality = ModelModality(modality)
    except (TypeError, ValueError) as error:
        raise ModelInputHandleError("model input handle is invalid") from error
    if selected_modality not in {
        ModelModality.IMAGE,
        ModelModality.AUDIO,
        ModelModality.VIDEO,
    } or not media_type.startswith(f"{selected_modality.value}/"):
        raise ModelInputHandleError("model input handle is invalid")
    variants = tuple(
        variant
        for variant in descriptor.profile.variants
        if selected_modality in variant.input_modalities
    )
    byte_limits = tuple(
        variant.limits.max_input_bytes
        for variant in variants
        if variant.limits.max_input_bytes is not None
    )
    if not variants or (byte_limits and len(content) > min(byte_limits)):
        raise ModelInputHandleError("model input exceeds declared limits")
    for value in (pixel_count, duration_ms, frame_count):
        if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value <= 0):
            raise ModelInputHandleError("model media metadata is invalid")
    if (
        selected_modality is ModelModality.IMAGE and (duration_ms is not None or frame_count is not None)
        or selected_modality is ModelModality.AUDIO and (pixel_count is not None or frame_count is not None)
        or selected_modality is ModelModality.VIDEO and pixel_count is not None
    ):
        raise ModelInputHandleError("model media metadata is invalid")
    return selected_modality


def _validate_media_limits(
    media_parts: tuple[ModelInputPart, ...], limits: ModelAdapterLimits
) -> None:
    for part in media_parts:
        reference = part.media
        bounds = (
            (limits.max_image_pixels, reference.pixel_count)
            if reference.modality is ModelModality.IMAGE
            else (limits.max_audio_duration_ms, reference.duration_ms)
            if reference.modality is ModelModality.AUDIO
            else (limits.max_video_duration_ms, reference.duration_ms),
        )
        for maximum, actual in bounds:
            if maximum is not None and (actual is None or actual > maximum):
                raise ModelAdapterExecutionError("model media exceeds declared limits")
        if reference.modality is ModelModality.VIDEO and limits.max_video_frames is not None and (
            reference.frame_count is None or reference.frame_count > limits.max_video_frames
        ):
            raise ModelAdapterExecutionError("model media exceeds declared limits")
    if limits.max_audio_items is not None and sum(
        part.media.modality is ModelModality.AUDIO for part in media_parts
    ) > limits.max_audio_items:
        raise ModelAdapterExecutionError("model media exceeds declared limits")


@dataclass
class _ScopedModelInputResolver:
    service: ModelInputHandleService
    handles: tuple[str, ...]
    references: tuple[ModelMediaInputReference, ...]
    active: bool = True

    def resolve(self, reference: ModelMediaInputReference) -> bytes:
        if not self.active or reference not in self.references:
            raise ModelInputHandleError("model input reference is unavailable")
        return self.service._resolve(reference)

    def revoke(self) -> None:
        if not self.active:
            return
        self.service._revoke(self.handles)
        self.active = False


class ModelAdapterExecutionFacade:
    """Admit one generation call and own its receiver-side media authority."""

    def __init__(
        self,
        *,
        input_handles: ModelInputHandleService | None = None,
        output_handles: ModelOutputHandleService | None = None,
    ) -> None:
        self._input_handles = input_handles
        self._output_handles = output_handles

    async def execute_generation(  # noqa: C901 - one admission/dispatch/cleanup boundary.
        self,
        binding: ModelAdapterBinding,
        request: ModelGenerationRequest,
        *,
        issuer_id: str,
        invocation_id: str,
        now: datetime,
        cancellation: object,
        deadline_monotonic: float | None = None,
        effective_limits: ModelAdapterLimits | None = None,
        permitted_use: str = "workflow",
    ) -> ModelGenerationResult:
        resolver: ModelInputResolver = _UnavailableInputResolver()
        publisher: _ScopedModelOutputPublisher | None = None
        published = False
        resolver_revoked = False
        try:
            if (
                not isinstance(binding, ModelAdapterBinding)
                or not isinstance(request, ModelGenerationRequest)
                or request.identity != binding.descriptor.identity
            ):
                raise ModelAdapterExecutionError("adapter identity mismatch")
            descriptor = binding.descriptor
            if permitted_use not in descriptor.profile.permitted_uses:
                raise ModelAdapterExecutionError("adapter use is not permitted")
            modalities = _request_modalities(request.input_parts)
            try:
                variant = validate_model_capability_request(
                    descriptor,
                    operation=ModelOperation.GENERATION,
                    input_modalities=modalities,
                    output_mode=request.output_mode,
                )
            except ValueError:
                raise ModelAdapterExecutionError(
                    "adapter capability is unsupported"
                ) from None
            if request.output_format is not None and request.output_format not in (
                variant.output_formats | variant.response_formats
            ):
                raise ModelAdapterExecutionError("adapter output format is unsupported")
            limits = _intersect_limits(variant.limits, effective_limits)
            _validate_generation_input(request, limits)
            media_references = tuple(
                part.media for part in request.input_parts if part.kind == "media"
            )
            if media_references:
                if self._input_handles is None or binding.material is None:
                    raise ModelAdapterExecutionError("media resolver is unavailable")
                resolver = self._input_handles.create_resolver(
                    references=media_references,
                    input_parts=request.input_parts,
                    descriptor=descriptor,
                    operation=ModelOperation.GENERATION,
                    output_mode=request.output_mode,
                    issuer_id=issuer_id,
                    invocation_id=invocation_id,
                    material=binding.material,
                    now=now,
                    effective_limits=limits,
                )

            output_modalities = variant.output_modalities & {
                ModelModality.IMAGE,
                ModelModality.AUDIO,
                ModelModality.VIDEO,
            }
            if output_modalities:
                if self._output_handles is None:
                    raise ModelAdapterExecutionError("media publisher is unavailable")
                publisher = self._output_handles.create_publisher(
                    descriptor=descriptor,
                    operation=ModelOperation.GENERATION,
                    input_modalities=modalities,
                    output_mode=request.output_mode,
                    invocation_id=invocation_id,
                    now=now,
                    effective_limits=limits,
                )
            context = ModelAdapterExecutionContext(
                invocation_id=invocation_id,
                correlation_id=uuid4().hex,
                deadline_monotonic=deadline_monotonic,
                cancellation=cancellation,
                effective_limits=limits,
                input_resolver=resolver,
                output_publisher=_OutputStagingView(publisher),
            )
            _check_execution_context(context)
            method = binding.adapter.generate
            raw_result = await _invoke_operation(
                method, request, context, variant.execution_modes
            )
            _check_execution_context(context)
            if not isinstance(raw_result, ModelGenerationResult):
                raise ModelAdapterExecutionError("adapter result is invalid")
            validate_model_adapter_result_identity(
                descriptor.identity, raw_result.identity
            )
            _validate_generation_result(raw_result, variant, limits, publisher)
            _check_execution_context(context)
            resolver.revoke()
            resolver_revoked = True
            if publisher is not None:
                publisher.publish(raw_result.media_outputs)
                published = True
            elif raw_result.media_outputs:
                raise ModelAdapterExecutionError("adapter returned undeclared media")
            return raw_result
        except ModelAdapterExecutionError:
            raise
        except asyncio.CancelledError:
            _signal_cancellation(cancellation)
            raise ModelAdapterExecutionError("model adapter invocation cancelled") from None
        except ModelInputHandleError:
            raise ModelAdapterExecutionError("model input reference is unavailable") from None
        except ModelOutputHandleError:
            raise ModelAdapterExecutionError("model output is invalid") from None
        except ValueError as error:
            if "deadline" in str(error):
                raise ModelAdapterExecutionError("model adapter deadline expired") from None
            if "cancel" in str(error):
                raise ModelAdapterExecutionError("model adapter invocation cancelled") from None
            raise ModelAdapterExecutionError("model adapter contract is invalid") from None
        except Exception:
            raise ModelAdapterExecutionError("model adapter invocation failed") from None
        finally:
            cleanup_failed = False
            if not resolver_revoked:
                try:
                    resolver.revoke()
                except Exception:
                    cleanup_failed = True
            if publisher is not None and not published:
                try:
                    publisher.discard()
                except Exception:
                    cleanup_failed = True
            if cleanup_failed:
                raise ModelAdapterExecutionError("model adapter cleanup failed") from None

    async def execute_decision(  # noqa: C901 - one admission/dispatch/cleanup boundary.
        self,
        binding: ModelAdapterBinding,
        request: ModelDecisionRequest,
        *,
        issuer_id: str,
        invocation_id: str,
        now: datetime,
        cancellation: object,
        deadline_monotonic: float | None = None,
        effective_limits: ModelAdapterLimits | None = None,
        permitted_use: str = "workflow",
    ) -> ModelDecisionResult:
        resolver: ModelInputResolver = _UnavailableInputResolver()
        try:
            if not isinstance(binding, ModelAdapterBinding) or not isinstance(request, ModelDecisionRequest) or request.identity != binding.descriptor.identity:
                raise ModelAdapterExecutionError("adapter identity mismatch")
            descriptor = binding.descriptor
            if permitted_use not in descriptor.profile.permitted_uses:
                raise ModelAdapterExecutionError("adapter use is not permitted")
            modalities = _request_modalities(request.input_parts)
            variant = validate_model_capability_request(
                descriptor, operation=ModelOperation.DECISION,
                input_modalities=modalities, output_mode=request.mode,
            )
            if any(not question.answer_kinds <= variant.answer_kinds for question in request.questions):
                raise ModelAdapterExecutionError("decision answer capability is unsupported")
            limits = _intersect_limits(
                _intersect_limits(variant.limits, effective_limits), request.limits
            )
            _validate_decision_input(request, limits)
            media_references = tuple(part.media for part in request.input_parts if part.kind == "media")
            if media_references:
                if self._input_handles is None or binding.material is None:
                    raise ModelAdapterExecutionError("media resolver is unavailable")
                resolver = self._input_handles.create_resolver(
                    references=media_references, input_parts=request.input_parts,
                    descriptor=descriptor, operation=ModelOperation.DECISION,
            output_mode=request.mode, issuer_id=issuer_id,
                    invocation_id=invocation_id, material=binding.material, now=now,
                    effective_limits=limits,
                )
            context = ModelAdapterExecutionContext(
                invocation_id=invocation_id, correlation_id=uuid4().hex,
                deadline_monotonic=deadline_monotonic, cancellation=cancellation,
                effective_limits=limits, input_resolver=resolver,
                output_publisher=_OutputStagingView(None),
            )
            _check_execution_context(context)
            raw_result = await _invoke_operation(
                binding.adapter.decide, request, context, variant.execution_modes
            )
            _check_execution_context(context)
            if not isinstance(raw_result, ModelDecisionResult):
                raise ModelAdapterExecutionError("adapter result is invalid")
            validate_model_decision_result(request, raw_result, descriptor)
            if limits.max_result_bytes is None or len(json.dumps(
                asdict(raw_result), ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")) > limits.max_result_bytes:
                raise ModelAdapterExecutionError("decision result exceeds declared limits")
            if any(answer.kind not in variant.answer_kinds for answer in raw_result.answers):
                raise ModelAdapterExecutionError("decision answer capability is unsupported")
            return raw_result
        except ModelAdapterExecutionError:
            raise
        except asyncio.CancelledError:
            _signal_cancellation(cancellation)
            raise ModelAdapterExecutionError("model adapter invocation cancelled") from None
        except ModelInputHandleError:
            raise ModelAdapterExecutionError("model input reference is unavailable") from None
        except ValueError as error:
            if "deadline" in str(error):
                raise ModelAdapterExecutionError("model adapter deadline expired") from None
            if "cancel" in str(error):
                raise ModelAdapterExecutionError("model adapter invocation cancelled") from None
            raise ModelAdapterExecutionError("model adapter contract is invalid") from None
        except Exception:
            raise ModelAdapterExecutionError("model adapter invocation failed") from None
        finally:
            try:
                resolver.revoke()
            except Exception:
                raise ModelAdapterExecutionError("model adapter cleanup failed") from None


@dataclass
class _OutputStagingView:
    publisher: _ScopedModelOutputPublisher | None

    def stage(self, **kwargs) -> ModelMediaOutputHandle:
        if self.publisher is None:
            raise ModelOutputHandleError("media output is not declared")
        return self.publisher.stage(**kwargs)


class _UnavailableInputResolver:
    def resolve(self, reference: ModelMediaInputReference) -> bytes:
        raise ModelInputHandleError("model input reference is unavailable")

    def revoke(self) -> None:
        return None


async def _invoke_operation(method, request, context, execution_modes):
    _validate_execution_mode(method, execution_modes)
    try:
        raw_result = method(request, context=context)
    except asyncio.CancelledError:
        raise
    except Exception:
        _check_execution_context(context)
        raise ModelAdapterExecutionError("model adapter invocation failed") from None
    if inspect.isawaitable(raw_result):
        if ModelExecutionMode.ASYNC not in execution_modes:
            close = getattr(raw_result, "close", None)
            if callable(close):
                close()
            raise ModelAdapterExecutionError("adapter returned an undeclared awaitable")
        try:
            return await raw_result
        except asyncio.CancelledError:
            raise
        except Exception:
            _check_execution_context(context)
            raise ModelAdapterExecutionError("model adapter invocation failed") from None
    if ModelExecutionMode.SYNC not in execution_modes:
        raise ModelAdapterExecutionError("adapter returned an undeclared synchronous result")
    return raw_result


def _validate_execution_mode(method, execution_modes) -> None:
    mode = ModelExecutionMode.ASYNC if inspect.iscoroutinefunction(method) else ModelExecutionMode.SYNC
    if mode not in execution_modes:
        raise ModelAdapterExecutionError("adapter execution mode is unsupported")


def _request_modalities(
    input_parts: tuple[ModelInputPart, ...],
) -> frozenset[ModelModality]:
    return frozenset(
        ModelModality.TEXT
        if part.kind == "text"
        else ModelModality.JSON
        if part.kind == "json"
        else part.media.modality
        for part in input_parts
    )


def _intersect_limits(
    profile_limits: ModelAdapterLimits,
    host_limits: ModelAdapterLimits | None,
) -> ModelAdapterLimits:
    if host_limits is None:
        return profile_limits
    return ModelAdapterLimits(
        **{
            name: (
                min(profile_value, host_value)
                if profile_value is not None and host_value is not None
                else profile_value if profile_value is not None else host_value
            )
            for name in profile_limits.__dataclass_fields__
            for profile_value, host_value in (
                (getattr(profile_limits, name), getattr(host_limits, name)),
            )
        }
    )


def _validate_generation_input(
    request: ModelGenerationRequest, limits: ModelAdapterLimits
) -> None:
    if limits.max_input_parts is None or len(request.input_parts) > limits.max_input_parts:
        raise ModelAdapterExecutionError("model input part limit is unavailable or exceeded")
    input_bytes = sum(
        len(part.text.encode("utf-8"))
        if part.kind == "text"
        else len(part.rendered_text.encode("utf-8"))
        if part.kind == "json"
        else part.media.size_bytes
        for part in request.input_parts
    ) + len(request.output_mode.encode("utf-8")) + len((request.output_format or "").encode("utf-8")) + len(
        json.dumps(_thaw_json(request.parameters), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    if limits.max_input_bytes is None or input_bytes > limits.max_input_bytes:
        raise ModelAdapterExecutionError("model input byte limit is unavailable or exceeded")
    if limits.max_input_tokens is not None and (
        request.input_tokens is None or request.input_tokens > limits.max_input_tokens
    ):
        raise ModelAdapterExecutionError("model input token limit is unavailable or exceeded")


def _validate_decision_input(
    request: ModelDecisionRequest, limits: ModelAdapterLimits
) -> None:
    _validate_generation_input(
        ModelGenerationRequest(
            identity=request.identity, input_parts=request.input_parts,
            output_mode="decision", input_tokens=request.input_tokens,
        ),
        limits,
    )
    question_bytes = sum(
        len(question.question_id.encode("utf-8"))
        + len(question.text.encode("utf-8"))
        + sum(len(option_id.encode("utf-8")) + len(label.encode("utf-8")) for option_id, label in question.options)
        + sum(len(value.encode("utf-8")) for value in (*question.answer_kinds, *question.units))
        + (len(str(question.bounds).encode("utf-8")) if question.bounds is not None else 0)
        for question in request.questions
    ) + len(request.decision_id.encode("utf-8")) + len(request.mode.encode("utf-8"))
    if request.task_profile_id is not None:
        question_bytes += len(request.task_profile_id.encode("utf-8"))
    part_bytes = sum(
        len(part.text.encode("utf-8")) if part.kind == "text"
        else len(part.rendered_text.encode("utf-8")) if part.kind == "json"
        else part.media.size_bytes
        for part in request.input_parts
    )
    if limits.max_input_bytes is None or part_bytes + question_bytes > limits.max_input_bytes:
        raise ModelAdapterExecutionError("decision input byte limit is unavailable or exceeded")
    if limits.max_decision_questions is None or len(request.questions) > limits.max_decision_questions:
        raise ModelAdapterExecutionError("decision question limit is exceeded")
    if any(question.options for question in request.questions) and (
        limits.max_options_per_question is None or any(
        len(question.options) > limits.max_options_per_question for question in request.questions
        )
    ):
        raise ModelAdapterExecutionError("decision option limit is exceeded")


def _thaw_json(value):
    if isinstance(value, Mapping):
        return {key: _thaw_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_json(item) for item in value]
    return value


def _validate_generation_result(
    result: ModelGenerationResult,
    variant: ModelCapabilityVariant,
    limits: ModelAdapterLimits,
    publisher: _ScopedModelOutputPublisher | None,
) -> None:
    if variant.output_mode in {"text", "text+audio"} and result.text is None:
        raise ModelAdapterExecutionError("adapter omitted required text output")
    if result.text is not None and ModelModality.TEXT not in variant.output_modalities:
        raise ModelAdapterExecutionError("adapter returned undeclared text output")
    for handle in result.media_outputs:
        if (
            handle.modality not in variant.output_modalities
            or handle.media_type not in variant.output_formats
        ):
            raise ModelAdapterExecutionError("adapter returned undeclared media output")
    staged_handles = tuple(publisher.handles) if publisher is not None else ()
    if result.media_outputs != staged_handles:
        raise ModelAdapterExecutionError("adapter output does not match staged media")
    if result.text is None and not result.media_outputs:
        raise ModelAdapterExecutionError("adapter returned an empty result")
    output_bytes = (len(result.text.encode("utf-8")) if result.text else 0) + sum(
        handle.size_bytes for handle in result.media_outputs
    )
    if output_bytes and (
        limits.max_output_bytes is None or output_bytes > limits.max_output_bytes
    ):
        raise ModelAdapterExecutionError("model output exceeds declared limits")
    result_bytes = output_bytes + sum(
        len(handle.reference_id.encode("utf-8")) + len(handle.media_type.encode("utf-8"))
        for handle in result.media_outputs
    )
    if limits.max_result_bytes is not None and result_bytes > limits.max_result_bytes:
        raise ModelAdapterExecutionError("model result exceeds declared limits")


def _check_execution_context(context: ModelAdapterExecutionContext) -> None:
    try:
        context.raise_if_cancelled()
    except ValueError as error:
        if "deadline" in str(error):
            raise ModelAdapterExecutionError("model adapter deadline expired") from None
        raise ModelAdapterExecutionError("model adapter invocation cancelled") from None


def _signal_cancellation(cancellation: object) -> None:
    cancel = getattr(cancellation, "cancel", None)
    if callable(cancel):
        try:
            cancel()
        except Exception:
            return


def _identity_tuple(descriptor: ModelAdapterDescriptor) -> tuple[str, ...]:
    identity = descriptor.identity
    return (
        identity.adapter_id,
        identity.profile_id,
        identity.model_id,
        identity.model_revision,
        identity.runtime_id,
    )


def _material_tuple(material: ModelMaterialIdentity) -> tuple[str, ...]:
    return (material.role, material.revision, material.digest)


def _enforce_output_metric(
    value: int | None, limit: int | None, label: str
) -> None:
    if value is not None and (
        not isinstance(value, int) or isinstance(value, bool) or value <= 0
    ):
        raise ModelOutputHandleError(f"model output {label} is invalid")
    if limit is not None and (value is None or value > limit):
        raise ModelOutputHandleError(f"model output {label} exceeds declared limits")


def _matches_record(
    record: _ModelMediaRecord | None,
    reference: ModelMediaInputReference,
    part: ModelInputPart,
    expected_binding: tuple[object, ...],
    now: datetime,
) -> bool:
    if record is None or record.state != "active" or record.expires_at <= now:
        return False
    actual_binding = (
        record.adapter_identity,
        record.descriptor_digest,
        record.issuer_id,
        record.invocation_id,
        record.material,
    )
    return (
        actual_binding == expected_binding
        and record.part_id == part.part_id
        and record.modality is reference.modality
        and record.media_type == reference.media_type
        and len(record.content) == reference.size_bytes
        and record.digest == reference.digest
        and record.media_metrics == (reference.pixel_count, reference.duration_ms, reference.frame_count)
    )


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ModelInputHandleError("model input time is invalid")
    return value.astimezone(UTC)


__all__ = [
    "ModelAdapterExecutionError",
    "ModelAdapterExecutionFacade",
    "ModelInputHandleError",
    "ModelInputHandleService",
    "ModelInputResolver",
    "ModelOutputHandleError",
    "ModelOutputHandleService",
]
