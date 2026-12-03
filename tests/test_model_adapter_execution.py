from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import pytest
import asyncio

from dynamic_agent_runner.model_adapter_contracts import (
    ModelAdapterDescriptor,
    ModelAdapterIdentity,
    ModelAdapterLimits,
    ModelCapabilityProfile,
    ModelCapabilityVariant,
    ModelInputPart,
    ModelMaterialIdentity,
    ModelMediaOutputHandle,
    ModelGenerationRequest,
    ModelGenerationResult,
    ModelDecisionQuestion,
    ModelDecisionRequest,
    ModelDecisionResult,
    ModelChoiceAnswer,
)
from dynamic_agent_runner.model_adapter_execution import (
    ModelInputHandleService,
    ModelOutputHandleService,
    ModelAdapterBinding,
    ModelAdapterExecutionError,
    ModelAdapterExecutionFacade,
)
import dynamic_agent_runner as dar


def _descriptor(*, max_image_pixels: int | None = None) -> tuple[ModelAdapterDescriptor, ModelMaterialIdentity]:
    material = ModelMaterialIdentity("weights", "r1", "a" * 64)
    descriptor = ModelAdapterDescriptor(
        identity=ModelAdapterIdentity("adapter", "profile", "model", "r1", "runtime"),
        profile=ModelCapabilityProfile(
            permitted_uses=frozenset({"workflow"}),
            variants=(
                ModelCapabilityVariant(
                    operation="generation",
                    input_modalities=frozenset({"text", "image"}),
                    output_mode="text",
                    output_modalities=frozenset({"text"}),
                    limits=ModelAdapterLimits(max_input_bytes=1024, max_input_parts=4, max_image_pixels=max_image_pixels, max_output_bytes=1024),
                ),
            ),
        ),
        materials=(material,),
        contract_version="v1",
    )
    return descriptor, material


def _prepare(service, descriptor, material, *, now, create_resolver=True):
    payload = b"private image bytes"
    reference = service.prepare(
        descriptor=descriptor,
        issuer_id="host-a",
        invocation_id="invocation-1",
        part_id="image-1",
        material=material,
        modality="image",
        media_type="image/png",
        content=payload,
        pixel_count=4,
        expires_at=now + timedelta(minutes=1),
        now=now,
    )
    part = ModelInputPart(part_id="image-1", kind="media", media=reference)
    resolver = None
    if create_resolver:
        resolver = service.create_resolver(
            references=(reference,),
            input_parts=(ModelInputPart(part_id="prompt", kind="text", text="Describe"), part),
            descriptor=descriptor,
            issuer_id="host-a",
            invocation_id="invocation-1",
            material=material,
            operation="generation",
            output_mode="text",
            now=now,
        )
    return payload, reference, part, resolver


def test_model_media_is_resolved_only_by_bound_invocation_and_revoked() -> None:
    assert dar.ModelInputHandleService is ModelInputHandleService
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor, material = _descriptor()
    service = ModelInputHandleService(owner="host-a", max_retained_bytes=4096, clock=lambda: now)
    payload, reference, _part, resolver = _prepare(
        service, descriptor, material, now=now
    )

    assert resolver.resolve(reference) == payload
    resolver.revoke()
    assert reference.reference_id not in service._records
    with pytest.raises(ValueError, match="unavailable"):
        resolver.resolve(reference)
    with pytest.raises(ValueError, match="unavailable"):
        service.create_resolver(
            references=(reference,), input_parts=(ModelInputPart(part_id="prompt", kind="text", text="Describe"), _part), descriptor=descriptor,
            issuer_id="host-a", invocation_id="invocation-1", material=material,
            operation="generation", output_mode="text",
            now=now,
        )


def test_model_media_pixel_bound_is_checked_before_resolution() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor, material = _descriptor(max_image_pixels=16)
    service = ModelInputHandleService(owner="host-a", max_retained_bytes=4096, clock=lambda: now)
    reference = service.prepare(
        descriptor=descriptor, issuer_id="host-a", invocation_id="i1",
        part_id="image", material=material, modality="image", media_type="image/png",
        content=b"image", pixel_count=17, expires_at=now + timedelta(minutes=1), now=now,
    )
    parts = (ModelInputPart("prompt", "text", text="describe"), ModelInputPart("image", "media", media=reference))
    with pytest.raises(ValueError, match="limits"):
        service.create_resolver(
            references=(reference,), input_parts=parts, descriptor=descriptor,
            operation="generation", output_mode="text", issuer_id="host-a",
            invocation_id="i1", material=material, now=now,
        )
    lower_reference = service.prepare(
        descriptor=descriptor, issuer_id="host-a", invocation_id="i2",
        part_id="image2", material=material, modality="image", media_type="image/png",
        content=b"image", pixel_count=12, expires_at=now + timedelta(minutes=1), now=now,
    )
    with pytest.raises(ValueError, match="limits"):
        service.create_resolver(
            references=(lower_reference,),
            input_parts=(ModelInputPart("prompt", "text", text="describe"), ModelInputPart("image2", "media", media=lower_reference)),
            descriptor=descriptor, operation="generation", output_mode="text", issuer_id="host-a",
            invocation_id="i2", material=material, now=now,
            effective_limits=ModelAdapterLimits(max_image_pixels=10),
        )


def test_generation_facade_resolves_mixed_text_and_receiver_media_for_one_call() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor, material = _descriptor()
    service = ModelInputHandleService(owner="host-a", max_retained_bytes=4096, clock=lambda: now)
    payload, reference, _part, _resolver = _prepare(
        service, descriptor, material, now=now, create_resolver=False
    )

    class Adapter:
        def generate(self, request, *, context):
            assert context.input_resolver.resolve(reference) == payload
            return ModelGenerationResult(identity=descriptor.identity, text="described")

    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart("prompt", "text", text="describe"), ModelInputPart("image-1", "media", media=reference)),
        output_mode="text",
    )
    result = asyncio.run(ModelAdapterExecutionFacade(input_handles=service).execute_generation(
        ModelAdapterBinding(descriptor=descriptor, adapter=Adapter(), material=material),
        request, issuer_id="host-a", invocation_id="invocation-1", now=now,
        cancellation=_Cancellation(),
    ))
    assert result.text == "described"
    assert reference.reference_id not in service._records



@pytest.mark.parametrize(
    "binding_change",
    ["issuer", "invocation", "descriptor", "profile", "material", "part", "modality", "duplicate"],
)
def test_wrong_model_media_binding_rejects_before_resolver_creation(
    binding_change: str
) -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor, material = _descriptor()
    service = ModelInputHandleService(owner="host-a", max_retained_bytes=4096, clock=lambda: now)
    _payload, reference, part, _resolver = _prepare(
        service, descriptor, material, now=now, create_resolver=False
    )
    kwargs = {
        "references": (reference,),
        "input_parts": (ModelInputPart(part_id="prompt", kind="text", text="Describe"), part),
        "descriptor": descriptor,
        "issuer_id": "host-a",
        "invocation_id": "invocation-1",
        "material": material,
        "operation": "generation",
        "output_mode": "text",
        "now": now,
    }
    if binding_change == "issuer":
        kwargs["issuer_id"] = "host-b"
    elif binding_change == "invocation":
        kwargs["invocation_id"] = "invocation-2"
    elif binding_change == "descriptor":
        kwargs["descriptor"] = ModelAdapterDescriptor(
            identity=ModelAdapterIdentity("other", "profile", "model", "r1", "runtime"),
            profile=descriptor.profile,
            materials=descriptor.materials,
            contract_version=descriptor.contract_version,
        )
    elif binding_change == "profile":
        kwargs["descriptor"] = ModelAdapterDescriptor(
            identity=ModelAdapterIdentity("adapter", "other-profile", "model", "r1", "runtime"),
            profile=descriptor.profile,
            materials=descriptor.materials,
            contract_version=descriptor.contract_version,
        )
    elif binding_change == "material":
        kwargs["material"] = ModelMaterialIdentity("weights", "r2", "b" * 64)
    elif binding_change == "part":
        kwargs["input_parts"] = (
            ModelInputPart(part_id="prompt", kind="text", text="Describe"),
            ModelInputPart(part_id="other-part", kind="media", media=reference),
        )
    elif binding_change == "modality":
        from dataclasses import replace

        wrong_ref = replace(reference, modality="audio", media_type="audio/pcm")
        kwargs["references"] = (wrong_ref,)
        kwargs["input_parts"] = (
            ModelInputPart(part_id="prompt", kind="text", text="Describe"),
            ModelInputPart(part_id="image-1", kind="media", media=wrong_ref),
        )
    elif binding_change == "duplicate":
        kwargs["references"] = (reference, reference)
        kwargs["input_parts"] = (part, part)

    with pytest.raises(ValueError):
        service.create_resolver(**kwargs)


def test_model_media_rejects_expired_oversized_and_forged_references() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor, material = _descriptor()
    service = ModelInputHandleService(owner="host-a", max_retained_bytes=4096, clock=lambda: now)
    with pytest.raises(ValueError):
        service.prepare(
            descriptor=descriptor,
            issuer_id="host-a",
            invocation_id="invocation-1",
            part_id="too-large",
            material=material,
            modality="image",
            media_type="image/png",
            content=b"x" * 2048,
            expires_at=now + timedelta(minutes=1),
            now=now,
        )
    payload, reference, part, _resolver = _prepare(
        service, descriptor, material, now=now, create_resolver=False
    )
    from dataclasses import replace

    forged = replace(reference, digest=sha256(b"forged").hexdigest())
    with pytest.raises(ValueError):
        service.create_resolver(
            references=(forged,), input_parts=(ModelInputPart(part_id="prompt", kind="text", text="Describe"), ModelInputPart(part_id="image-1", kind="media", media=forged)),
            descriptor=descriptor, issuer_id="host-a", invocation_id="invocation-1",
            operation="generation", output_mode="text",
            material=material, now=now,
        )
    with pytest.raises(ValueError):
        service.create_resolver(
            references=(reference,), input_parts=(ModelInputPart(part_id="prompt", kind="text", text="Describe"), part), descriptor=descriptor,
            issuer_id="host-a", invocation_id="invocation-1", material=material,
            operation="generation", output_mode="text",
            now=now + timedelta(minutes=2),
        )


def test_resolver_rejects_an_unsupported_exact_modality_combination() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor, material = _descriptor()
    service = ModelInputHandleService(owner="host-a", max_retained_bytes=4096, clock=lambda: now)
    _payload, reference, part, _resolver = _prepare(
        service, descriptor, material, now=now, create_resolver=False
    )

    with pytest.raises(ValueError, match="capability"):
        service.create_resolver(
            references=(reference,), input_parts=(part,), descriptor=descriptor,
            issuer_id="host-a", invocation_id="invocation-1", material=material,
            operation="generation", output_mode="text", now=now,
        )


def test_resolver_enforces_combined_input_byte_limit_and_expiry() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    clock_now = [now]
    descriptor, material = _descriptor()
    service = ModelInputHandleService(owner="host-a", max_retained_bytes=4096, clock=lambda: clock_now[0])
    payload = b"x" * 1000
    reference = service.prepare(
        descriptor=descriptor, issuer_id="host-a", invocation_id="invocation-1",
        part_id="image-1", material=material, modality="image", media_type="image/png",
        content=payload, expires_at=now + timedelta(minutes=1), now=now,
    )
    parts = (
        ModelInputPart(part_id="prompt", kind="text", text="prompt exceeds total limit"),
        ModelInputPart(part_id="image-1", kind="media", media=reference),
    )
    with pytest.raises(ValueError, match="limits"):
        service.create_resolver(
            references=(reference,), input_parts=parts, descriptor=descriptor,
            operation="generation", output_mode="text", issuer_id="host-a",
            invocation_id="invocation-1", material=material, now=now,
        )

    smaller = service.prepare(
        descriptor=descriptor, issuer_id="host-a", invocation_id="invocation-1",
        part_id="small-image", material=material, modality="image", media_type="image/png",
        content=b"small", expires_at=now + timedelta(seconds=1), now=now,
    )
    resolver = service.create_resolver(
        references=(smaller,),
        input_parts=(
            ModelInputPart(part_id="prompt", kind="text", text="look"),
            ModelInputPart(part_id="small-image", kind="media", media=smaller),
        ),
        descriptor=descriptor, operation="generation", output_mode="text",
        issuer_id="host-a", invocation_id="invocation-1", material=material, now=now,
    )
    clock_now[0] += timedelta(seconds=2)
    with pytest.raises(ValueError, match="unavailable"):
        resolver.resolve(smaller)
    resolver.revoke()


def test_receiver_owned_media_storage_has_a_total_byte_cap() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor, material = _descriptor()
    service = ModelInputHandleService(
        owner="host-a", max_retained_bytes=10, clock=lambda: now
    )
    reference = service.prepare(
        descriptor=descriptor, issuer_id="host-a", invocation_id="i1",
        part_id="p1", material=material, modality="image", media_type="image/png",
        content=b"1234567890", expires_at=now + timedelta(minutes=1), now=now,
    )
    with pytest.raises(ValueError, match="capacity"):
        service.prepare(
            descriptor=descriptor, issuer_id="host-a", invocation_id="i2",
            part_id="p2", material=material, modality="image", media_type="image/png",
            content=b"x", expires_at=now + timedelta(minutes=1), now=now,
        )

    resolver = service.create_resolver(
        references=(reference,),
        input_parts=(
            ModelInputPart(part_id="prompt", kind="text", text="describe"),
            ModelInputPart(part_id="p1", kind="media", media=reference),
        ),
        descriptor=descriptor, operation="generation", output_mode="text",
        issuer_id="host-a", invocation_id="i1", material=material, now=now,
    )
    resolver.revoke()
    reused = service.prepare(
        descriptor=descriptor, issuer_id="host-a", invocation_id="i2",
        part_id="p2", material=material, modality="image", media_type="image/png",
        content=b"x", expires_at=now + timedelta(minutes=1), now=now,
    )
    assert reused.size_bytes == 1


def _audio_output_descriptor() -> ModelAdapterDescriptor:
    return ModelAdapterDescriptor(
        identity=ModelAdapterIdentity("adapter", "profile", "model", "r1", "runtime"),
        profile=ModelCapabilityProfile(
            permitted_uses=frozenset({"workflow"}),
            variants=(
                ModelCapabilityVariant(
                    operation="generation",
                    input_modalities=frozenset({"text"}),
                    output_mode="audio",
                    output_modalities=frozenset({"text", "audio"}),
                    limits=ModelAdapterLimits(
                        max_input_bytes=1024,
                        max_input_parts=4,
                        max_output_bytes=16,
                        max_output_audio_samples=8,
                        max_output_audio_duration_ms=100,
                    ),
                    output_formats=frozenset({"audio/pcm-f32le"}),
                ),
            ),
        ),
        materials=(ModelMaterialIdentity("weights", "r1", "a" * 64),),
        contract_version="v1",
    )


def test_generation_facade_applies_host_limits_while_staging_audio_output() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor = ModelAdapterDescriptor(
        identity=ModelAdapterIdentity("adapter", "profile", "model", "r1", "runtime"),
        profile=ModelCapabilityProfile(
            permitted_uses=frozenset({"workflow"}),
            variants=(ModelCapabilityVariant(
                operation="generation",
                input_modalities=frozenset({"text"}),
                output_mode="audio",
                output_modalities=frozenset({"audio"}),
                limits=ModelAdapterLimits(max_input_bytes=1024, max_input_parts=2),
                output_formats=frozenset({"audio/pcm-f32le"}),
            ),),
        ),
        materials=(),
        contract_version="v1",
    )
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)

    class Adapter:
        def generate(self, request, *, context):
            handle = context.output_publisher.stage(
                modality="audio", media_type="audio/pcm-f32le", content=b"1234",
                sample_count=2, duration_ms=50,
            )
            return ModelGenerationResult(
                identity=descriptor.identity, media_outputs=(handle,)
            )

    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="say"),),
        output_mode="audio",
    )
    limits = ModelAdapterLimits(
        max_output_bytes=4,
        max_output_audio_samples=2,
        max_output_audio_duration_ms=50,
        max_result_bytes=128,
    )
    facade = ModelAdapterExecutionFacade(output_handles=service)

    result = asyncio.run(facade.execute_generation(
        ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()), request,
        issuer_id="host-a", invocation_id="host-limited-audio",
        now=now, cancellation=_Cancellation(), effective_limits=limits,
    ))

    assert service.resolve_published(
        result.media_outputs[0], invocation_id="host-limited-audio"
    ) == b"1234"

    with pytest.raises(ModelAdapterExecutionError, match="invocation failed"):
        asyncio.run(facade.execute_generation(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()), request,
            issuer_id="host-a", invocation_id="host-limited-audio-rejected",
            now=now, cancellation=_Cancellation(),
            effective_limits=ModelAdapterLimits(
                max_output_bytes=4,
                max_output_audio_samples=1,
                max_output_audio_duration_ms=50,
                max_result_bytes=128,
            ),
        ))
    assert service._records == {}


def test_audio_outputs_are_bounded_and_published_atomically() -> None:
    assert dar.ModelOutputHandleService is ModelOutputHandleService
    assert dar.ModelMediaOutputHandle is ModelMediaOutputHandle
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor = _audio_output_descriptor()
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)
    publisher = service.create_publisher(
        descriptor=descriptor, operation="generation", input_modalities={"text"},
        output_mode="audio", invocation_id="i1", now=now,
    )
    first = publisher.stage(
        modality="audio", media_type="audio/pcm-f32le", content=b"123456",
        sample_count=4, duration_ms=50,
    )
    second = publisher.stage(
        modality="audio", media_type="audio/pcm-f32le", content=b"abcdef",
        sample_count=4, duration_ms=50,
    )

    published = publisher.publish((first, second))

    assert published == (first, second)
    assert service.resolve_published(first, invocation_id="i1") == b"123456"


@pytest.mark.parametrize(
    ("modality", "media_type", "limits", "metrics", "overflow"),
    [
        ("image", "image/png", {"max_image_pixels": 4}, {"pixel_count": 4}, {"pixel_count": 5}),
        ("video", "video/mp4", {"max_video_duration_ms": 100, "max_video_frames": 4}, {"duration_ms": 100, "frame_count": 4}, {"duration_ms": 101, "frame_count": 4}),
    ],
)
def test_image_and_video_outputs_require_declared_metadata_bounds(
    modality, media_type, limits, metrics, overflow
) -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor = ModelAdapterDescriptor(
        identity=ModelAdapterIdentity("a", "p", "m", "r1", "rt"),
        profile=ModelCapabilityProfile(
            permitted_uses=frozenset({"workflow"}),
            variants=(ModelCapabilityVariant(
                operation="generation", input_modalities=frozenset({"text"}),
                output_mode=modality, output_modalities=frozenset({modality}),
                limits=ModelAdapterLimits(max_input_bytes=16, max_input_parts=2, max_output_bytes=8, **limits),
                output_formats=frozenset({media_type}),
            ),),
        ), materials=(), contract_version="v1",
    )
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=16)
    publisher = service.create_publisher(
        descriptor=descriptor, operation="generation", input_modalities={"text"},
        output_mode=modality, invocation_id="media", now=now,
    )
    handle = publisher.stage(
        modality=modality, media_type=media_type, content=b"bytes", **metrics,
    )
    assert publisher.publish((handle,)) == (handle,)
    assert service.resolve_published(handle, invocation_id="media") == b"bytes"

    other = service.create_publisher(
        descriptor=descriptor, operation="generation", input_modalities={"text"},
        output_mode=modality, invocation_id="overflow", now=now,
    )
    with pytest.raises(ValueError, match="limits"):
        other.stage(modality=modality, media_type=media_type, content=b"bytes", **overflow)


@pytest.mark.parametrize(
    "change",
    ["modality", "format", "bytes", "samples", "duration", "incomplete", "forged"],
)
def test_audio_output_stage_or_publish_rejects_invalid_declarations(change: str) -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    descriptor = _audio_output_descriptor()
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)
    publisher = service.create_publisher(
        descriptor=descriptor, operation="generation", input_modalities={"text"},
        output_mode="audio", invocation_id="i1", now=now,
    )
    args: dict[str, object] = {
        "modality": "audio", "media_type": "audio/pcm-f32le", "content": b"1234",
        "sample_count": 4, "duration_ms": 50,
    }
    if change == "modality":
        args["modality"] = "image"
    elif change == "format":
        args["media_type"] = "audio/wav"
    elif change == "bytes":
        args["content"] = b"x" * 17
    elif change == "samples":
        args["sample_count"] = 9
    elif change == "duration":
        args["duration_ms"] = 101

    if change in {"modality", "format", "bytes", "samples", "duration"}:
        with pytest.raises(ValueError):
            publisher.stage(**args)
        return

    handle = publisher.stage(**args)
    candidate = (
        ModelMediaOutputHandle(
            reference_id="forged", modality="audio", media_type="audio/pcm-f32le",
            size_bytes=4, digest=sha256(b"xxxx").hexdigest(),
        ) if change == "forged" else handle
    )
    outputs = () if change == "incomplete" else (candidate,)
    with pytest.raises(ValueError):
        publisher.publish(outputs)
    assert publisher.staged_count == 1


def test_unpublished_audio_outputs_are_discarded() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)
    publisher = service.create_publisher(
        descriptor=_audio_output_descriptor(), operation="generation",
        input_modalities={"text"}, output_mode="audio", invocation_id="i1", now=now,
    )
    publisher.stage(
        modality="audio", media_type="audio/pcm-f32le", content=b"1234",
        sample_count=4, duration_ms=50,
    )
    publisher.discard()
    assert publisher.staged_count == 0


def _text_generation_descriptor() -> ModelAdapterDescriptor:
    return ModelAdapterDescriptor(
        identity=ModelAdapterIdentity("adapter", "profile", "model", "r1", "runtime"),
        profile=ModelCapabilityProfile(
            permitted_uses=frozenset({"workflow"}),
            variants=(
                ModelCapabilityVariant(
                    operation="generation", input_modalities=frozenset({"text"}),
                    output_mode="text", output_modalities=frozenset({"text"}),
                    limits=ModelAdapterLimits(
                        max_input_bytes=128, max_input_parts=4, max_output_bytes=64,
                        max_result_bytes=128,
                    ), execution_modes=frozenset({"sync", "async"}),
                    output_formats=frozenset({"text/plain"}),
                ),
            ),
        ), materials=(), contract_version="v1",
    )


class _Cancellation:
    def __init__(self) -> None:
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True

    def raise_if_cancelled(self) -> None:
        if self.cancelled:
            raise RuntimeError("secret cancellation detail")


def test_generation_facade_prevents_unsupported_dispatch_and_redacts_errors() -> None:
    descriptor = _text_generation_descriptor()
    calls: list[object] = []

    class Adapter:
        def generate(self, request, *, context):
            calls.append(request)
            raise ModelAdapterExecutionError("provider secret payload")

    binding = ModelAdapterBinding(descriptor=descriptor, adapter=Adapter())
    facade = ModelAdapterExecutionFacade()
    unsupported = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="hello"),),
        output_mode="audio",
    )
    with pytest.raises(ModelAdapterExecutionError, match="capability"):
        asyncio.run(
            facade.execute_generation(
                binding, unsupported, issuer_id="host-a", invocation_id="i1",
                now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=_Cancellation(),
            )
        )
    assert calls == []

    valid = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="hello"),),
        output_mode="text",
    )
    with pytest.raises(ModelAdapterExecutionError, match="invocation failed") as error:
        asyncio.run(
            facade.execute_generation(
                binding, valid, issuer_id="host-a", invocation_id="i1",
                now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=_Cancellation(),
            )
        )
    assert "provider secret payload" not in str(error.value)
    assert calls == [valid]


def test_generation_facade_suppresses_cancelled_or_expired_results() -> None:
    descriptor = _text_generation_descriptor()
    cancellation = _Cancellation()

    class Adapter:
        def generate(self, request, *, context):
            cancellation.cancel()
            return ModelGenerationResult(identity=descriptor.identity, text="late")

    facade = ModelAdapterExecutionFacade()
    binding = ModelAdapterBinding(descriptor=descriptor, adapter=Adapter())
    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="hello"),),
        output_mode="text",
    )
    with pytest.raises(ModelAdapterExecutionError, match="cancelled"):
        asyncio.run(
            facade.execute_generation(
                binding, request, issuer_id="host-a", invocation_id="i1",
                now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=cancellation,
            )
        )

    class LateAdapter:
        def generate(self, request, *, context):
            return ModelGenerationResult(identity=descriptor.identity, text="late")

    with pytest.raises(ModelAdapterExecutionError, match="deadline"):
        asyncio.run(
            ModelAdapterExecutionFacade().execute_generation(
                ModelAdapterBinding(descriptor=descriptor, adapter=LateAdapter()),
                request, issuer_id="host-a", invocation_id="i2",
                now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=_Cancellation(),
                deadline_monotonic=0.0,
            )
        )


@pytest.mark.parametrize("return_awaitable", [False, True])
def test_generation_facade_classifies_cooperative_cancellation_inside_adapter(
    return_awaitable: bool,
) -> None:
    descriptor = _text_generation_descriptor()
    cancellation = _Cancellation()

    class Adapter:
        def generate(self, request, *, context):
            def cancel_and_raise():
                cancellation.cancel()
                context.raise_if_cancelled()

            if return_awaitable:
                async def invoke():
                    cancel_and_raise()

                return invoke()
            cancel_and_raise()

    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="hello"),),
        output_mode="text",
    )
    with pytest.raises(ModelAdapterExecutionError, match="cancelled"):
        asyncio.run(
            ModelAdapterExecutionFacade().execute_generation(
                ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()),
                request,
                issuer_id="host-a",
                invocation_id="cooperative-cancel",
                now=datetime(2026, 12, 1, tzinfo=UTC),
                cancellation=cancellation,
            )
        )


@pytest.mark.parametrize("reason", ["deadline", "cancelled"])
def test_generation_facade_rejects_expired_or_cancelled_before_dispatch(reason: str) -> None:
    descriptor = _text_generation_descriptor()
    calls = []
    cancellation = _Cancellation()
    if reason == "cancelled":
        cancellation.cancel()

    class Adapter:
        def generate(self, request, *, context):
            calls.append(request)
            return ModelGenerationResult(identity=descriptor.identity, text="late")

    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="hello"),),
        output_mode="text",
    )
    with pytest.raises(ModelAdapterExecutionError, match=reason):
        asyncio.run(ModelAdapterExecutionFacade().execute_generation(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()), request,
            issuer_id="host-a", invocation_id="preflight", now=datetime(2026, 12, 1, tzinfo=UTC),
            cancellation=cancellation,
            deadline_monotonic=0.0 if reason == "deadline" else None,
        ))
    assert calls == []


def test_generation_facade_rejects_known_execution_mode_mismatch_before_dispatch() -> None:
    identity = ModelAdapterIdentity("a", "p", "m", "r1", "rt")
    descriptor = ModelAdapterDescriptor(
        identity=identity,
        profile=ModelCapabilityProfile(
            permitted_uses=frozenset({"workflow"}),
            variants=(ModelCapabilityVariant(
                operation="generation", input_modalities=frozenset({"text"}),
                output_mode="text", output_modalities=frozenset({"text"}),
                limits=ModelAdapterLimits(max_input_bytes=32, max_input_parts=2, max_output_bytes=32),
                execution_modes=frozenset({"async"}), output_formats=frozenset({"text/plain"}),
            ),),
        ), materials=(), contract_version="v1",
    )
    calls = []

    class Adapter:
        def generate(self, request, *, context):
            calls.append(request)
            return ModelGenerationResult(identity=identity, text="x")

    request = ModelGenerationRequest(
        identity=identity, input_parts=(ModelInputPart("p", "text", text="x"),), output_mode="text",
    )
    with pytest.raises(ModelAdapterExecutionError, match="execution mode"):
        asyncio.run(ModelAdapterExecutionFacade().execute_generation(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()), request,
            issuer_id="host-a", invocation_id="mode", now=datetime(2026, 12, 1, tzinfo=UTC),
            cancellation=_Cancellation(),
        ))
    assert calls == []


def test_generation_facade_counts_immutable_parameters_in_input_limit() -> None:
    descriptor = _text_generation_descriptor()
    calls = []

    class Adapter:
        def generate(self, request, *, context):
            calls.append(request)
            return ModelGenerationResult(identity=descriptor.identity, text="ok")

    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart("p", "text", text="hi"),),
        output_mode="text", parameters={"metadata": "x" * 256},
    )
    with pytest.raises(ModelAdapterExecutionError, match="input byte limit"):
        asyncio.run(ModelAdapterExecutionFacade().execute_generation(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()), request,
            issuer_id="host-a", invocation_id="oversized", now=datetime(2026, 12, 1, tzinfo=UTC),
            cancellation=_Cancellation(),
        ))
    assert calls == []


def test_generation_facade_admits_exact_total_input_limit_and_rejects_one_byte_over() -> None:
    descriptor, _ = _descriptor()
    descriptor = replace(
        descriptor,
        profile=replace(
            descriptor.profile,
            variants=(replace(
                descriptor.profile.variants[0],
                input_modalities=frozenset({"text"}),
            ),),
        ),
    )
    calls = []

    class Adapter:
        def generate(self, request, *, context):
            calls.append(request)
            return ModelGenerationResult(identity=descriptor.identity, text="ok")

    text = "x" * 10
    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart("p", "text", text=text),),
        output_mode="text",
    )
    # DAR counts text, output mode, output format, and canonical parameters.
    exact_limit = len(text.encode("utf-8")) + len(b"text") + len(b"{}")
    binding = ModelAdapterBinding(descriptor=descriptor, adapter=Adapter())
    facade = ModelAdapterExecutionFacade()

    result = asyncio.run(facade.execute_generation(
        binding, request,
        issuer_id="host-a", invocation_id="exact-input-limit",
        now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=_Cancellation(),
        effective_limits=ModelAdapterLimits(
            max_input_bytes=exact_limit, max_input_parts=4,
        ),
    ))
    assert result.text == "ok"
    assert len(calls) == 1

    with pytest.raises(ModelAdapterExecutionError, match="input byte limit"):
        asyncio.run(facade.execute_generation(
            binding, request,
            issuer_id="host-a", invocation_id="one-byte-over-input-limit",
            now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=_Cancellation(),
            effective_limits=ModelAdapterLimits(
                max_input_bytes=exact_limit - 1, max_input_parts=4,
            ),
        ))
    assert len(calls) == 1


@pytest.mark.parametrize("limit_name", ["max_output_bytes", "max_result_bytes"])
def test_generation_facade_admits_exact_text_output_limit_and_rejects_one_byte_over(
    limit_name: str,
) -> None:
    descriptor, _ = _descriptor()
    descriptor = replace(
        descriptor,
        profile=replace(
            descriptor.profile,
            variants=(replace(
                descriptor.profile.variants[0],
                input_modalities=frozenset({"text"}),
            ),),
        ),
    )
    output = "ok"
    calls = []

    class Adapter:
        def generate(self, request, *, context):
            calls.append(request)
            return ModelGenerationResult(identity=descriptor.identity, text=output)

    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart("p", "text", text="input"),),
        output_mode="text",
    )
    binding = ModelAdapterBinding(descriptor=descriptor, adapter=Adapter())
    facade = ModelAdapterExecutionFacade()

    result = asyncio.run(facade.execute_generation(
        binding, request,
        issuer_id="host-a", invocation_id=f"exact-{limit_name}",
        now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=_Cancellation(),
        effective_limits=ModelAdapterLimits(**{limit_name: len(output.encode("utf-8"))}),
    ))
    assert result.text == output
    assert len(calls) == 1

    output = "ok!"
    with pytest.raises(ModelAdapterExecutionError, match="declared limits"):
        asyncio.run(facade.execute_generation(
            binding, request,
            issuer_id="host-a", invocation_id=f"over-{limit_name}",
            now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=_Cancellation(),
            effective_limits=ModelAdapterLimits(
                **{limit_name: len("ok".encode("utf-8"))},
            ),
        ))
    assert len(calls) == 2


def test_generation_facade_publishes_only_validated_audio_results() -> None:
    descriptor = _audio_output_descriptor()
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)

    class Adapter:
        def generate(self, request, *, context):
            handle = context.output_publisher.stage(
                modality="audio", media_type="audio/pcm-f32le", content=b"1234",
                sample_count=4, duration_ms=50,
            )
            return ModelGenerationResult(
                identity=descriptor.identity, media_outputs=(handle,)
            )

    result = asyncio.run(
        ModelAdapterExecutionFacade(output_handles=service).execute_generation(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()),
            ModelGenerationRequest(
                identity=descriptor.identity,
                input_parts=(ModelInputPart(part_id="p", kind="text", text="say"),),
                output_mode="audio",
            ),
            issuer_id="host-a", invocation_id="audio-invocation",
            now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=_Cancellation(),
        )
    )

    assert service.resolve_published(
        result.media_outputs[0], invocation_id="audio-invocation"
    ) == b"1234"


def test_generation_facade_discards_staged_audio_after_cancellation() -> None:
    descriptor = _audio_output_descriptor()
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)
    cancellation = _Cancellation()
    staged = []

    class Adapter:
        def generate(self, request, *, context):
            staged.append(
                context.output_publisher.stage(
                    modality="audio", media_type="audio/pcm-f32le", content=b"1234",
                    sample_count=4, duration_ms=50,
                )
            )
            cancellation.cancel()
            return ModelGenerationResult(
                identity=descriptor.identity, media_outputs=tuple(staged)
            )

    with pytest.raises(ModelAdapterExecutionError, match="cancelled"):
        asyncio.run(
            ModelAdapterExecutionFacade(output_handles=service).execute_generation(
                ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()),
                ModelGenerationRequest(
                    identity=descriptor.identity,
                    input_parts=(ModelInputPart(part_id="p", kind="text", text="say"),),
                    output_mode="audio",
                ),
                issuer_id="host-a", invocation_id="cancelled-audio",
                now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=cancellation,
            )
        )
    with pytest.raises(ValueError, match="unavailable"):
        service.resolve_published(staged[0], invocation_id="cancelled-audio")


def test_generation_facade_keeps_atomic_publication_when_cancelled_after_commit(
    monkeypatch,
) -> None:
    descriptor = _audio_output_descriptor()
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)
    cancellation = _Cancellation()
    publish = ModelOutputHandleService._publish

    def publish_then_cancel(service, publisher, handles):
        result = publish(service, publisher, handles)
        cancellation.cancel()
        return result

    monkeypatch.setattr(ModelOutputHandleService, "_publish", publish_then_cancel)

    class Adapter:
        def generate(self, request, *, context):
            handle = context.output_publisher.stage(
                modality="audio", media_type="audio/pcm-f32le", content=b"1234",
                sample_count=4, duration_ms=50,
            )
            return ModelGenerationResult(
                identity=descriptor.identity, media_outputs=(handle,)
            )

    result = asyncio.run(
        ModelAdapterExecutionFacade(output_handles=service).execute_generation(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()),
            ModelGenerationRequest(
                identity=descriptor.identity,
                input_parts=(ModelInputPart(part_id="p", kind="text", text="say"),),
                output_mode="audio",
            ),
            issuer_id="host-a", invocation_id="committed-audio",
            now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=cancellation,
        )
    )

    assert cancellation.cancelled
    assert service.resolve_published(
        result.media_outputs[0], invocation_id="committed-audio"
    ) == b"1234"


def test_generation_facade_commit_wins_cancellation_after_final_check(
    monkeypatch,
) -> None:
    descriptor = _audio_output_descriptor()
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)
    cancellation = _Cancellation()
    publish = ModelOutputHandleService._publish

    def cancel_then_publish(service, publisher, handles):
        cancellation.cancel()
        return publish(service, publisher, handles)

    monkeypatch.setattr(ModelOutputHandleService, "_publish", cancel_then_publish)

    class Adapter:
        def generate(self, request, *, context):
            handle = context.output_publisher.stage(
                modality="audio", media_type="audio/pcm-f32le", content=b"1234",
                sample_count=4, duration_ms=50,
            )
            return ModelGenerationResult(
                identity=descriptor.identity, media_outputs=(handle,)
            )

    result = asyncio.run(
        ModelAdapterExecutionFacade(output_handles=service).execute_generation(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()),
            ModelGenerationRequest(
                identity=descriptor.identity,
                input_parts=(ModelInputPart(part_id="p", kind="text", text="say"),),
                output_mode="audio",
            ),
            issuer_id="host-a", invocation_id="commit-race-audio",
            now=datetime(2026, 12, 1, tzinfo=UTC), cancellation=cancellation,
        )
    )

    assert cancellation.cancelled
    assert service.resolve_published(
        result.media_outputs[0], invocation_id="commit-race-audio"
    ) == b"1234"


def test_generation_facade_redacts_cleanup_failures(monkeypatch) -> None:
    descriptor = _audio_output_descriptor()
    service = ModelOutputHandleService(owner="host-a", max_staged_bytes=32)

    class Adapter:
        def generate(self, request, *, context):
            context.output_publisher.stage(
                modality="audio", media_type="audio/pcm-f32le", content=b"1234",
                sample_count=4, duration_ms=50,
            )
            raise RuntimeError("provider private detail")

    def fail_cleanup(_service, _publisher):
        raise RuntimeError("private cleanup failure")

    monkeypatch.setattr(ModelOutputHandleService, "_discard", fail_cleanup)
    request = ModelGenerationRequest(
        identity=descriptor.identity,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="say"),),
        output_mode="audio",
    )
    with pytest.raises(ModelAdapterExecutionError, match="cleanup failed") as error:
        asyncio.run(ModelAdapterExecutionFacade(output_handles=service).execute_generation(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()), request,
            issuer_id="host-a", invocation_id="cleanup", now=datetime(2026, 12, 1, tzinfo=UTC),
            cancellation=_Cancellation(),
        ))
    assert "private" not in str(error.value)


def test_decision_facade_validates_before_routing_and_redacts_failures() -> None:
    identity = ModelAdapterIdentity("a", "p", "m", "r1", "rt")
    descriptor = ModelAdapterDescriptor(
        identity=identity,
        profile=ModelCapabilityProfile(
            permitted_uses=frozenset({"workflow"}),
            variants=(ModelCapabilityVariant(
                operation="decision", input_modalities=frozenset({"text"}),
                output_mode="decision", output_modalities=frozenset({"json"}),
                limits=ModelAdapterLimits(max_input_bytes=100, max_input_parts=2, max_result_bytes=100, max_decision_questions=2, max_options_per_question=2),
                answer_kinds=frozenset({"choice"}),
            ),),
        ), materials=(), contract_version="v1",
    )
    request = ModelDecisionRequest(
        identity=identity,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="choose"),),
        questions=(ModelDecisionQuestion("q", "Pick", (("yes", "Yes"),), frozenset({"choice"})),),
        mode="decision",
    )
    calls = []

    class Adapter:
        def decide(self, request, *, context):
            calls.append(request)
            return ModelDecisionResult(
                identity=identity, question_ids=("q",),
                answers=(ModelChoiceAnswer("q", "undeclared"),),
            )

    with pytest.raises(ModelAdapterExecutionError, match="contract"):
        asyncio.run(ModelAdapterExecutionFacade().execute_decision(
            ModelAdapterBinding(descriptor=descriptor, adapter=Adapter()), request,
            issuer_id="host-a", invocation_id="d1", now=datetime(2026, 12, 1, tzinfo=UTC),
            cancellation=_Cancellation(),
        ))
    assert calls == [request]
