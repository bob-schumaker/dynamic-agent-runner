# LiteLLM Decision Model Adapter

## Metadata

- Feature slug: `litellm-decision-model-adapter`
- Mode: guided
- Status: implemented and validated; D3-Lite and Perplexity route admission
  remains unverified
- Component disposition: one coherent integration at DAR's existing typed
  decision-adapter boundary
- Related specifications:
  - `specs/decision-model-support/spec.md` — authoritative decision request,
    profile, result, and use semantics
  - `specs/litellm-provider-adapter/spec.md` — existing LiteLLM chat transport;
    this feature uses LiteLLM's distinct decision API
  - `specs/workflow-locked-inference-callback/spec.md` — separate sealed
    `model.generate.v1` callback, outside this feature
- LiteLLM constraint: `>=1.106.3,<1.107.0`; the lockfile resolves `1.106.3`.

## Objective

Add an opt-in DAR adapter that sends the existing bounded decision request
through LiteLLM's typed decision API and returns DAR's validated decision
result. Provider and model selection remain receiver-owned configuration, so a
new LiteLLM-supported decision provider does not require provider-specific code
in DAR.

## Users and Context

- **Users:** DAR hosts and callers that need typed choice or score decisions
  from a remote or locally served model supported by LiteLLM.
- **Current problem:** DAR has a provider-neutral decision contract and
  provider-specific local adapters, while its existing LiteLLM integration
  handles chat-completion generation rather than typed decisions.
- **Relevant terms:** `DecisionModelAdapter`, `DecisionModelProfile`,
  `DecisionModelRequest`, `DecisionModelResult`, LiteLLM Decisions API, and
  System One.

## Requirements

- **MUST** implement the existing `DecisionModelAdapter` contract; do not add a
  parallel decision protocol or change workflow decision-node semantics.
- **MUST** use LiteLLM's direct Python decision API with one exact
  receiver-configured model identity. Use the injected synchronous
  `litellm.systemone` or asynchronous `litellm.asystemone` callable; do not
  require a LiteLLM proxy service.
- **MUST** pass the request context as a JSON object under System One `state`
  key `context`, preserving its JSON value. Send questions as a mapping keyed
  by each stable `DecisionQuestion.id`, with `instructions` set to its text.
- **MUST** serialize choice questions as `type: choice` with `criteria` mapping
  each stable option ID to its non-empty label, or to its ID when the label is
  empty. Accept only a `type: choice` answer whose `choice` is a declared
  option ID; do not use its `confidence` or optional probabilities as scores.
- **MUST** serialize non-yes/no score questions as `type: score` with a
  `criteria` list of option labels (or IDs when labels are empty) in request
  order. Accept only a `type: score` answer whose `probabilities` mapping has
  exactly the string index keys `0` through `N-1`, finite numeric values in
  `[0, 1]`, and a sum of one within DAR's existing tolerance. Map those values
  to option IDs by request order. Do not use the raw `score`, `confidence`, or
  `legend` as DAR scores.
- **MUST** serialize a score question as `type: noul` only when its exact option
  ID set is `{yes, no}` on a `DecisionMode.SCORES` request. Map `yes` and `no`
  labels (or IDs when empty) to the native `true` and `false` criteria. Accept
  only a `type: noul` answer with a finite `noul` probability in `[0, 1]`; map
  it to `yes` and its complement to `no`, then emit both values in the
  request's declared option order.
- **MUST** require the response `answers` mapping to contain exactly one
  answer for every requested question ID and no unknown IDs. Preserve request
  order in the DAR result; malformed or mismatched answer types fail closed.
- **MUST** enforce request limits before calling LiteLLM. Enforce both the
  canonical UTF-8 JSON byte size of the exact outbound `model`, `state`, and
  `questions` payload and a receiver-bound, exact-profile tokenizer count of
  its `state` and `questions` content for that model. Fail closed if the token
  counter is absent, fails, or reports a count above the tighter profile/host
  limit. Apply the profile and host limits as well as System One's maximum of
  128 questions, 255 choice labels, and 10 score levels. Exact-profile
  admission must also bind any route-specific request-shape limits, including
  minimum option counts not represented by `DecisionModelProfile`; the adapter
  enforces those limits before dispatch.
- **MUST** enforce the selected profile's supported modes, permitted uses, and
  result limits before accepting a result. The request cannot select or change
  the model, provider, endpoint, credentials, or fallback behavior.
- **MUST** pass the remaining monotonic execution deadline as LiteLLM's
  `timeout` when a deadline is present, and fail before dispatch if it has
  expired. DAR's executor performs cancellation checks before and after the
  adapter call; asynchronous calls must propagate task cancellation. A
  synchronous call cannot be interrupted in flight by DAR cancellation and
  must return no result if cancellation is observed after it completes.
- **MUST** use LiteLLM's configured credential mechanisms without exposing
  credentials in adapter identity, representations, traces, exceptions, or
  results. Translate transport and provider errors to redacted DAR-owned
  failures.
- **MUST NOT** add provider-specific branches for Perplexity, vLLM Semantic
  Router, or other model vendors to DAR's generic adapter. Provider-specific
  model names and endpoints belong in receiver configuration and compatibility
  evidence.
- **SHOULD** make the LiteLLM decision callable injectable so unit tests can
  verify request and response translation without network access.
- **WON'T** replace or modify the existing LiteLLM chat-completion adapter,
  implement the separate sealed `model.generate.v1` callback, add model
  downloads, or make any decision model a default.

## Acceptance Criteria

- [x] Given choice questions with empty or non-empty labels, the fake callable
  receives the exact `state` and question mapping; valid `choice` answers map
  back to stable option IDs in request order.
- [x] Given score questions, only a complete finite `probabilities` mapping
  with exact index keys and valid sum becomes ordered DAR probability scores;
  scalar `score`, `confidence`, and `legend` values are ignored.
- [x] Given score questions with exact option IDs `yes` and `no` in either
  order, the request uses `noul`; its true probability and complement map to
  the correct ordered DAR pair. Other option IDs never use `noul`.
- [x] Given missing, unknown, or mismatched answer IDs/types, malformed
  probabilities, an unsupported mode, or a provider error, the adapter fails
  closed without a partial result or alternate model/provider.
- [x] Given requests over byte, token, question, option, or provider/profile
  limits recorded by the exact profile, no LiteLLM callable is invoked. Missing
  or failing token counters also fail before invocation. If an upstream route
  still rejects a dispatched request, the error is redacted and no fallback is
  selected.
- [x] Given a remaining execution deadline, the callable receives that timeout;
  an expired deadline fails before invocation. Async cancellation propagates,
  and a synchronous result is discarded if cancellation is observed afterward.
- [x] Fake-callable tests cover request and answer mapping, exact model
  selection, all limits, deadline/cancellation behavior, error redaction, and
  no fallback. Unit tests make no live model or LiteLLM proxy calls.
- [x] The adapter works with the locked LiteLLM `1.106.3` direct decision API;
  `poetry check --lock` and the focused decision-adapter tests pass.
- [x] A compatibility record identifies which configured LiteLLM model routes
  were verified, including exact model string, LiteLLM version, supported
  modes, raw response shapes, and route-specific limits. An unverified route is
  not admitted for use. D3-Lite and Perplexity's `pplx-decider-v1-27b` are
  initial candidates; live calls require separate credentials and explicit
  approval.

## Boundaries and Assumptions

- DAR's existing decision contract remains the authority for request shape,
  profile identity, permitted uses, score validation, abstention, and result
  validation.
- LiteLLM `1.106.3` is the current implementation baseline under the
  `>=1.106.3,<1.107.0` dependency constraint. Later dependency changes require
  rechecking the direct SDK decision methods and provider behavior. LiteLLM
  `1.107.0` is excluded because its maintainers reported that release as
  compromised.
- “Generic” means one DAR translation layer over LiteLLM's typed decision API.
  It does not claim that every LiteLLM provider or model implements every DAR
  mode. A model/profile is usable only after its mode and response shape are
  verified.
- The LiteLLM SDK exposes `answers` as a mapping, not the raw JSON object-member
  stream. The adapter validates mapping cardinality and exact IDs; duplicate
  raw JSON member detection is outside the SDK response contract. Duplicate
  answer entries surfaced by the SDK or DAR result validation fail closed.
- LiteLLM `1.106.3`'s typed probability fields coerce JSON booleans to floats.
  The adapter can validate only the typed values it receives; raw-wire boolean
  validation is outside the direct SDK boundary. Tests must not require the
  adapter to distinguish a coerced boolean from a numeric float.
- This spec covers DAR's `DecisionModelAdapter` path only. It does not cover
  sealed workflow-package inference through `LockedInferenceProvider`.

## Validation

- Follow TDD: add the focused fake-callable adapter tests first, confirm they
  fail against the missing adapter, then implement and rerun them.
- Targeted: `poetry run pytest tests/test_litellm_decision_adapter.py -q`;
  acceptance cases use fake LiteLLM callables plus existing decision contract
  and workflow decision tests.
- Final: `poetry run pytest -q` and `poetry check --lock`; no live provider
  tests in the unit suite.
- Live compatibility checks for D3-Lite or PPLX are separate, credentialed
  operations and are not implied by this spec.

## External References

- [LiteLLM decision API and supported providers](https://docs.litellm.ai/docs/decisions)
- [LiteLLM decision provider matrix](https://docs.litellm.ai/docs/decisions/providers)
- [LiteLLM System One request and response format](https://docs.litellm.ai/docs/decisions/systemone_format)
- [LiteLLM Python SDK decision methods](https://docs.litellm.ai/docs/decisions/sdk)
- [LiteLLM 1.104.2 Decisions API release notes](https://docs.litellm.ai/release_notes/v1.104.2/v1-104-2)
- [LiteLLM 1.107.0 incident report](https://docs.litellm.ai/blog/security-incident-oct-21-2026)
