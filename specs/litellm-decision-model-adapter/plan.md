# LiteLLM Decision Model Adapter Implementation Plan

Status: Approved for implementation planning

## Spec Trace

- Spec: `specs/litellm-decision-model-adapter/spec.md`
- Related contracts:
  - `specs/decision-model-support/spec.md`
  - `specs/litellm-provider-adapter/spec.md`
- Guardrails: `AGENTS.md` and `AGENTS.local.md`
- Constitution: none; repository guardrails and the approved feature spec apply

## Technical Summary

Add one LiteLLM System One adapter at DAR's existing typed decision-model
boundary. The adapter will translate the request into the direct LiteLLM SDK
shape, enforce exact receiver-configured model/profile constraints before the
call, translate the typed response back to DAR results, and redact SDK/provider
failures. It will not change the generic decision contract or executor.

Bind the adapter to the existing `DecisionModelProfile` and one immutable
`LiteLLMDecisionRouteProfile`. That receiver-created route profile carries the
exact model string, installed LiteLLM version, receiver-attested verified
compatibility evidence ID, supported answer types, the minimum option count,
and the receiver-bound tokenizer. The adapter rejects a missing or
non-verified attestation, identity or version mismatches, invalid bounds, and
unsupported modes before dispatch. The receiver is the trust boundary for the
truth of its compatibility evidence;
DAR validates the binding and enforces its declared limits but cannot prove
that an external provider claim is true. The evidence ID is an opaque,
receiver-owned attestation reference with no uniqueness guarantee; DAR does
not check its membership in `compatibility.md` or a runtime registry. That
Markdown file is audit evidence, not runtime admission authority.

The route profile selects exactly one call mode, sync or async. A sync adapter
may advertise workflow-decision and context-retention uses; an async adapter
advertises workflow-decision only because the existing context-retention
scorer rejects awaitable results. The receiver's `DecisionModelBinding` still
controls which advertised uses are permitted. Production callables are the
direct LiteLLM `systemone` or `asystemone` entrypoint matching the selected
mode; callable injection is a trusted test seam. The adapter makes one call
with the configured exact model and does not retry, route, or fall back.

## Current State

- `DecisionModelBinding` already binds an adapter to a profile identity and
  checks adapter-declared permitted uses.
- `validate_decision_request` measures DAR's request representation, not the
  distinct System One payload; the adapter must measure its own outbound
  payload.
- The workflow executor checks decision lifecycle before and after adapter
  execution, awaits async results in async workflows, and rejects awaitable
  results in sync workflows. The context-retention scorer rejects awaitables.
- `validate_decision_result` checks exact result identity/order, score order and
  probability range/sum, and result byte limits after the adapter returns.
- The lockfile resolves LiteLLM `1.106.3`.

## Affected Areas

- `src/dynamic_agent_runner/workflow_host/litellm_decision_adapter.py` — direct
  System One request/response translation, limits, deadline handling, and
  redacted error boundary.
- `tests/test_litellm_decision_adapter.py` — fake sync/async callables,
  tokenizer, route limits, and typed response cases; no live provider calls.
- `specs/litellm-decision-model-adapter/compatibility.md` — exact route/version
  compatibility evidence and admission state for verified and candidate
  routes.
- `specs/litellm-decision-model-adapter/validation.md` — exact implementation
  and test evidence after the feature is implemented.
- `specs/litellm-decision-model-adapter/spec.md` — update feature status at
  implementation completion; change specification behavior only if drift
  requires approval.
- `specs/README.md` — update the feature-index status at implementation
  completion.

## Architecture and Data Flow

1. The executor builds and validates the existing `DecisionModelRequest` and
   invokes the selected `DecisionModelAdapter` as it does today.
2. Adapter construction validates that the receiver-created route profile is
   marked verified, has a non-empty opaque compatibility evidence ID, and has
   an identity equal to `DecisionModelProfile.identity`. Its model string must
   equal both identities' `model_id`, and its recorded LiteLLM version must
   equal the installed version. It also validates the route minimum. Missing
   or non-verified attestation, identity/version mismatch, or invalid bounds
   cannot produce a usable adapter; DAR does not look up the evidence ID.
3. The adapter checks the request mode against
   `DecisionModelProfile.supported_modes` and the required answer shape against
   `LiteLLMDecisionRouteProfile.supported_answer_types`, then builds `state` as
   `{"context": request.context}` and `questions` as the stable-ID mapping
   specified below. If a yes/no score request requires `noul` and the route
   does not admit that answer type, reject before dispatch.
4. It canonicalizes exactly `{"model": model, "state": state, "questions":
   questions}` with the same JSON rules used by DAR's decision contract:
   `ensure_ascii=True`, `allow_nan=False`, sorted keys, compact separators,
   UTF-8 encoding. It rejects a byte count above the minimum of profile and
   host limits. It calls the bound tokenizer with that exact model, `state`,
   and `questions`; a missing counter, raised error, invalid count, or count
   above the minimum profile/host token limit fails before
   dispatch. The count must be a nonnegative integer, excluding booleans.
5. Before dispatch it also enforces the route minimum and effective maxima:
   question count is bounded by profile and host limits and System One's 128;
   choice options by profile and host limits and System One's 255; score
   levels by profile and host limits and System One's 10. The route profile
   supplies the minimum option count not represented by
   `DecisionModelProfile`; reject at construction if it exceeds the profile or
   protocol maximum, and reject a request if a stricter host maximum falls
   below it.
6. If the deadline is present, the adapter computes its remaining monotonic
   duration immediately before dispatch, rejects an expired deadline, and
   passes the positive duration as LiteLLM's `timeout`. Async calls await only
   `asystemone`; task cancellation propagates uncaught. Sync calls invoke only
   `systemone` and cannot be interrupted in flight. The existing executor's
   post-call lifecycle check discards a completed sync result if cancellation
   or deadline expiry is observed, before result validation or routing.
7. The adapter validates exact answer IDs and types. Choice answers must name
   a declared option ID. Score answers must contain exactly the string index
   keys `0` through `N-1`; each value must be finite and in `[0, 1]`, and the
   values must sum to one with absolute tolerance `1e-6`. `noul` is accepted
   only for score mode with exact option IDs `{yes, no}`; its finite value in
   `[0, 1]` maps to `yes`, with `1 - noul` mapped to `no`. The expected answer
   type must be admitted in the route profile. All score results preserve
   request option order and use `PROBABILITY` semantics. Existing executor
   validation then enforces result identity, exact question order, score
   invariants, and result byte limits.
8. Only exceptions raised by a LiteLLM callable are translated to the existing
   DAR-owned `ModelExecutionError` with a fixed redacted message and no chained
   SDK exception. Do not catch `BaseException`; cancellation and process-level
   exceptions propagate. Invalid request/configuration/typed answer failures
   use `DecisionModelContractError`. No partial result is returned.

The model/provider boundary is an anticorruption layer: LiteLLM's System One
types are translated at this adapter, while DAR's decision contract remains
authoritative. The adapter is a single-request transaction; it introduces no
new persistence, executor lifecycle, or model-selection behavior.

## Domain and Integration Boundaries

- Owner: DAR owns the provider-neutral decision contract; LiteLLM owns the
  System One SDK contract; the receiver owns exact model, credentials,
  tokenizer, and route compatibility configuration.
- Context relationship: anticorruption layer at the existing adapter boundary.
- Model translation: explicit bidirectional translation between
  `DecisionModelRequest`/`DecisionModelResult` and LiteLLM System One typed
  request/response objects.
- Tactical pattern: one stateless adapter call; no richer domain model or
  executor changes are needed.
- Domain assumption: a route is usable only when exact model identity, SDK
  version, response shape, modes, and route limits are evidenced. Candidate
  names alone do not admit a route.

## Data Model

- No persistent entities or migrations.
- Add an immutable `LiteLLMDecisionRouteProfile` configuration in the adapter
  module with: `identity`, exact `model`, installed `litellm_version`,
  `admission_state`, non-empty opaque `compatibility_evidence_id`, `call_mode`,
  `supported_answer_types`, `min_options_per_question`, and `token_counter`.
  Require `admission_state == "verified"`, a positive minimum option count,
  identity/model and installed-version equality at adapter construction, and a
  minimum that does not exceed the applicable profile or System One maxima.
- Use `DecisionModelProfile.supported_modes` and its input byte, token,
  question, option, and result limits as the exact model-profile maxima; use
  `DecisionExecutionLimits` for stricter per-request maxima. Intersect those
  with System One's protocol maxima (128 questions, 255 choice options, 10
  score levels). Do not duplicate these values in the route profile.
- Require exactly one callable matching `call_mode`: `systemone` for sync or
  `asystemone` for async. Both modes support `WORKFLOW_DECISION`; only the sync
  mode may advertise `CONTEXT_RETENTION`. The binding's permitted-use set must
  remain a subset of the adapter's advertised uses.
- The `token_counter` callable accepts the exact `model`, `state`, and
  `questions` values and returns a nonnegative integer token count; reject
  booleans, negative values, missing counters, and counter exceptions before
  dispatch.
- `supported_answer_types` is a non-empty subset of `choice`, `score`, and
  `noul`. The route's compatibility evidence attests which response shapes
  are supported. `DecisionModelProfile.supported_modes` governs DAR modes.
  Reject a request whose expected mode or answer type is not admitted;
  validate the answer type again on response.
- The production factory binds the imported LiteLLM `systemone` or
  `asystemone` function itself and does not accept receiver-supplied wrappers.
  Callable injection is confined to the adapter's unit-test seam; callable
  provenance is not treated as a runtime-verifiable property.
- At dispatch, enforce each maximum as the minimum of the applicable profile,
  host, and System One limits. Enforce the route minimum independently.
- The compatibility record's evidence ID is copied into the receiver-created
  route profile. The adapter checks only that the reference is non-empty and
  the receiver marked the route verified; it does not check membership in a
  file or registry. The receiver remains responsible for the factual accuracy
  of that attestation. DAR does not parse a Markdown file or claim to
  independently verify provider behavior at runtime.
- Store no credentials. LiteLLM's configured credential mechanisms remain the
  only credential source. Do not copy secrets into adapter state, identity,
  representations, traces, errors, or results.

## Contracts

- DAR input: existing `DecisionModelRequest`; existing profile and execution
  limits remain authoritative.
- LiteLLM input: one exact receiver-selected `model`; JSON context under
  `state["context"]`; question mapping keyed by stable question IDs. Every
  question uses `instructions: question.text` plus the mode-specific shape:

  | DAR request | System One question shape |
  | --- | --- |
  | `CHOICE` | `type: "choice"`; `criteria` maps each option ID to its non-empty label or the ID when empty |
  | `SCORES` with exact option IDs `{yes, no}` | `type: "noul"`; `criteria.true` is the yes label/ID and `criteria.false` is the no label/ID |
  | Other `SCORES` | `type: "score"`; `criteria` is the request-ordered list of option labels or IDs when labels are empty |

- Response mapping:

  | DAR request | Required System One answer | DAR result |
  | --- | --- | --- |
  | `CHOICE` | `type == "choice"`; `choice` equals a declared option ID | Same choice ID; ignore confidence and optional probabilities |
  | `SCORES`, IDs other than exact `{yes, no}` | `type == "score"`; probability keys exactly `"0"` through `"N-1"`; finite values in `[0, 1]`; sum within absolute tolerance `1e-6` of one | Map index `i` to the request's option at index `i`, preserving order; ignore scalar score, confidence, and legend |
  | `SCORES`, exact IDs `{yes, no}` | `type == "noul"`; finite `noul` value in `[0, 1]` | `yes = noul`; `no = 1 - noul`; emit in request order |

- Every response has exactly the requested question IDs, with no missing or
  extra answers. Any answer type inconsistent with the request fails closed.
- DAR output: existing `DecisionModelResult`, with the profile identity and
  choice or ordered probability scores validated by the existing contract.
- Errors: invalid request/route/typed answer raises
  `DecisionModelContractError`; a LiteLLM callable failure raises
  `ModelExecutionError("LiteLLM decision call failed")` without preserving
  the original exception text or chain. Async cancellation propagates; sync
  cancellation/deadline is surfaced by the executor's post-call lifecycle
  check. No fallback or partial result.
- Compatibility: remain on LiteLLM `>=1.106.3,<1.107.0`; `poetry.lock`
  currently resolves `1.106.3`. Record exact route evidence separately; do not
  imply D3-Lite or PPLX support without route verification.

## Verification Strategy

| Requirement | Test/Check | Command |
| --- | --- | --- |
| Request and response translation, including choice, indexed scores, and `noul` order | Fake-callable focused tests | `poetry run pytest tests/test_litellm_decision_adapter.py -q` |
| Verified-attestation state, identity/version mismatch, empty evidence ID, missing tokenizer, invalid limits, and permitted-use rejection | Route-profile construction tests | `poetry run pytest tests/test_litellm_decision_adapter.py -q` |
| Exact canonical bytes, profile/host/route-minimum composition, System One maxima, and no dispatch on invalid requests | Fake-callable and fake-tokenizer tests | `poetry run pytest tests/test_litellm_decision_adapter.py -q` |
| Answer cardinality/types, exact index keys, finite range/sum tolerance, choice IDs, and `noul` complements/order | Typed-response matrix tests | `poetry run pytest tests/test_litellm_decision_adapter.py -q` |
| Deadline timeout, async cancellation propagation, and sync post-call lifecycle rejection | Fake callable adapter tests plus existing executor lifecycle tests | `poetry run pytest tests/test_litellm_decision_adapter.py tests/test_executor.py -q` |
| SDK exception redaction, no exception-chain leakage, and one-call/no-fallback behavior | Fake provider-error tests | `poetry run pytest tests/test_litellm_decision_adapter.py -q` |
| No regressions across decision consumers | Full unit suite | `poetry run pytest -q` |
| Locked dependency consistency | Poetry lock check | `poetry check --lock` |
| Source and test lint | Ruff | `poetry run ruff check src tests` |
| Patch hygiene | Diff whitespace check | `git diff --check` |

### Requirement Traceability

| Approved spec requirement | Plan component | Verification |
| --- | --- | --- |
| Direct sync/async System One call with receiver-owned exact model | Route profile and Architecture steps 2, 6 | Admission and exact-call-argument tests |
| Context/question serialization and choice mapping | Architecture steps 3, 7; Contracts response table | Fake-callable request/choice tests |
| Score and `noul` criteria, validation, and mapping | Architecture step 7; Contracts response table | Exact-key, range, sum, complement, and ordering tests |
| Exact answer IDs and request-order output | Architecture step 7; Contracts | Missing/extra-ID and order tests |
| Byte/token/protocol/profile/host limits and route minimum before dispatch | Architecture steps 4–5; Data Model | Boundary tests assert no call on rejection |
| Supported modes/uses and result limits | Technical Summary; Data Model; existing executor validation | Binding tests and executor regression tests |
| Deadline and cancellation behavior | Architecture step 6 | Timeout, cancellation, and post-call lifecycle tests |
| Redacted failures, credentials, and no fallback | Architecture step 8; Contracts | Error redaction and exactly-one-call tests |
| Exact route compatibility and receiver-attested route admission | Route profile; `compatibility.md` | Verified/empty-evidence construction tests; compatibility record review |

Implementation follows the repository TDD rule: add the focused tests first,
observe the expected failure against the missing adapter, then implement and
rerun the focused tests. Provider compatibility calls are separate credentialed
work and are not part of unit-test verification.

## Risks and Mitigations

| Risk | Trigger / impact | Owner | Mitigation |
| --- | --- | --- | --- |
| LiteLLM typed SDK behavior changes | A dependency update can change request/response types | DAR maintainers | Keep the current version constraint; compatibility evidence names the exact SDK version; rerun focused tests on upgrades. |
| Provider routes differ in shape or response behavior | A valid SDK request can be rejected or misinterpreted | Receiver | Bind exact route limits and evidence ID; do not create a verified route profile until compatibility is demonstrated. |
| Route configuration is falsely marked verified | An unsupported route may dispatch despite locally consistent fields | Receiver | Treat receiver configuration as a trust boundary; require evidence ID and documented owner review; do not claim DAR can independently prove provider facts. |
| Tokenizer does not match the selected route/model | Input can be undercounted | Receiver | Bind the exact-profile tokenizer; verify its evidence alongside the route; missing/failing counters reject before dispatch. |
| SDK hides raw-wire details or coerces values | Duplicate members and wire booleans may be invisible after parsing | LiteLLM SDK boundary | Validate all typed values available and state raw-wire limits from the spec; do not claim checks of discarded wire data. |
| Sync provider call ignores its timeout | The call can outlast the DAR deadline | DAR executor / receiver | Pass remaining time as timeout; document that it is not preemptive; executor's post-call lifecycle check rejects the completed result. |
| Provider exception contains sensitive input or credentials | Error details may leak | DAR adapter | Catch only exceptions from the SDK call and raise fixed-message `ModelExecutionError` without chained cause; never catch `BaseException`. |

## Rejected Alternatives

- Add provider-specific branches to DAR for D3-Lite, PPLX, or other vendors —
  rejected because route selection and compatibility belong to receiver
  configuration behind LiteLLM's generic decision API.
- Change `DecisionModelProfile` or executor request construction for this
  integration — rejected because the existing adapter boundary can enforce the
  LiteLLM-specific token count and route shape without changing generic
  decision semantics.
- Add provider-specific route verification code to DAR — rejected because
  receivers own live credentials and route evidence; DAR validates the
  receiver's immutable exact-profile admission binding.
- Use the existing LiteLLM chat-completion adapter — rejected because it does
  not implement LiteLLM's distinct typed Decisions API.
- Treat candidate provider names as admitted routes — rejected because the
  spec requires exact model/version/response/limit evidence before use.

## Plan Approval

- Status: approved
- Notes: the user approved the plan on 2026-10-25 after the Council review
  cleared its findings. Task slicing is the active phase and remains subject to
  the guided Task Gate.
