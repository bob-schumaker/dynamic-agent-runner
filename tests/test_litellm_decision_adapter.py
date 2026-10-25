from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import replace
from importlib.metadata import version
import time
from typing import Any

import pytest

from dynamic_agent_runner.decision_models import (
    DecisionExecutionLimits,
    DecisionModelContractError,
    DecisionModelIdentity,
    DecisionModelProfile,
    DecisionModelRequest,
    DecisionMode,
    DecisionOption,
    DecisionQuestion,
    DecisionModelUse,
    DecisionScoreSemantics,
)
from dynamic_agent_runner.errors import ModelExecutionError
from dynamic_agent_runner.workflow_host import litellm_decision_adapter
from dynamic_agent_runner.workflow_host.litellm_decision_adapter import (
    LiteLLMDecisionAdapter,
    LiteLLMDecisionRouteProfile,
    create_litellm_decision_adapter,
)


@dataclass(frozen=True)
class ChoiceAnswer:
    type: str
    choice: str
    confidence: float
    probabilities: Mapping[str, float]


@dataclass(frozen=True)
class ScoreAnswer:
    type: str
    score: float
    confidence: float
    legend: Mapping[str, str]
    probabilities: Mapping[str, float]


@dataclass(frozen=True)
class NoulAnswer:
    type: str
    noul: float


@dataclass(frozen=True)
class DecisionsResponse:
    answers: Mapping[str, object]


litellm_decision_adapter.ChoiceAnswer = ChoiceAnswer
litellm_decision_adapter.ScoreAnswer = ScoreAnswer
litellm_decision_adapter.NoulAnswer = NoulAnswer
litellm_decision_adapter.DecisionsResponse = DecisionsResponse


def test_verified_route_binds_exact_profile_and_direct_sync_entrypoint() -> None:
    profile = _profile()
    route = _route(profile)

    adapter = create_litellm_decision_adapter(profile, route)

    assert adapter.identity == profile.identity
    assert adapter.permitted_uses == frozenset(
        {DecisionModelUse.WORKFLOW_DECISION, DecisionModelUse.CONTEXT_RETENTION}
    )
    assert adapter._call is litellm_decision_adapter.litellm.systemone


def test_async_route_binds_direct_async_entrypoint() -> None:
    profile = _profile()
    route = _route(profile, call_mode="async")

    adapter = create_litellm_decision_adapter(profile, route)

    assert adapter._call is litellm_decision_adapter.litellm.asystemone
    assert adapter.permitted_uses == frozenset({DecisionModelUse.WORKFLOW_DECISION})


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("admission_state", "candidate", "verified"),
        ("admission_state", "", "verified"),
        ("compatibility_evidence_id", "", "evidence"),
        ("model", "other-model", "model"),
        ("call_mode", "other", "call mode"),
        ("supported_answer_types", frozenset(), "answer types"),
        ("supported_answer_types", frozenset({"freeform"}), "answer types"),
        ("min_options_per_question", 0, "minimum option"),
    ],
)
def test_route_profile_rejects_invalid_admission_fields(
    field: str, value: object, message: str
) -> None:
    profile = _profile()
    route = _route(profile)

    with pytest.raises(DecisionModelContractError, match=message):
        replace(route, **{field: value})


def test_route_profile_rejects_identity_and_protocol_minimum_mismatches() -> None:
    profile = _profile()
    wrong_identity = replace(
        _route(profile),
        identity=replace(profile.identity, model_id="other-model"),
        model="other-model",
    )
    with pytest.raises(DecisionModelContractError, match="identity"):
        LiteLLMDecisionAdapter(profile, wrong_identity)
    with pytest.raises(DecisionModelContractError, match="minimum option"):
        replace(
            _route(profile, supported_answer_types=frozenset({"score"})),
            min_options_per_question=11,
        )


def test_adapter_rejects_a_route_for_a_different_litellm_version() -> None:
    profile = _profile()
    stale_route = replace(_route(profile), litellm_version="0.0.0")

    with pytest.raises(DecisionModelContractError, match="version"):
        LiteLLMDecisionAdapter(profile, stale_route)


def test_route_profile_rejects_missing_token_counter() -> None:
    profile = _profile()

    with pytest.raises(DecisionModelContractError, match="token counter"):
        LiteLLMDecisionRouteProfile(
            identity=profile.identity,
            model=profile.identity.model_id,
            litellm_version=version("litellm"),
            admission_state="verified",
            compatibility_evidence_id="compat-1",
            call_mode="sync",
            supported_answer_types=frozenset({"choice"}),
            min_options_per_question=2,
            token_counter=None,
        )


def test_build_request_preserves_context_ids_order_and_labels() -> None:
    profile = _profile()
    adapter = LiteLLMDecisionAdapter(profile, _route(profile))
    request = DecisionModelRequest(
        "decision-1",
        {"message": "héllo", "nested": {"flag": True}},
        (
            DecisionQuestion(
                "second",
                (DecisionOption("yes", "Yes"), DecisionOption("no")),
                "Should this pass?",
            ),
            DecisionQuestion(
                "first",
                (DecisionOption("one", "First"), DecisionOption("two", "Second")),
                "Which one?",
            ),
        ),
    )

    payload = adapter.build_request(request)

    assert payload == {
        "model": profile.identity.model_id,
        "state": {"context": request.context},
        "questions": {
            "second": {
                "type": "choice",
                "instructions": "Should this pass?",
                "criteria": {"yes": "Yes", "no": "no"},
            },
            "first": {
                "type": "choice",
                "instructions": "Which one?",
                "criteria": {"one": "First", "two": "Second"},
            },
        },
    }
    assert tuple(payload["questions"]) == ("second", "first")


def test_token_counter_receives_exact_model_state_and_question_payload() -> None:
    profile = _profile()
    seen: list[tuple[object, object, object]] = []

    def count_tokens(model: object, state: object, questions: object) -> int:
        seen.append((model, state, questions))
        return 1

    request = _request()
    adapter = LiteLLMDecisionAdapter(
        profile, _route(profile, token_counter=count_tokens)
    )

    payload = adapter.build_request(request)

    assert seen == [(payload["model"], payload["state"], payload["questions"])]


@pytest.mark.parametrize(
    ("option_ids", "expected_type", "expected_criteria"),
    [
        (("low", "high"), "score", ["low", "high"]),
        (("yes", "no"), "noul", {"false": "no", "true": "yes"}),
        (("no", "yes"), "noul", {"false": "no", "true": "yes"}),
    ],
)
def test_build_request_serializes_score_shapes_in_declared_order(
    option_ids: tuple[str, str], expected_type: str, expected_criteria: object
) -> None:
    profile = _profile()
    adapter = LiteLLMDecisionAdapter(profile, _route(profile))
    request = DecisionModelRequest(
        "decision-1",
        "context",
        (
            DecisionQuestion(
                "score",
                tuple(DecisionOption(option_id) for option_id in option_ids),
                "Evaluate",
            ),
        ),
        mode=DecisionMode.SCORES,
    )

    question = adapter.build_request(request)["questions"]["score"]

    assert question["type"] == expected_type
    assert question["criteria"] == expected_criteria


def test_build_request_rejects_unsupported_mode_or_answer_type() -> None:
    choice_only = _route(_profile(), supported_answer_types=frozenset({"choice"}))
    score_profile = replace(
        _profile(), supported_modes=frozenset({DecisionMode.SCORES})
    )
    choice_request = _request()
    score_request = replace(choice_request, mode=DecisionMode.SCORES)

    with pytest.raises(DecisionModelContractError, match="answer type"):
        LiteLLMDecisionAdapter(_profile(), choice_only).build_request(score_request)
    with pytest.raises(DecisionModelContractError, match="mode"):
        LiteLLMDecisionAdapter(score_profile, _route(score_profile)).build_request(
            choice_request
        )


@pytest.mark.parametrize(
    ("token_count", "message"),
    [(True, "token"), (-1, "token"), (10_000, "token")],
)
def test_build_request_rejects_invalid_or_over_limit_token_counts(
    token_count: int, message: str
) -> None:
    profile = _profile()
    route = _route(profile, token_counter=lambda *_: token_count)

    with pytest.raises(DecisionModelContractError, match=message):
        LiteLLMDecisionAdapter(profile, route).build_request(_request())


def test_build_request_rejects_counter_errors_and_outbound_byte_overflow() -> None:
    profile = _profile()
    failing_route = _route(
        profile,
        token_counter=lambda *_: (_ for _ in ()).throw(RuntimeError("secret")),
    )
    long_identity = replace(profile.identity, model_id="provider/" + ("x" * 400))
    small_profile = replace(profile, identity=long_identity, max_input_bytes=300)
    small_route = _route(small_profile)

    with pytest.raises(DecisionModelContractError, match="token counter"):
        LiteLLMDecisionAdapter(profile, failing_route).build_request(_request())
    with pytest.raises(DecisionModelContractError, match="input bytes"):
        LiteLLMDecisionAdapter(small_profile, small_route).build_request(_request())


def test_build_request_enforces_profile_host_and_system_one_maxima() -> None:
    profile = _profile(
        max_input_bytes=200_000,
        max_questions=200,
        max_options_per_question=300,
    )
    route = _route(profile)
    too_many_questions = DecisionModelRequest(
        "many",
        "context",
        tuple(
            DecisionQuestion(
                f"q-{index}", (DecisionOption("a"), DecisionOption("b")), "Pick"
            )
            for index in range(129)
        ),
    )
    too_many_choice_options = DecisionModelRequest(
        "many-options",
        "context",
        (
            DecisionQuestion(
                "q",
                tuple(DecisionOption(f"o-{index}") for index in range(256)),
                "Pick",
            ),
        ),
    )
    too_many_score_levels = DecisionModelRequest(
        "many-levels",
        "context",
        (
            DecisionQuestion(
                "q",
                tuple(DecisionOption(f"o-{index}") for index in range(11)),
                "Score",
            ),
        ),
        mode=DecisionMode.SCORES,
    )
    adapter = LiteLLMDecisionAdapter(profile, route)

    with pytest.raises(DecisionModelContractError, match="question count"):
        adapter.build_request(too_many_questions)
    with pytest.raises(DecisionModelContractError, match="option count"):
        adapter.build_request(too_many_choice_options)
    with pytest.raises(DecisionModelContractError, match="option count"):
        adapter.build_request(too_many_score_levels)


def test_build_request_enforces_route_minimum_and_stricter_host_maximum() -> None:
    profile = _profile(max_options_per_question=5)
    route = _route(
        profile,
        supported_answer_types=frozenset({"choice"}),
        min_options_per_question=3,
    )
    too_few = DecisionModelRequest(
        "few",
        "context",
        (DecisionQuestion("q", (DecisionOption("only"),), "Pick"),),
    )
    host_too_strict = replace(
        _request(), execution_limits=DecisionExecutionLimits(max_options_per_question=1)
    )
    adapter = LiteLLMDecisionAdapter(profile, route)

    for request in (too_few, host_too_strict):
        with pytest.raises(DecisionModelContractError, match="option"):
            adapter.build_request(request)


def _profile(
    *,
    max_input_bytes: int = 10_000,
    max_questions: int = 8,
    max_options_per_question: int = 20,
) -> DecisionModelProfile:
    return DecisionModelProfile(
        DecisionModelIdentity(
            "litellm.test.v1",
            "dar.litellm_systemone",
            "test/model-v1",
            "revision-1",
            "litellm-python",
        ),
        max_input_bytes=max_input_bytes,
        max_input_tokens=128,
        max_questions=max_questions,
        max_options_per_question=max_options_per_question,
        max_result_bytes=10_000,
        supported_modes=frozenset({DecisionMode.CHOICE, DecisionMode.SCORES}),
    )


def _route(
    profile: DecisionModelProfile,
    *,
    model: str | None = None,
    litellm_version: str | None = None,
    admission_state: str = "verified",
    compatibility_evidence_id: str = "compat-1",
    call_mode: str = "sync",
    supported_answer_types: frozenset[str] = frozenset({"choice", "score", "noul"}),
    min_options_per_question: int = 2,
    token_counter: Any = lambda *_: 1,
) -> LiteLLMDecisionRouteProfile:
    return LiteLLMDecisionRouteProfile(
        identity=profile.identity,
        model=model or profile.identity.model_id,
        litellm_version=litellm_version or version("litellm"),
        admission_state=admission_state,
        compatibility_evidence_id=compatibility_evidence_id,
        call_mode=call_mode,
        supported_answer_types=supported_answer_types,
        min_options_per_question=min_options_per_question,
        token_counter=token_counter,
    )


def _request() -> DecisionModelRequest:
    return DecisionModelRequest(
        "decision-1",
        {"prompt": "Choose an option"},
        (
            DecisionQuestion(
                "route",
                (DecisionOption("left", "Left"), DecisionOption("right", "Right")),
                "Where should it go?",
            ),
        ),
    )


def _choice_answer(choice: str) -> ChoiceAnswer:
    return ChoiceAnswer(
        type="choice",
        choice=choice,
        confidence=0.99,
        probabilities={"left": 0.01, "right": 0.99},
    )


def _score_answer(probabilities: dict[str, float]) -> ScoreAnswer:
    return ScoreAnswer(
        type="score",
        score=0.99,
        confidence=0.98,
        legend={},
        probabilities=probabilities,
    )


def test_choice_answer_maps_declared_ids_and_preserves_request_order() -> None:
    profile = _profile()
    request = DecisionModelRequest(
        "decision-1",
        "context",
        (
            DecisionQuestion(
                "second",
                (DecisionOption("left"), DecisionOption("right")),
                "Second?",
            ),
            DecisionQuestion(
                "first",
                (DecisionOption("left"), DecisionOption("right")),
                "First?",
            ),
        ),
    )
    response = DecisionsResponse(
        answers={
            "first": _choice_answer("right"),
            "second": _choice_answer("left"),
        }
    )
    calls: list[dict[str, object]] = []
    adapter = _response_adapter(profile, response, calls)

    result = adapter.decide(request)

    assert result.identity == profile.identity
    assert tuple(item.question_id for item in result.results) == ("second", "first")
    assert tuple(item.choice for item in result.results) == ("left", "right")
    assert all(not item.scores for item in result.results)
    assert calls == [
        {
            "model": profile.identity.model_id,
            "state": {"context": "context"},
            "questions": {
                "second": {
                    "type": "choice",
                    "instructions": "Second?",
                    "criteria": {"left": "left", "right": "right"},
                },
                "first": {
                    "type": "choice",
                    "instructions": "First?",
                    "criteria": {"left": "left", "right": "right"},
                },
            },
        }
    ]


def test_score_answer_maps_indexed_probabilities_to_option_order() -> None:
    profile = _profile()
    request = DecisionModelRequest(
        "decision-1",
        "context",
        (
            DecisionQuestion(
                "priority",
                (
                    DecisionOption("low", "Low"),
                    DecisionOption("medium", "Medium"),
                    DecisionOption("high", "High"),
                ),
                "Rank these",
            ),
        ),
        mode=DecisionMode.SCORES,
    )
    response = DecisionsResponse(
        answers={"priority": _score_answer({"0": 0.2, "1": 0.3, "2": 0.5})}
    )
    adapter = _response_adapter(profile, response, [])

    result = adapter.decide(request)

    item = result.results[0]
    assert tuple(score.option_id for score in item.scores) == (
        "low",
        "medium",
        "high",
    )
    assert tuple(score.value for score in item.scores) == (0.2, 0.3, 0.5)
    assert item.score_semantics is DecisionScoreSemantics.PROBABILITY


@pytest.mark.parametrize(
    ("option_ids", "expected_values"),
    [
        (("yes", "no"), (0.75, 0.25)),
        (("no", "yes"), (0.25, 0.75)),
    ],
)
def test_noul_answer_maps_yes_probability_and_complement_in_request_order(
    option_ids: tuple[str, str], expected_values: tuple[float, float]
) -> None:
    profile = _profile()
    request = DecisionModelRequest(
        "decision-1",
        "context",
        (
            DecisionQuestion(
                "answer",
                tuple(DecisionOption(option_id) for option_id in option_ids),
                "Is this true?",
            ),
        ),
        mode=DecisionMode.SCORES,
    )
    response = DecisionsResponse(answers={"answer": NoulAnswer(type="noul", noul=0.75)})
    calls: list[dict[str, object]] = []
    adapter = _response_adapter(profile, response, calls)

    result = adapter.decide(request)

    item = result.results[0]
    assert tuple(score.option_id for score in item.scores) == option_ids
    assert tuple(score.value for score in item.scores) == expected_values
    assert item.score_semantics is DecisionScoreSemantics.PROBABILITY
    assert calls[0]["questions"] == {
        "answer": {
            "type": "noul",
            "instructions": "Is this true?",
            "criteria": {"true": "yes", "false": "no"},
        }
    }


@pytest.mark.parametrize(
    "answers",
    [
        {},
        {
            "route": _choice_answer("left"),
            "extra": _choice_answer("right"),
        },
    ],
)
def test_invalid_answer_ids_fail_closed(answers: dict[str, object]) -> None:
    profile = _profile()
    response = DecisionsResponse(answers=answers)
    adapter = _response_adapter(profile, response, [])

    with pytest.raises(DecisionModelContractError):
        adapter.decide(_request())


def test_invalid_answer_type_and_undeclared_choice_fail_closed() -> None:
    profile = _profile()
    mismatched = _response_adapter(
        profile,
        DecisionsResponse(answers={"route": _score_answer({"0": 0.5, "1": 0.5})}),
        [],
    )
    undeclared = _response_adapter(
        profile,
        DecisionsResponse(answers={"route": _choice_answer("unlisted")}),
        [],
    )

    with pytest.raises(DecisionModelContractError):
        mismatched.decide(_request())
    with pytest.raises(DecisionModelContractError):
        undeclared.decide(_request())


@pytest.mark.parametrize(
    "probabilities",
    [
        {"1": 0.5, "2": 0.5},
        {"0": -0.1, "1": 1.1},
        {"0": float("nan"), "1": 0.0},
        {"0": 0.5, "1": 0.499998},
        {"0": 0.5, "1": 0.5, "2": 0.0},
    ],
)
def test_invalid_score_answer_probabilities_fail_closed(
    probabilities: dict[str, float],
) -> None:
    profile = _profile()
    request = replace(_request(), mode=DecisionMode.SCORES)
    response = DecisionsResponse(answers={"route": _score_answer(probabilities)})
    adapter = _response_adapter(profile, response, [])

    with pytest.raises(DecisionModelContractError):
        adapter.decide(request)


def _response_adapter(
    profile: DecisionModelProfile,
    response: DecisionsResponse,
    calls: list[dict[str, object]],
) -> LiteLLMDecisionAdapter:
    def fake_systemone(**kwargs: object) -> DecisionsResponse:
        calls.append(kwargs)
        return response

    return LiteLLMDecisionAdapter(profile, _route(profile), _call=fake_systemone)


def test_expired_deadline_fails_before_dispatch() -> None:
    profile = _profile()
    calls: list[dict[str, object]] = []
    adapter = _response_adapter(
        profile,
        DecisionsResponse(answers={"route": _choice_answer("left")}),
        calls,
    )

    with pytest.raises(DecisionModelContractError, match="deadline"):
        adapter.decide(
            replace(
                _request(),
                execution_limits=DecisionExecutionLimits(deadline_monotonic=0.0),
            )
        )
    assert calls == []


def test_remaining_deadline_is_forwarded_as_litellm_timeout() -> None:
    profile = _profile()
    deadline = time.monotonic() + 10.0
    calls: list[dict[str, object]] = []
    adapter = _response_adapter(
        profile,
        DecisionsResponse(answers={"route": _choice_answer("left")}),
        calls,
    )

    adapter.decide(
        replace(
            _request(),
            execution_limits=DecisionExecutionLimits(deadline_monotonic=deadline),
        )
    )

    timeout = calls[0]["timeout"]
    assert isinstance(timeout, float)
    assert 0.0 < timeout <= 10.0


def test_async_task_cancellation_propagates_without_retry() -> None:
    profile = _profile()
    calls = 0

    async def cancelled_call(**_kwargs: object) -> DecisionsResponse:
        nonlocal calls
        calls += 1
        raise asyncio.CancelledError

    adapter = LiteLLMDecisionAdapter(
        profile, _route(profile, call_mode="async"), _call=cancelled_call
    )

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(adapter.decide(_request()))
    assert calls == 1


def test_provider_error_is_redacted_without_cause_or_fallback() -> None:
    profile = _profile()
    calls = 0

    def failed_call(**_kwargs: object) -> object:
        nonlocal calls
        calls += 1
        raise RuntimeError("secret credential and provider response")

    adapter = LiteLLMDecisionAdapter(profile, _route(profile), _call=failed_call)

    with pytest.raises(
        ModelExecutionError, match="LiteLLM decision call failed"
    ) as exc:
        adapter.decide(_request())
    assert "secret" not in str(exc.value)
    assert exc.value.__cause__ is None
    assert exc.value.__context__ is None
    assert calls == 1
