import importlib.util
from pathlib import Path

_FIXTURE = Path(__file__).parent / "fixtures/model-adapter-contracts/public_fixture.py"
_SPEC = importlib.util.spec_from_file_location("model_adapter_public_fixture", _FIXTURE)
assert _SPEC and _SPEC.loader
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)


def test_public_contract_fixture_builds_text_multimodal_and_decision_examples() -> None:
    descriptor, text_request, text_result, multimodal_request, multimodal_result, decision_request, decision_result = _MODULE.build_public_fixture()

    assert descriptor.identity == text_request.identity == text_result.identity
    assert multimodal_request.input_parts[1].media.modality.value == "image"
    assert multimodal_result.media_outputs[0].modality.value == "audio"
    assert decision_request.question_ids == decision_result.question_ids == ("count",)
