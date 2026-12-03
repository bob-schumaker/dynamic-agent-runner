from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
import asyncio
import inspect
import re

import pytest
import dynamic_agent_runner as dar

from dynamic_agent_runner import (
    ModelAdapterDescriptor as PublicModelAdapterDescriptor,
    ModelAdapterIdentity as PublicModelAdapterIdentity,
    ModelCapabilityProfile as PublicModelCapabilityProfile,
    ModelCapabilityVariant as PublicModelCapabilityVariant,
    ModelMaterialIdentity as PublicModelMaterialIdentity,
    validate_model_capability_request as public_validate_model_capability_request,
)
from dynamic_agent_runner.model_adapter_contracts import (
    ModelAdapterContractError,
    ModelAdapterDescriptor,
    ModelAdapterIdentity,
    ModelAdapterLimits,
    ModelCapabilityProfile,
    ModelCapabilityVariant,
    ModelMaterialIdentity,
    ModelInputPart,
    ModelMediaInputReference,
    ModelGenerationRequest,
    ModelGenerationResult,
    ModelGenerationAdapterProtocol,
    ModelDecisionRequest,
    ModelDecisionQuestion,
    ModelChoiceAnswer,
    ModelDecisionResult,
    ModelDecisionAdapterProtocol,
    validate_model_adapter_result_identity,
    validate_model_decision_result,
    validate_model_capability_request,
    ModelTextSpanEvidence,
    ModelImageRegionEvidence,
    ModelAudioIntervalEvidence,
    ModelNumericEstimateAnswer,
    ModelOptionSelectionAnswer,
    ModelDecisionMeasure,
    ModelScoreVectorAnswer,
    ModelOptionScore,
    ModelSpatialAnswer,
    ModelNumericInterval,
    ModelTextExtractionAnswer,
    ModelDateExtractionAnswer,
    ModelOrdinalRatingAnswer,
    ModelProbabilityAnswer,
    ModelSpatialRegion,
    ModelVideoRegionEvidence,
    ModelAbstentionAnswer,
)


def identity(**overrides: str) -> ModelAdapterIdentity:
    values = {
        "adapter_id": "test.adapter",
        "profile_id": "test.profile",
        "model_id": "test.model",
        "model_revision": "revision-1",
        "runtime_id": "test.runtime",
    }
    values.update(overrides)
    return ModelAdapterIdentity(**values)


def material(**overrides: str) -> ModelMaterialIdentity:
    values = {
        "role": "weights",
        "revision": "revision-1",
        "digest": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    }
    values.update(overrides)
    return ModelMaterialIdentity(**values)


def limits(**overrides: int) -> ModelAdapterLimits:
    values = {
        "max_input_bytes": 4096,
        "max_input_tokens": 1024,
        "max_input_parts": 8,
        "max_output_bytes": 8192,
    }
    values.update(overrides)
    return ModelAdapterLimits(**values)


def variant(**overrides: object) -> ModelCapabilityVariant:
    values: dict[str, object] = {
        "operation": "generation",
        "input_modalities": frozenset({"text"}),
        "output_mode": "text",
        "output_modalities": frozenset({"text"}),
        "limits": limits(),
        "output_formats": frozenset({"text/plain"}),
        "response_formats": frozenset(),
        "capabilities": frozenset(),
        "execution_modes": frozenset({"sync"}),
        "answer_kinds": frozenset(),
    }
    values.update(overrides)
    return ModelCapabilityVariant(**values)  # type: ignore[arg-type]


def descriptor(
    *,
    adapter_identity: ModelAdapterIdentity | None = None,
    materials: tuple[ModelMaterialIdentity, ...] | None = None,
    variants: tuple[ModelCapabilityVariant, ...] | None = None,
    permitted_uses: frozenset[str] = frozenset({"workflow"}),
    contract_version: str = "dar.model-adapter.v1",
) -> ModelAdapterDescriptor:
    profile = ModelCapabilityProfile(
        permitted_uses=permitted_uses,
        variants=variants or (variant(),),
    )
    return ModelAdapterDescriptor(
        identity=adapter_identity or identity(),
        profile=profile,
        materials=materials or (material(),),
        contract_version=contract_version,
    )


def test_adapter_identity_and_material_identity_are_immutable() -> None:
    adapter_identity = identity()
    material_identity = material()

    assert adapter_identity.model_revision == "revision-1"
    assert material_identity.role == "weights"
    with pytest.raises(FrozenInstanceError):
        adapter_identity.model_revision = "changed"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        material_identity.digest = "sha256:changed"  # type: ignore[misc]


def test_public_contract_types_are_exported_from_package_root() -> None:
    from dynamic_agent_runner.model_adapter_contracts import (
        ModelAdapterDescriptor,
        ModelAdapterIdentity,
        ModelCapabilityProfile,
        ModelCapabilityVariant,
        ModelMaterialIdentity,
        validate_model_capability_request,
    )

    assert PublicModelAdapterDescriptor is ModelAdapterDescriptor
    assert PublicModelAdapterIdentity is ModelAdapterIdentity
    assert PublicModelCapabilityProfile is ModelCapabilityProfile
    assert PublicModelCapabilityVariant is ModelCapabilityVariant
    assert PublicModelMaterialIdentity is ModelMaterialIdentity
    assert public_validate_model_capability_request is validate_model_capability_request
    for public_name in (
        "ModelAdapterContractError", "ModelAdapterLimits", "ModelExecutionMode",
        "ModelModality", "ModelOperation", "ModelInputPart",
        "ModelMediaInputReference", "ModelGenerationAdapterProtocol",
        "ModelGenerationRequest", "ModelGenerationResult",
        "ModelDecisionAdapterProtocol", "ModelDecisionRequest",
        "ModelDecisionQuestion", "ModelDecisionAnswer", "ModelChoiceAnswer",
        "ModelScoreVectorAnswer", "ModelAbstentionAnswer", "ModelOptionScore",
        "ModelDecisionResult", "validate_model_adapter_result_identity",
        "validate_model_decision_result",
    ):
        assert public_name in dar.__all__


@pytest.mark.parametrize(
    "kwargs",
    [
        {"adapter_id": ""},
        {"profile_id": ""},
        {"model_id": ""},
        {"model_revision": ""},
        {"runtime_id": ""},
    ],
)
def test_adapter_identity_rejects_missing_identity_fields(
    kwargs: dict[str, str],
) -> None:
    with pytest.raises((ModelAdapterContractError, ValueError)):
        identity(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [{"role": ""}, {"revision": ""}, {"digest": ""}],
)
def test_material_identity_rejects_missing_fields(kwargs: dict[str, str]) -> None:
    with pytest.raises((ModelAdapterContractError, ValueError)):
        material(**kwargs)


def test_capability_variants_preserve_exact_operation_input_output_relation() -> None:
    text_to_text = variant()
    image_to_text = variant(
        input_modalities=frozenset({"text", "image"}),
    )
    descriptor_value = descriptor(variants=(text_to_text, image_to_text))

    assert validate_model_capability_request(
        descriptor_value,
        operation="generation",
        input_modalities=frozenset({"text"}),
        output_mode="text",
    ) == text_to_text
    assert validate_model_capability_request(
        descriptor_value,
        operation="generation",
        input_modalities=frozenset({"text", "image"}),
        output_mode="text",
    ) == image_to_text
    with pytest.raises(ModelAdapterContractError):
        validate_model_capability_request(
            descriptor_value,
            operation="generation",
            input_modalities=frozenset({"text", "image", "audio"}),
            output_mode="text",
        )
    with pytest.raises(ModelAdapterContractError):
        validate_model_capability_request(
            descriptor_value,
            operation="generation",
            input_modalities=frozenset({"text"}),
            output_mode="audio",
        )
    with pytest.raises(ModelAdapterContractError):
        validate_model_capability_request(
            descriptor_value,
            operation="decision",
            input_modalities=frozenset({"text"}),
            output_mode="text",
        )


def test_descriptor_digest_is_stable_canonical_and_sha256() -> None:
    first = descriptor()
    second = descriptor()

    assert first.descriptor_digest == second.descriptor_digest
    assert re.fullmatch(r"[0-9a-f]{64}", first.descriptor_digest)
    with pytest.raises(FrozenInstanceError):
        first.descriptor_digest = "0" * 64  # type: ignore[misc]


def test_descriptor_digest_is_independent_of_variant_and_material_order() -> None:
    variants = (
        variant(),
        variant(input_modalities=frozenset({"text", "image"})),
    )
    materials = (
        material(),
        material(
            role="processor",
            revision="revision-2",
            digest="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        ),
    )

    first = descriptor(variants=variants, materials=materials)
    second = descriptor(variants=variants[::-1], materials=materials[::-1])

    assert first.descriptor_digest == second.descriptor_digest


def test_descriptor_digest_changes_when_each_identity_field_changes() -> None:
    base = descriptor().descriptor_digest
    identity_fields = {
        "adapter_id": "other.adapter",
        "profile_id": "other.profile",
        "model_id": "other.model",
        "model_revision": "revision-2",
        "runtime_id": "other.runtime",
    }

    for field, value in identity_fields.items():
        assert descriptor(
            adapter_identity=identity(**{field: value})
        ).descriptor_digest != base


def test_descriptor_digest_changes_when_each_material_field_changes() -> None:
    base = descriptor().descriptor_digest
    material_fields = {
        "role": "processor",
        "revision": "revision-2",
        "digest": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    }

    for field, value in material_fields.items():
        assert descriptor(
            materials=(material(**{field: value}),)
        ).descriptor_digest != base


def test_descriptor_digest_changes_when_each_variant_field_changes() -> None:
    base = descriptor().descriptor_digest
    changed_variants = (
        variant(operation="decision", answer_kinds=frozenset({"choice"})),
        variant(input_modalities=frozenset({"text", "image"})),
        variant(output_mode="audio"),
        variant(output_modalities=frozenset({"audio"})),
        variant(output_formats=frozenset({"audio/pcm-f32le"})),
        variant(response_formats=frozenset({"json"})),
        variant(capabilities=frozenset({"tool_calls"})),
        variant(execution_modes=frozenset({"async"})),
        variant(limits=limits(max_input_bytes=2048)),
    )

    for changed_variant in changed_variants:
        assert descriptor(variants=(changed_variant,)).descriptor_digest != base

    decision_choice = variant(
        operation="decision", answer_kinds=frozenset({"choice"})
    )
    decision_numeric = variant(
        operation="decision", answer_kinds=frozenset({"numeric_estimate"})
    )
    assert descriptor(variants=(decision_choice,)).descriptor_digest != descriptor(
        variants=(decision_numeric,)
    ).descriptor_digest


def test_descriptor_digest_changes_when_each_declared_limit_changes() -> None:
    original_limits = dict.fromkeys(ModelAdapterLimits.__dataclass_fields__, 1)
    base = descriptor(
        variants=(variant(limits=limits(**original_limits)),)
    ).descriptor_digest

    for name in ModelAdapterLimits.__dataclass_fields__:
        changed_limits = dict(original_limits)
        changed_limits[name] = 2
        assert descriptor(
            variants=(variant(limits=limits(**changed_limits)),)
        ).descriptor_digest != base, name


def test_descriptor_digest_changes_when_permitted_uses_or_contract_version_changes() -> None:
    base = descriptor().descriptor_digest

    assert descriptor(permitted_uses=frozenset({"workflow", "evaluation"})).descriptor_digest != base
    assert descriptor(contract_version="dar.model-adapter.v2").descriptor_digest != base


@pytest.mark.parametrize(
    "kwargs",
    [
        {"input_modalities": frozenset()},
        {"output_modalities": frozenset()},
        {"output_mode": ""},
    ],
)
def test_capability_variant_rejects_empty_or_invalid_fields(
    kwargs: dict[str, object],
) -> None:
    with pytest.raises((ModelAdapterContractError, ValueError)):
        variant(**kwargs)


def test_capability_profile_rejects_duplicate_variant_relation() -> None:
    with pytest.raises(ModelAdapterContractError):
        descriptor(variants=(variant(), variant()))


def test_limits_reject_negative_bounds() -> None:
    with pytest.raises((ModelAdapterContractError, ValueError)):
        limits(max_input_bytes=-1)


def test_input_parts_are_ordered_unique_and_media_references_opaque() -> None:
    media = ModelMediaInputReference(
        reference_id="media-ref-1", modality="image", media_type="image/png",
        size_bytes=32, digest="b" * 64,
    )
    parts = (
        ModelInputPart(part_id="prompt", kind="text", text="describe"),
        ModelInputPart(part_id="image-1", kind="media", media=media),
    )
    request = ModelGenerationRequest(identity=identity(), input_parts=parts, output_mode="text")

    assert request.input_parts == parts
    assert request.input_parts[1].media is media
    assert not hasattr(media, "data")
    assert not hasattr(media, "path")
    with pytest.raises(ModelAdapterContractError):
        ModelGenerationRequest(identity=identity(), input_parts=(parts[0], parts[0]), output_mode="text")


def test_multimodal_decision_values_validate_measure_bounds_and_evidence() -> None:
    text = ModelInputPart(part_id="state", kind="text", text="A green truck")
    image = ModelInputPart(
        part_id="image", kind="media",
        media=ModelMediaInputReference(
            reference_id="image-ref", modality="image", media_type="image/png",
            size_bytes=4, digest="a" * 64,
        ),
    )
    assert ModelTextSpanEvidence(part_id="state", start=2, end=7).validate((text,))
    assert ModelImageRegionEvidence(part_id="image", x=0.1, y=0.2, width=0.5, height=0.4).validate((image,))
    assert ModelDecisionMeasure(kind="probability", value=0.8).value == 0.8
    answer = ModelNumericEstimateAnswer(
        question_id="q", value=3.0, unit="items", parse_state="parsed",
        evidence=(ModelTextSpanEvidence(part_id="state", start=2, end=7),),
    )
    assert answer.value == 3.0
    assert ModelOptionSelectionAnswer(question_id="q", option_ids=("a", "b")).option_ids == ("a", "b")
    with pytest.raises(ModelAdapterContractError):
        ModelDecisionMeasure(kind="probability", value=1.1)
    with pytest.raises(ModelAdapterContractError):
        ModelTextSpanEvidence(part_id="state", start=0, end=99).validate((text,))
    with pytest.raises(ModelAdapterContractError):
        ModelAudioIntervalEvidence(part_id="image", start_ms=1, end_ms=2).validate((image,))
    json_part = ModelInputPart("json", "json", json_value={"n": 1}, rendered_text='{"n":1}')
    with pytest.raises(ModelAdapterContractError):
        ModelTextSpanEvidence("json", 1, 2, "/n~2").validate((json_part,))
    assert ModelNumericInterval("inclusive_bounds", 1, 2).kind == "inclusive_bounds"
    assert ModelDateExtractionAnswer("q", None, parse_state="missing").value is None
    assert ModelDateExtractionAnswer("q", None, parse_state="parse_failed").value is None
    audio = ModelInputPart("audio", "media", media=ModelMediaInputReference(
        "audio-ref", "audio", "audio/wav", 4, "d" * 64, duration_ms=100,
    ))
    video = ModelInputPart("video", "media", media=ModelMediaInputReference(
        "video-ref", "video", "video/mp4", 4, "e" * 64, duration_ms=100,
    ))
    with pytest.raises(ModelAdapterContractError):
        ModelAudioIntervalEvidence("audio", 0, 101).validate((audio,))
    with pytest.raises(ModelAdapterContractError):
        ModelVideoRegionEvidence("video", 101, 0, 0, 0.2, 0.2).validate((video,))


def test_generation_parameters_and_question_units_are_frozen_and_enforced() -> None:
    req = ModelGenerationRequest(
        identity=identity(), input_parts=(ModelInputPart(part_id="p", kind="text", text="x"),),
        output_mode="text", parameters={"temperature": 0.2, "stop": ["END"]},
    )
    assert req.parameters["stop"] == ("END",)
    with pytest.raises(TypeError):
        req.parameters["temperature"] = 1.0
    question = ModelDecisionQuestion(
        question_id="q", text="How many?", options=(), answer_kinds=frozenset({"numeric_estimate"}),
        units=("items",), bounds=(0, 10),
    )
    request = ModelDecisionRequest(
        identity=identity(), input_parts=(ModelInputPart(part_id="p", kind="text", text="count"),),
        questions=(question,),
    )
    result = ModelDecisionResult(
        identity=identity(), question_ids=("q",),
        answers=(ModelNumericEstimateAnswer("q", 11, "items", "parsed"),),
    )
    with pytest.raises(ModelAdapterContractError):
        validate_model_decision_result(request, result)
    out_of_bounds_interval = ModelDecisionResult(
        identity=identity(), question_ids=("q",),
        answers=(ModelNumericEstimateAnswer(
            "q", 5, "items", "parsed", interval=ModelNumericInterval("inclusive_bounds", 4, 12),
        ),),
    )
    with pytest.raises(ModelAdapterContractError):
        validate_model_decision_result(request, out_of_bounds_interval)


def test_typed_decision_validation_checks_probability_and_spatial_semantics() -> None:
    with pytest.raises(ModelAdapterContractError):
        ModelScoreVectorAnswer(
            "q", (ModelOptionScore("a", 0.4), ModelOptionScore("b", 0.4)), "probability"
        )
    request = ModelDecisionRequest(
        identity=identity(), input_parts=(ModelInputPart("p", "text", text="choose"),),
        questions=(ModelDecisionQuestion("q", "Choose", (("a", "A"),), frozenset({"option_selection"})),),
    )
    result = ModelDecisionResult(
        identity=identity(), question_ids=("q",),
        answers=(ModelOptionSelectionAnswer(
            "q", ("a",), (ModelOptionScore("undeclared", 0.5),), "independent"
        ),),
    )
    with pytest.raises(ModelAdapterContractError):
        validate_model_decision_result(request, result)
    with pytest.raises(ModelAdapterContractError):
        ModelSpatialAnswer(
            "q", (), count=2, at_least=False,
            count_probabilities=(ModelOptionScore("k=1", 1.2),),
        )
    with pytest.raises(ModelAdapterContractError):
        ModelNumericEstimateAnswer("q", 1, "items", "parsed", kind="probability")
    with pytest.raises(ModelAdapterContractError):
        ModelNumericInterval("central_quantiles", 1, 9)
    assert ModelNumericInterval("central_quantiles", 1, 9, 0.1, 0.9).upper == 9
    assert ModelOptionSelectionAnswer(
        "q", ("a",), (ModelOptionScore("a", 0.4), ModelOptionScore("b", 0.6)), "normalized"
    ).probability_semantics == "normalized"
    assert ModelSpatialAnswer(
        "q", (), count=2, at_least=True,
        count_probabilities=(ModelOptionScore("k=1", 0.9), ModelOptionScore("k=2", 0.5)),
    ).at_least
    with pytest.raises(ModelAdapterContractError):
        ModelSpatialAnswer(
            "q", (), count=2, at_least=True,
            count_probabilities=(ModelOptionScore("k=1", 0.5), ModelOptionScore("k=2", 0.9)),
        )
    answer_variants = (
        ModelChoiceAnswer("q", "x"),
        ModelScoreVectorAnswer("q", (ModelOptionScore("x", 1),), "probability"),
        ModelAbstentionAnswer("q"),
        ModelTextExtractionAnswer("q", "x"), ModelDateExtractionAnswer("q", "2026-12-01"),
        ModelNumericEstimateAnswer("q", 1, "items", "parsed"),
        ModelOptionSelectionAnswer("q", ("x",)),
        ModelOrdinalRatingAnswer("q", 1, ("low", "high"), "median"),
        ModelProbabilityAnswer("q", ModelDecisionMeasure("probability", 0.5)),
        ModelSpatialAnswer("q", ()),
    )
    for answer in answer_variants:
        with pytest.raises(ModelAdapterContractError):
            replace(answer, kind="forged")


def test_all_typed_answer_discriminants_validate_as_one_ordered_result() -> None:
    identity_value = identity()
    video = ModelInputPart(
        "clip", "media", media=ModelMediaInputReference(
            "clip-ref", "video", "video/mp4", 16, "c" * 64, duration_ms=2000,
        ),
    )
    text = ModelInputPart("state", "text", text="date 2026-12-01 count 4")
    kinds = (
        "choice", "score_vector", "abstention", "text_extraction", "date_extraction",
        "numeric_estimate", "option_selection", "ordinal_rating", "probability", "spatial",
    )
    questions = tuple(
        ModelDecisionQuestion(
            kind, kind, (("yes", "Yes"),) if kind in {"choice", "score_vector", "option_selection"} else (),
            frozenset({kind}), units=("items",) if kind == "numeric_estimate" else (),
        ) for kind in kinds
    )
    answers = (
        ModelChoiceAnswer("choice", "yes"),
        ModelScoreVectorAnswer("score_vector", (ModelOptionScore("yes", 1),), "probability"),
        ModelAbstentionAnswer("abstention"),
        ModelTextExtractionAnswer("text_extraction", "2026-12-01", evidence=(ModelTextSpanEvidence("state", 5, 15),)),
        ModelDateExtractionAnswer("date_extraction", "2026-12-01", parse_state="parsed"),
        ModelNumericEstimateAnswer("numeric_estimate", 4, "items", "parsed", interval=ModelNumericInterval("central_quantiles", 3, 5, 0.1, 0.9)),
        ModelOptionSelectionAnswer("option_selection", ("yes",), (ModelOptionScore("yes", 0.7),), "independent"),
        ModelOrdinalRatingAnswer("ordinal_rating", 2, ("low", "high"), "argmax", (ModelOptionScore("low", 0.2), ModelOptionScore("high", 0.8)), ModelDecisionMeasure("confidence", 0.8)),
        ModelProbabilityAnswer("probability", ModelDecisionMeasure("probability", 0.8)),
        ModelSpatialAnswer("spatial", (ModelSpatialRegion("r1", ModelVideoRegionEvidence("clip", 1000, 0, 0, 0.2, 0.2), ModelDecisionMeasure("probability", 0.9), ModelDecisionMeasure("confidence", 0.8)),), 1, False, (ModelOptionScore("k=1", 0.9),)),
    )
    request = ModelDecisionRequest(identity_value, (text, video), questions, mode="multimodal_extract")
    result = ModelDecisionResult(identity_value, tuple(question.question_id for question in questions), answers)

    assert validate_model_decision_result(request, result)


def test_calibrated_measure_must_bind_declared_material_identity() -> None:
    calibration = material(role="calibration")
    profile = descriptor(
        materials=(material(), calibration),
        variants=(variant(operation="decision", answer_kinds=frozenset({"probability"})),),
    )
    request = ModelDecisionRequest(
        identity=profile.identity, input_parts=(ModelInputPart("p", "text", text="yes?"),),
        questions=(ModelDecisionQuestion("q", "Is it?", (), frozenset({"probability"})),),
    )
    result = ModelDecisionResult(
        identity=profile.identity, question_ids=("q",),
        answers=(ModelProbabilityAnswer("q", ModelDecisionMeasure(
            "calibrated_probability", 0.7, "cal-v1", calibration,
        )),),
    )
    assert validate_model_decision_result(request, result, profile)

    undeclared = material(role="calibration", revision="r2", digest="d" * 64)
    bad = ModelDecisionResult(
        identity=profile.identity, question_ids=("q",),
        answers=(ModelProbabilityAnswer("q", ModelDecisionMeasure(
            "calibrated_probability", 0.7, "cal-v1", undeclared,
        )),),
    )
    with pytest.raises(ModelAdapterContractError, match="basis"):
        validate_model_decision_result(request, bad, profile)


def test_json_input_part_preserves_exact_rendered_text_projection() -> None:
    part = ModelInputPart(
        part_id="state", kind="json", json_value={"b": 2, "a": 1},
        rendered_text=' { "b": 2, "a": 1 } ',
    )

    assert part.rendered_text == ' { "b": 2, "a": 1 } '
    with pytest.raises(FrozenInstanceError):
        part.part_id = "changed"  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"reference_id": "r", "modality": "text", "media_type": "text/plain", "size_bytes": 1, "digest": "a" * 64},
        {"reference_id": "r", "modality": "image", "media_type": "image/png", "size_bytes": -1, "digest": "a" * 64},
        {"reference_id": "r", "modality": "image", "media_type": "image/png", "size_bytes": 1, "digest": "bad"},
    ],
)
def test_media_reference_rejects_invalid_metadata(kwargs: dict[str, object]) -> None:
    with pytest.raises(ModelAdapterContractError):
        ModelMediaInputReference(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"part_id": "", "kind": "text", "text": "x"},
        {"part_id": "p", "kind": "media", "text": "x"},
        {"part_id": "p", "kind": "json", "json_value": {"x": 1}},
        {"part_id": "p", "kind": "other"},
    ],
)
def test_input_part_rejects_invalid_shapes(kwargs: dict[str, object]) -> None:
    with pytest.raises(ModelAdapterContractError):
        ModelInputPart(**kwargs)  # type: ignore[arg-type]


def test_generation_and_decision_contracts_have_separate_methods() -> None:
    assert hasattr(ModelGenerationAdapterProtocol, "generate")
    assert hasattr(ModelDecisionAdapterProtocol, "decide")
    assert not hasattr(ModelGenerationAdapterProtocol, "decide")
    assert not hasattr(ModelDecisionAdapterProtocol, "generate")
    assert inspect.isclass(ModelGenerationRequest)
    assert inspect.isclass(ModelDecisionRequest)


def test_adapter_protocol_methods_accept_sync_and_awaitable_implementations() -> None:
    request = ModelGenerationRequest(
        identity=identity(),
        input_parts=(ModelInputPart(part_id="p", kind="text", text="hello"),),
        output_mode="text",
    )
    sync_result = ModelGenerationResult(identity=identity(), text="sync")

    class SyncAdapter:
        def generate(self, request: ModelGenerationRequest, *, context: object) -> ModelGenerationResult:
            return sync_result

    class AsyncAdapter:
        async def generate(self, request: ModelGenerationRequest, *, context: object) -> ModelGenerationResult:
            return ModelGenerationResult(identity=request.identity, text="async")

    assert SyncAdapter().generate(request, context=object()) is sync_result
    pending = AsyncAdapter().generate(request, context=object())
    assert inspect.isawaitable(pending)
    assert asyncio.run(pending).text == "async"


def test_request_results_bind_exact_adapter_identity_and_ordered_ids() -> None:
    expected = identity()
    generation = ModelGenerationResult(identity=expected, text="ok")
    assert validate_model_adapter_result_identity(expected, generation.identity)
    with pytest.raises(ModelAdapterContractError):
        validate_model_adapter_result_identity(identity(model_revision="other"), generation.identity)

    request = ModelDecisionRequest(
        identity=expected,
        input_parts=(ModelInputPart(part_id="p", kind="text", text="q"),),
        questions=(
            ModelDecisionQuestion("q1", "first?", (("a", "A"),), frozenset({"choice"})),
            ModelDecisionQuestion("q2", "second?", (("b", "B"),), frozenset({"choice"})),
        ),
    )
    result = ModelDecisionResult(
        identity=expected,
        question_ids=("q1", "q2"),
        answers=(
            ModelChoiceAnswer(question_id="q1", option_id="a"),
            ModelChoiceAnswer(question_id="q2", option_id="b"),
        ),
    )
    assert result.question_ids == request.question_ids
    with pytest.raises(ModelAdapterContractError):
        ModelDecisionRequest(
            identity=expected,
            input_parts=request.input_parts,
            questions=(request.questions[0], request.questions[0]),
        )
    with pytest.raises(ModelAdapterContractError):
        validate_model_decision_result(
            request,
            ModelDecisionResult(
                identity=expected,
                question_ids=("q2", "q1"),
                answers=(
                    ModelChoiceAnswer(question_id="q2", option_id="b"),
                    ModelChoiceAnswer(question_id="q1", option_id="a"),
                ),
            ),
        )
