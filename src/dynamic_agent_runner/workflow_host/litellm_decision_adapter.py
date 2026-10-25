"""LiteLLM System One adapter for bounded decision requests."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
import time
from typing import Any, Literal

import litellm

from dynamic_agent_runner.decision_models import (
    DecisionExecutionLimits,
    DecisionModelContractError,
    DecisionModelIdentity,
    DecisionModelProfile,
    DecisionModelRequest,
    DecisionModelResult,
    DecisionModelResultItem,
    DecisionModelScore,
    DecisionModelUse,
    DecisionMode,
    DecisionQuestion,
    DecisionScoreSemantics,
    validate_decision_request,
)
from dynamic_agent_runner.errors import ModelExecutionError
from litellm.types.decisions import (
    ChoiceAnswer,
    DecisionsResponse,
    NoulAnswer,
    ScoreAnswer,
)

_SYSTEM_ONE_MAX_QUESTIONS = 128
_SYSTEM_ONE_MAX_CHOICE_OPTIONS = 255
_SYSTEM_ONE_MAX_SCORE_LEVELS = 10
_ANSWER_TYPES = frozenset({"choice", "score", "noul"})

TokenCounter = Callable[[str, Mapping[str, object], Mapping[str, object]], object]


@dataclass(frozen=True)
class LiteLLMDecisionRouteProfile:
    """Receiver-attested, exact LiteLLM System One route configuration."""

    identity: DecisionModelIdentity
    model: str
    litellm_version: str
    admission_state: str
    compatibility_evidence_id: str
    call_mode: Literal["sync", "async"]
    supported_answer_types: frozenset[str]
    min_options_per_question: int
    token_counter: TokenCounter | None

    def __post_init__(self) -> None:
        _validate_route_identity(self)
        _validate_route_admission(self)
        answer_types = _validated_answer_types(self.supported_answer_types)
        object.__setattr__(self, "supported_answer_types", answer_types)
        _validate_route_minimum(self.min_options_per_question, answer_types)
        if not callable(self.token_counter):
            raise DecisionModelContractError("route token counter is invalid")


class LiteLLMDecisionAdapter:
    """Translate bounded requests through one receiver-selected System One route."""

    permitted_uses_by_mode = {
        "sync": frozenset(
            {
                DecisionModelUse.WORKFLOW_DECISION,
                DecisionModelUse.CONTEXT_RETENTION,
            }
        ),
        "async": frozenset({DecisionModelUse.WORKFLOW_DECISION}),
    }

    def __init__(
        self,
        profile: DecisionModelProfile,
        route_profile: LiteLLMDecisionRouteProfile,
        *,
        _call: Callable[..., object] | None = None,
    ) -> None:
        if not isinstance(profile, DecisionModelProfile):
            raise DecisionModelContractError("decision model profile is invalid")
        if not isinstance(route_profile, LiteLLMDecisionRouteProfile):
            raise DecisionModelContractError("LiteLLM route profile is invalid")
        if route_profile.identity != profile.identity:
            raise DecisionModelContractError(
                "LiteLLM route identity does not match profile"
            )
        if route_profile.model != profile.identity.model_id:
            raise DecisionModelContractError(
                "LiteLLM route model does not match profile"
            )
        try:
            installed_version = version("litellm")
        except PackageNotFoundError as exc:
            raise DecisionModelContractError(
                "LiteLLM package version is unavailable"
            ) from exc
        if route_profile.litellm_version != installed_version:
            raise DecisionModelContractError(
                "LiteLLM route version does not match installed version"
            )
        if route_profile.min_options_per_question > profile.max_options_per_question:
            raise DecisionModelContractError(
                "route minimum option count exceeds profile maximum"
            )
        if _call is not None and not callable(_call):
            raise DecisionModelContractError("LiteLLM callable is invalid")

        self.identity = profile.identity
        self.permitted_uses = self.permitted_uses_by_mode[route_profile.call_mode]
        self._profile = profile
        self._route_profile = route_profile
        self._call = (
            _call
            if _call is not None
            else (
                litellm.systemone
                if route_profile.call_mode == "sync"
                else litellm.asystemone
            )
        )

    def build_request(self, request: DecisionModelRequest) -> dict[str, object]:
        """Validate and build the exact outbound model, state, and questions."""

        if not isinstance(request, DecisionModelRequest):
            raise DecisionModelContractError("decision request is invalid")
        validate_decision_request(request, self._profile)
        limits = request.execution_limits or DecisionExecutionLimits()
        questions = _build_questions(
            request, self._profile, self._route_profile, limits
        )
        state: dict[str, object] = {"context": request.context}
        payload: dict[str, object] = {
            "model": self._route_profile.model,
            "state": state,
            "questions": questions,
        }
        _validate_outbound_limits(
            payload,
            state,
            questions,
            self._profile,
            self._route_profile,
            limits,
        )
        return payload

    def decide(self, request: DecisionModelRequest) -> DecisionModelResult | Any:
        """Dispatch once and map the typed response to the DAR decision contract."""

        payload = self.build_request(request)
        if self._route_profile.call_mode == "async":
            return self._decide_async(request, payload)
        timeout = _remaining_timeout(request)
        response = _call_provider(self._call, _call_kwargs(payload, timeout))
        return _map_response(response, request, self._profile)

    async def _decide_async(
        self, request: DecisionModelRequest, payload: Mapping[str, object]
    ) -> DecisionModelResult:
        timeout = _remaining_timeout(request)
        response = await _call_provider_async(
            self._call, _call_kwargs(payload, timeout)
        )
        return _map_response(response, request, self._profile)


def _remaining_timeout(request: DecisionModelRequest) -> float | None:
    limits = request.execution_limits
    deadline = limits.deadline_monotonic if limits is not None else None
    if deadline is None:
        return None
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise DecisionModelContractError("decision deadline has expired")
    return remaining


def _call_kwargs(
    payload: Mapping[str, object], timeout: float | None
) -> dict[str, object]:
    kwargs = dict(payload)
    if timeout is not None:
        kwargs["timeout"] = timeout
    return kwargs


def _call_provider(call: Callable[..., object], kwargs: Mapping[str, object]) -> object:
    failed = False
    response: object = None
    try:
        response = call(**kwargs)
    except Exception:
        failed = True
    if failed:
        raise ModelExecutionError("LiteLLM decision call failed") from None
    return response


async def _call_provider_async(
    call: Callable[..., Any], kwargs: Mapping[str, object]
) -> object:
    failed = False
    response: object = None
    try:
        response = await call(**kwargs)
    except Exception:
        failed = True
    if failed:
        raise ModelExecutionError("LiteLLM decision call failed") from None
    return response


def _map_response(
    response: object,
    request: DecisionModelRequest,
    profile: DecisionModelProfile,
) -> DecisionModelResult:
    if not isinstance(response, DecisionsResponse):
        raise DecisionModelContractError("LiteLLM decision response is invalid")
    answers = response.answers
    question_ids = tuple(question.id for question in request.questions)
    if not isinstance(answers, Mapping) or set(answers) != set(question_ids):
        raise DecisionModelContractError("LiteLLM answer IDs do not match request")
    items = tuple(
        _map_answer(answers[question.id], request, question)
        for question in request.questions
    )
    return DecisionModelResult(profile.identity, items)


def _map_answer(
    answer: object,
    request: DecisionModelRequest,
    question: DecisionQuestion,
) -> DecisionModelResultItem:
    question_type = _question_type(request, question)
    if question_type == "choice":
        if not isinstance(answer, ChoiceAnswer) or answer.type != "choice":
            raise DecisionModelContractError("LiteLLM answer type does not match")
        if answer.choice not in {option.id for option in question.options}:
            raise DecisionModelContractError("LiteLLM choice is not a declared option")
        return DecisionModelResultItem(question_id=question.id, choice=answer.choice)

    if question_type == "noul":
        if not isinstance(answer, NoulAnswer) or answer.type != "noul":
            raise DecisionModelContractError("LiteLLM answer type does not match")
        yes_probability = _probability(answer.noul)
        values = {"yes": yes_probability, "no": 1.0 - yes_probability}
    else:
        if not isinstance(answer, ScoreAnswer) or answer.type != "score":
            raise DecisionModelContractError("LiteLLM answer type does not match")
        probabilities = answer.probabilities
        expected_keys = {str(index) for index in range(len(question.options))}
        if (
            not isinstance(probabilities, Mapping)
            or set(probabilities) != expected_keys
        ):
            raise DecisionModelContractError("LiteLLM score indexes are invalid")
        ordered = tuple(
            _probability(probabilities[str(i)]) for i in range(len(question.options))
        )
        if not math.isclose(sum(ordered), 1.0, rel_tol=0.0, abs_tol=1e-6):
            raise DecisionModelContractError("LiteLLM probabilities do not sum to one")
        values = {
            option.id: ordered[index] for index, option in enumerate(question.options)
        }

    scores = tuple(
        DecisionModelScore(option_id=option.id, value=values[option.id])
        for option in question.options
    )
    return DecisionModelResultItem(
        question_id=question.id,
        scores=scores,
        score_semantics=DecisionScoreSemantics.PROBABILITY,
    )


def _probability(value: object) -> float:
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        or not 0.0 <= value <= 1.0
    ):
        raise DecisionModelContractError("LiteLLM probability is invalid")
    return float(value)


def create_litellm_decision_adapter(
    profile: DecisionModelProfile,
    route_profile: LiteLLMDecisionRouteProfile,
) -> LiteLLMDecisionAdapter:
    """Bind the direct synchronous or asynchronous LiteLLM System One call."""

    return LiteLLMDecisionAdapter(profile, route_profile)


def _validate_route_identity(route: LiteLLMDecisionRouteProfile) -> None:
    if not isinstance(route.identity, DecisionModelIdentity):
        raise DecisionModelContractError("route identity is invalid")
    if (
        not isinstance(route.model, str)
        or not route.model.strip()
        or route.model != route.identity.model_id
    ):
        raise DecisionModelContractError("route model does not match identity")
    if not isinstance(route.litellm_version, str) or not route.litellm_version.strip():
        raise DecisionModelContractError("LiteLLM version is invalid")
    if not isinstance(route.call_mode, str) or route.call_mode not in {"sync", "async"}:
        raise DecisionModelContractError("route call mode is invalid")


def _validate_route_admission(route: LiteLLMDecisionRouteProfile) -> None:
    if route.admission_state != "verified":
        raise DecisionModelContractError("route admission is not verified")
    if (
        not isinstance(route.compatibility_evidence_id, str)
        or not route.compatibility_evidence_id.strip()
    ):
        raise DecisionModelContractError("compatibility evidence ID is invalid")


def _validated_answer_types(value: Iterable[str]) -> frozenset[str]:
    try:
        answer_types = frozenset(value)
    except TypeError as exc:
        raise DecisionModelContractError("route answer types are invalid") from exc
    if not answer_types or not answer_types <= _ANSWER_TYPES:
        raise DecisionModelContractError("route answer types are invalid")
    return answer_types


def _validate_route_minimum(minimum: object, answer_types: frozenset[str]) -> None:
    if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 1:
        raise DecisionModelContractError("route minimum option count is invalid")
    maxima = {
        "choice": _SYSTEM_ONE_MAX_CHOICE_OPTIONS,
        "score": _SYSTEM_ONE_MAX_SCORE_LEVELS,
        "noul": 2,
    }
    if minimum > min(maxima[answer_type] for answer_type in answer_types):
        raise DecisionModelContractError(
            "route minimum option count exceeds System One maximum"
        )


def _build_questions(
    request: DecisionModelRequest,
    profile: DecisionModelProfile,
    route: LiteLLMDecisionRouteProfile,
    limits: DecisionExecutionLimits,
) -> dict[str, dict[str, object]]:
    maximum = min(
        profile.max_questions,
        limits.max_questions or profile.max_questions,
        _SYSTEM_ONE_MAX_QUESTIONS,
    )
    if len(request.questions) > maximum:
        raise DecisionModelContractError("question count exceeds System One limit")
    return {
        question.id: _build_question(question, request, profile, route, limits)
        for question in request.questions
    }


def _build_question(
    question: DecisionQuestion,
    request: DecisionModelRequest,
    profile: DecisionModelProfile,
    route: LiteLLMDecisionRouteProfile,
    limits: DecisionExecutionLimits,
) -> dict[str, object]:
    question_type = _question_type(request, question)
    if question_type not in route.supported_answer_types:
        raise DecisionModelContractError(
            "route does not support the required answer type"
        )
    protocol_maximum = {
        "choice": _SYSTEM_ONE_MAX_CHOICE_OPTIONS,
        "score": _SYSTEM_ONE_MAX_SCORE_LEVELS,
        "noul": 2,
    }[question_type]
    maximum = min(
        profile.max_options_per_question,
        limits.max_options_per_question or profile.max_options_per_question,
        protocol_maximum,
    )
    option_count = len(question.options)
    if option_count > maximum:
        raise DecisionModelContractError("option count exceeds limit")
    if option_count < route.min_options_per_question:
        raise DecisionModelContractError("option count is below route minimum")
    return _question_mapping(question, question_type)


def _validate_outbound_limits(
    payload: Mapping[str, object],
    state: Mapping[str, object],
    questions: Mapping[str, object],
    profile: DecisionModelProfile,
    route: LiteLLMDecisionRouteProfile,
    limits: DecisionExecutionLimits,
) -> None:
    byte_limit = min(
        profile.max_input_bytes,
        limits.max_input_bytes or profile.max_input_bytes,
    )
    if len(_canonical_json(payload)) > byte_limit:
        raise DecisionModelContractError("outbound input bytes exceed limit")
    token_counter = route.token_counter
    if not callable(token_counter):
        raise DecisionModelContractError("route token counter is invalid")
    try:
        token_count = token_counter(route.model, state, questions)
    except Exception:
        raise DecisionModelContractError("route token counter failed") from None
    if (
        not isinstance(token_count, int)
        or isinstance(token_count, bool)
        or token_count < 0
    ):
        raise DecisionModelContractError("route token count is invalid")
    token_limit = min(
        profile.max_input_tokens,
        limits.max_input_tokens or profile.max_input_tokens,
    )
    if token_count > token_limit:
        raise DecisionModelContractError("outbound input tokens exceed limit")


def _question_type(
    request: DecisionModelRequest, question: DecisionQuestion
) -> Literal["choice", "score", "noul"]:
    if request.mode is DecisionMode.CHOICE:
        return "choice"
    if {option.id for option in question.options} == {"yes", "no"}:
        return "noul"
    return "score"


def _question_mapping(
    question: DecisionQuestion, question_type: Literal["choice", "score", "noul"]
) -> dict[str, object]:
    if question_type == "choice":
        criteria: object = {
            option.id: option.label or option.id for option in question.options
        }
    elif question_type == "noul":
        criteria = {
            "true": next(
                option.label or option.id
                for option in question.options
                if option.id == "yes"
            ),
            "false": next(
                option.label or option.id
                for option in question.options
                if option.id == "no"
            ),
        }
    else:
        criteria = [option.label or option.id for option in question.options]
    return {
        "type": question_type,
        "instructions": question.text,
        "criteria": criteria,
    }


def _canonical_json(value: Any) -> bytes:
    try:
        return json.dumps(
            value,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, OverflowError) as exc:
        raise DecisionModelContractError(
            "outbound request is not JSON-compatible"
        ) from exc
