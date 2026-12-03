# LiteLLM Decision Model Adapter Tasks

Status: Approved; ready to execute under the stated gates

## Prerequisites

- Spec: `spec.md` — approved
- Plan: `plan.md` — approved
- Data model: none
- Contracts: defined in `spec.md` and `plan.md`

## Cited Inputs

- `src/dynamic_agent_runner/decision_models.py` — Purpose: existing decision
  profile, request, result, binding, and validation contracts — Status:
  `inspected`
- `src/dynamic_agent_runner/executor.py` — Purpose: existing sync/async
  invocation, lifecycle, result-validation, and deadline behavior — Status:
  `inspected`
- `src/dynamic_agent_runner/context_compaction.py` — Purpose: confirm async
  decision adapters are not accepted for context retention — Status:
  `inspected`
- `src/dynamic_agent_runner/workflow_host/julia1_decision_adapter.py` — Purpose:
  existing typed decision translation pattern — Status: `inspected`
- `tests/test_julia1_decision_adapter.py` — Purpose: focused fake-backed
  adapter-test pattern — Status: `inspected`
- `tests/test_executor.py` — Purpose: workflow invocation and lifecycle
  regression surface — Status: `inspected`
- `pyproject.toml` and `poetry.lock` — Purpose: LiteLLM constraint and locked
  SDK version — Status: `inspected`

## Task List

- [x] T001 [tests] Add RED tests for route admission and pre-dispatch request
  construction in `tests/test_litellm_decision_adapter.py`.
  - Spec: exact receiver-owned model, context/question serialization, byte and
    token limits, route minima, protocol maxima, and pre-dispatch rejection
  - Plan: Architecture and Data Flow steps 2–5; Contracts request shapes
  - Files/components: `tests/test_litellm_decision_adapter.py`,
    `LiteLLMDecisionRouteProfile`, `LiteLLMDecisionAdapter`
  - Domain context: preserve stable IDs and request order; bind route facts to
    the exact `DecisionModelProfile`; use fake callables and token counters
  - Depends on: none
  - Validation: `poetry run pytest tests/test_litellm_decision_adapter.py -q`
    — RED observed: collection fails with `ModuleNotFoundError` for
    `litellm_decision_adapter`, as expected before T003; this is not a
    behavioral assertion failure
  - Evidence: tests assert route identity/version/attestation checks, direct
    factory binding, pure outbound-shape and byte/token checks, effective
    maxima/minimums, supported mode/use checks, and pre-dispatch rejection.
    These tests do not require response mapping or a successful SDK call.

- [x] T002 [P] [docs] Create the route compatibility record at
  `specs/litellm-decision-model-adapter/compatibility.md`.
  - Spec: exact route compatibility record; unverified routes are not admitted
  - Plan: Affected Areas; Domain and Integration Boundaries; Risks and
    Mitigations
  - Files/components: `specs/litellm-decision-model-adapter/compatibility.md`
  - Domain context: the receiver owns route verification; DAR consumes an
    immutable attestation and does not establish provider compatibility
  - Depends on: none
  - Validation: manually compare fields and admission state with the approved
    spec; do not perform live provider calls
  - Evidence: the record distinguishes verified routes from candidates and
    records exact model string, LiteLLM version, supported modes/answer shapes,
    and route-specific bounds; D3-Lite and PPLX remain unverified unless
    separate compatibility evidence exists

- [x] T003 [implementation] Implement route admission and outbound request
  construction in
  `src/dynamic_agent_runner/workflow_host/litellm_decision_adapter.py`.
  - Spec: exact model, request serialization, limits, and supported route
    shapes
  - Plan: Technical Summary; Architecture and Data Flow steps 2–5; Data Model
  - Files/components: adapter module and `tests/test_litellm_decision_adapter.py`
  - Domain context: keep profile/host maxima authoritative and bind only
    route-specific answer types, minimum option count, and tokenizer to the
    receiver's exact profile
  - Depends on: T001
  - Validation: `poetry run pytest tests/test_litellm_decision_adapter.py -q`
    — passed; all 25 route-profile, factory, and pre-dispatch tests introduced
    by T001 are green
  - Evidence: the production factory binds the imported direct
    `litellm.systemone` or `litellm.asystemone` matching `call_mode`; it accepts
    no receiver-supplied wrapper. Fake injection is test-only. The pure
    outbound-request builder returns the exact model/state/questions payload;
    invalid requests fail before dispatch. Actual response-bearing dispatch is
    added with T005.

- [x] T004 [tests] Add RED dispatch and response-mapping tests in
  `tests/test_litellm_decision_adapter.py`.
  - Spec: exact answer IDs/types, choice mapping, indexed score validation,
    `noul` complement semantics, and request order
  - Plan: Architecture and Data Flow step 7; Contracts response mapping
  - Files/components: `tests/test_litellm_decision_adapter.py`,
    `LiteLLMDecisionAdapter`
  - Domain context: preserve option IDs and probability meaning; ignore
    confidence and scalar score fields
  - Depends on: T003
  - Validation:

    ```sh
    poetry run pytest tests/test_litellm_decision_adapter.py -q \
      -k 'choice_answer or score_answer or noul_answer or invalid_answer'
    ```

    — new response tests must fail before response mapping is implemented
  - Evidence: tests exercise a valid fake SDK dispatch and cover ordered
    choice/score/`noul` answers; they reject missing/extra IDs, mismatched
    types, undeclared choices, invalid index keys, non-finite/out-of-range
    values, and invalid sums. The selector ran against locked LiteLLM 1.106.3:
    12 tests failed as expected because `LiteLLMDecisionAdapter.decide` is not
    implemented yet; 25 unrelated T001-T003 tests were deselected.

- [x] T005 [implementation] Map typed System One answers to DAR results in
  `src/dynamic_agent_runner/workflow_host/litellm_decision_adapter.py`.
  - Spec: choice, indexed score, `noul`, exact answer IDs/types, and order
  - Plan: Architecture and Data Flow step 7; Contracts response mapping
  - Files/components: adapter module and `tests/test_litellm_decision_adapter.py`
  - Domain context: results retain the exact profile identity and request order;
    existing executor validation remains authoritative for result bounds
  - Depends on: T004
  - Validation:

    ```sh
    poetry run pytest tests/test_litellm_decision_adapter.py -q \
      -k 'choice_answer or score_answer or noul_answer or invalid_answer'
    ```

  - Evidence: the response-mapping test selection passes, including fail-closed
    malformed and mismatched responses. LiteLLM 1.106.3 overlay results:
    response selector 12 passed; full adapter file 37 passed. The sync/async
    dispatch paths each invoke the receiver-bound callable once; lifecycle
    deadlines and provider-error redaction remain T006/T007.

- [x] T006 [tests] Add RED tests for deadlines, cancellation, and provider
  errors in `tests/test_litellm_decision_adapter.py` and
  `tests/test_executor.py`.
  - Spec: remaining timeout, async cancellation propagation, sync post-call
    discard, credential secrecy, redacted errors, and no fallback
  - Plan: Architecture and Data Flow steps 6–8; Contracts Errors; Risks and
    Mitigations
  - Files/components: the adapter test file and executor lifecycle tests
  - Domain context: executor owns post-call sync cancellation/deadline checks;
    tests must verify that boundary rather than move it into the adapter
  - Depends on: T005
  - Validation:

    ```sh
    poetry run pytest tests/test_litellm_decision_adapter.py \
      tests/test_executor.py -q \
      -k 'deadline or lifecycle or cancellation or provider_error or fallback'
    ```

    — record RED for adapter behavior not yet implemented; existing executor
    lifecycle regression tests may already pass and establish that boundary
  - Evidence: tests assert expired-deadline no-dispatch, timeout forwarding,
    async cancellation propagation, sync result rejection after observed
    lifecycle cancellation/deadline, fixed redacted error without a chained
    cause, and exactly one dispatch. Locked LiteLLM 1.106.3 selector result:
    3 expected adapter failures (expired deadline, missing timeout, and
    unredacted provider error); 8 passed, including async cancellation and
    executor lifecycle cases; 277 were deselected.

- [x] T007 [implementation] Implement deadline forwarding and redacted
  provider-error handling in the adapter, preserving executor lifecycle
  ownership.
  - Spec: deadline, cancellation, credential secrecy, redaction, and no
    fallback
  - Plan: Architecture and Data Flow steps 6–8; Contracts Errors
  - Files/components: adapter module, `tests/test_litellm_decision_adapter.py`,
    and `tests/test_executor.py`
  - Domain context: do not catch async task cancellation; do not implement a
    second sync lifecycle checker; the executor's existing post-call check
    rejects cancelled/expired sync results
  - Depends on: T006
  - Validation:

    ```sh
    poetry run pytest tests/test_litellm_decision_adapter.py \
      tests/test_executor.py -q \
      -k 'deadline or lifecycle or cancellation or provider_error or fallback'
    ```

  - Evidence: lifecycle/error test selection passes without changing executor
    cancellation behavior or introducing retries/fallbacks. LiteLLM 1.106.3
    results: selector 11 passed, 277 deselected; full adapter file 41 passed.
    Provider exceptions are raised as a fixed `ModelExecutionError` without
    cause or context; async `CancelledError` remains uncaught.

- [x] T008 [validation] Run final checks and record evidence in
  `specs/litellm-decision-model-adapter/validation.md`.
  - Spec: Validation
  - Plan: Verification Strategy; Requirement Traceability
  - Files/components: adapter, focused tests, executor tests,
    `compatibility.md`, `validation.md`, feature `spec.md`, and `specs/README.md`
  - Domain context: unit tests use fakes only; live provider compatibility is
    separate credentialed work and remains unverified unless separately
    authorized and evidenced
  - Depends on: T002, T007
  - Validation:

    ```sh
    poetry run pytest \
      tests/test_litellm_decision_adapter.py tests/test_executor.py -q
    poetry run pytest -q
    poetry check --lock
    poetry run ruff check src tests
    git diff --check
    ```

  - Evidence: record exact command results, map every MUST acceptance criterion
    to tests/checks, update `spec.md` and `specs/README.md` completion status,
    and state clearly that no live provider call was run. See
    `validation.md` for command results and the acceptance trace.

## Checkpoints

- T001 RED checkpoint — pre-dispatch tests exist; collection failed because the
  adapter module was absent, as expected before T003.
- T003 request checkpoint — route admission, direct factory binding, outbound
  builder shape, and pre-dispatch bounds pass without requiring
  response-bearing dispatch or mapping.
- T004/T005 response checkpoint — response tests failed first with the
  expected missing-`decide` `AttributeError`; T005 maps choice, score, and
  `noul` responses to validated DAR results in declared order.
- T006/T007 lifecycle checkpoint — lifecycle/error tests fail first, then
  deadline forwarding and redaction pass while executor checks remain intact.
- T008 validation checkpoint — focused and full tests, lock check, lint, and
  patch hygiene are recorded; compatibility status remains honest.

## Validation

- `PYTHONPATH=/tmp/litellm-1.106.3-validation poetry run pytest
  tests/test_litellm_decision_adapter.py -q` — 41 passed against the locked SDK
  overlay.
- T004 response RED, then green after T005:

  ```sh
  poetry run pytest tests/test_litellm_decision_adapter.py -q \
    -k 'choice_answer or score_answer or noul_answer or invalid_answer'
  ```

- T006 lifecycle/error RED, then green after T007:

  ```sh
  poetry run pytest tests/test_litellm_decision_adapter.py \
    tests/test_executor.py -q \
    -k 'deadline or lifecycle or cancellation or provider_error or fallback'
  ```

- `poetry run pytest tests/test_litellm_decision_adapter.py \
  tests/test_executor.py -q`
  — 288 passed against the locked SDK overlay.
- `PYTHONPATH=/tmp/litellm-1.106.3-validation poetry run pytest -q` — 3150
  passed, 6 failed due to unavailable `torch`, 4 skipped, 7 deselected.
- `poetry check --lock` — passed; the lock resolves LiteLLM 1.106.3.
- `poetry run ruff check src tests` — passed.
- `git diff --check` — passed after final edits.

## Domain and Boundary Notes

- Domain assumptions verified: LiteLLM `1.106.3` is the locked SDK baseline;
  exact provider-route support is not inferred from candidate names.
- Bounded-context or translation checks: the adapter translates at DAR's
  existing decision boundary; the receiver owns credentials, tokenizer, exact
  route profile, and compatibility attestation. No provider-specific route
  branches or live provider calls are in unit tests.

## Task Approval

- Status: approved by the user at the guided Task Gate on 2026-10-25
- Notes: implementation completed under the approved task dependencies and TDD
  checkpoints; final validation is recorded in `validation.md`.

## Readiness Review

- Council: Ada, Aristotle, and Feynman agree the tasks are traceable, atomic,
  and correctly sequence the TDD and implementation boundaries. Ready for the
  guided Task Gate; no material blocker remains.
- Ponytail: Lean already. Ship. No task can be removed without dropping a
  required TDD checkpoint, compatibility record, or final validation.
- Gate: approved; implementation remains bounded by the task dependencies,
  test-first checkpoints, and final validation below.
