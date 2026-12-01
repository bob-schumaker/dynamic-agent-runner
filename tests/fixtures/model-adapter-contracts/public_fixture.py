"""Public-only fixture for the shared model adapter contracts."""

from dynamic_agent_runner import (
    ModelAdapterDescriptor,
    ModelAdapterIdentity,
    ModelAdapterLimits,
    ModelCapabilityProfile,
    ModelCapabilityVariant,
    ModelDecisionQuestion,
    ModelDecisionRequest,
    ModelDecisionResult,
    ModelGenerationRequest,
    ModelGenerationResult,
    ModelInputPart,
    ModelMediaInputReference,
    ModelMediaOutputHandle,
    ModelModality,
    ModelNumericEstimateAnswer,
    ModelTextSpanEvidence,
    validate_model_capability_request,
    validate_model_decision_result,
)


def build_public_fixture():
    identity = ModelAdapterIdentity("fixture", "demo", "model", "r1", "host")
    limits = ModelAdapterLimits(max_input_bytes=4096, max_input_parts=4, max_output_bytes=4096)
    descriptor = ModelAdapterDescriptor(
        identity=identity,
        profile=ModelCapabilityProfile(
            permitted_uses=frozenset({"workflow"}),
            variants=(
                ModelCapabilityVariant(
                    operation="generation", input_modalities=frozenset({"text"}),
                    output_mode="text", output_modalities=frozenset({"text"}),
                    limits=limits, output_formats=frozenset({"text/plain"}),
                ),
                ModelCapabilityVariant(
                    operation="generation", input_modalities=frozenset({"text", "image"}),
                    output_mode="text+audio", output_modalities=frozenset({"text", "audio"}),
                    limits=limits, output_formats=frozenset({"text/plain", "audio/pcm-f32le"}),
                ),
                ModelCapabilityVariant(
                    operation="decision", input_modalities=frozenset({"text"}),
                    output_mode="decision", output_modalities=frozenset({"json"}),
                    limits=limits, answer_kinds=frozenset({"numeric_estimate"}),
                ),
            ),
        ), materials=(), contract_version="dar.model-adapter.v1",
    )
    text_request = ModelGenerationRequest(
        identity=identity, input_parts=(ModelInputPart("prompt", "text", text="hello"),),
        output_mode="text", output_format="text/plain", parameters={"temperature": 0.2},
    )
    text_result = ModelGenerationResult(identity, text="hello")
    media = ModelMediaInputReference("image-ref", ModelModality.IMAGE, "image/png", 4, "a" * 64)
    multimodal_request = ModelGenerationRequest(
        identity=identity,
        input_parts=(ModelInputPart("prompt", "text", text="describe"), ModelInputPart("image", "media", media=media)),
        output_mode="text+audio",
    )
    multimodal_result = ModelGenerationResult(
        identity, text="A scene", media_outputs=(
            ModelMediaOutputHandle("audio-result", "audio", "audio/pcm-f32le", 4, "b" * 64, sample_count=2, duration_ms=1),
        ),
    )
    decision_request = ModelDecisionRequest(
        identity=identity, input_parts=(ModelInputPart("state", "text", text="count 3"),),
        questions=(ModelDecisionQuestion("count", "How many?", (), frozenset({"numeric_estimate"}), ("items",), (0, 10)),),
        mode="decision",
    )
    decision_result = ModelDecisionResult(
        identity=identity, question_ids=("count",), answers=(
            ModelNumericEstimateAnswer("count", 3, "items", "parsed", evidence=(ModelTextSpanEvidence("state", 6, 7),)),
        ),
    )
    validate_model_capability_request(descriptor, operation="generation", input_modalities={"text"}, output_mode="text")
    validate_model_capability_request(descriptor, operation="generation", input_modalities={"text", "image"}, output_mode="text+audio")
    validate_model_decision_result(decision_request, decision_result)
    return descriptor, text_request, text_result, multimodal_request, multimodal_result, decision_request, decision_result
