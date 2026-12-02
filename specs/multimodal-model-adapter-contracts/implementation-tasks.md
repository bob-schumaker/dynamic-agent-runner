# Multimodal Model Adapter Contracts Implementation Tasks

## Status and approval gate

- State: implementation complete (2026-12-01); IMPL-DAR-001–010 complete.
- Mode: guided.
- Authority: [approved specification](spec.md), [approved plan](plan.md),
  and completed [discovery/design tasks](tasks.md).
- Scope: DAR-M2 through DAR-M5. The user approved this implementation task
  list on 2026-12-01. Source edits and test execution are authorized for the
  DAR milestones; adapter work remains subject to its package and milestone
  gates.
- Cross-repository gate: adapter implementation remains separate and requires
  DAR-M2/M3/M4 plus a consumable DAR package; runtime qualification remains a
  distinct adapter-owned gate.

## Shared implementation rules

- Follow TDD: add a focused failing test, observe the failure, implement the
  smallest change, and rerun the focused test before moving on.
- Keep `dar.external-model.v1` wire identity and observable text-only behavior
  unchanged. Keep existing decision constructors and choice/score behavior
  compatible through explicit, lossless mappings.
- DAR enforces limits on data/buffers it owns, signals cooperative
  cancellation, revokes invocation authority, suppresses late results, and
  cleans DAR-owned state. The host owns in-process runtime working-set and
  execution-time enforcement and evidences cooperative stop/cleanup behavior.
  Do not claim hard termination or runtime-memory reclamation for in-process
  adapters.
- Do not add provider names, checkpoints, processor/codec dependencies, model
  loading, or profile-specific assumptions to DAR core.
- Keep public values immutable and validation fail-closed. Redact provider
  payloads, secrets, paths, raw media, and underlying exception text.

## DAR-M2 — Shared capabilities and operation contracts

Approval: the user approved this list on 2026-12-01. Begin with IMPL-DAR-001.

### IMPL-DAR-001: Define immutable capability and material identity values

- Status: complete (2026-12-01). Added immutable identity, material, limits,
  capability profile/variant, and descriptor values with a canonical digest
  covering all admission-affecting fields; exact variant validation is
  implemented and exported from the package root.
- Evidence: `poetry run pytest tests/test_model_adapter_contracts.py
  tests/test_external_adapter_protocol.py tests/test_decision_models.py -q`
  — 60 passed; `poetry run ruff check src tests` — passed; `git diff --check`
  — passed.

- Trace: FR-001/004/005; AC-001/002/006; DAR-M2 steps 1–2.
- Touch points: new `src/dynamic_agent_runner/model_adapter_contracts.py`,
  `src/dynamic_agent_runner/__init__.py`, `tests/test_model_adapter_contracts.py`.
- Test first: canonical digest stability; changing each admission-affecting
  identity, material, capability-variant, operation, input-combination,
  output-mode, and limit field changes the digest. Invalid values and
  unsupported operation/combinations fail in the capability validator. These
  tests stop at the validation boundary; the later execution-façade task proves
  that rejection occurs before adapter invocation.
- Implement: the approved D1.2 identity, material, capability profile/variant,
  descriptor, and `ModelAdapterLimits` values and validators. Keep each exact
  operation × input combination × output mode together in one variant; do not
  interpret independent modality sets as their Cartesian product.
- Validation: focused new tests, legacy external-adapter and decision tests,
  then `poetry run ruff check src tests`.

### IMPL-DAR-002: Add shared request parts and separate adapter protocols

- Status: complete (2026-12-01). Added ordered immutable text/JSON/media
  request parts, exact JSON text projection, opaque media-reference metadata,
  separate sync-or-awaitable generation and decision protocols, and exact
  result identity/question-order validators. Exported the supported surface.
- Evidence: `poetry run pytest tests/test_model_adapter_contracts.py
  tests/test_external_adapter_protocol.py tests/test_decision_models.py -q`
  — 72 passed; `poetry run ruff check src tests` — passed; `git diff --check`
  — passed.

- Depends on: IMPL-DAR-001.
- Trace: FR-002/004/006; AC-002/005/008.
- Touch points: `model_adapter_contracts.py`, package exports,
  `tests/test_model_adapter_contracts.py`.
- Test first: ordered unique text/JSON/media parts, exact JSON text projection,
  invalid handles and request shapes, sync/awaitable operation modes, and
  exact identity/result cardinality/order behavior.
- Implement: immutable `ModelInputPart`, opaque media-reference metadata,
  generation request/result/protocol, and decision request/result/protocol.
  No native runtime object, path, URL, or bytes is accepted as a media handle.
- Validation: focused contract tests and public import/export checks.

### IMPL-DAR-003: Preserve text-only v1 projection

- Status: complete (2026-12-01). The v1 descriptor now has an additive
  provider-neutral text-only projection used by the existing façade's shared
  pre-dispatch capability validator. The original serialized descriptor and
  contract digest remain unchanged; existing response formats, tool-call
  coordinator path, timeout/cancellation, and redaction tests still pass.
- Evidence: `poetry run pytest tests/test_model_adapter_contracts.py
  tests/test_external_adapter_protocol.py tests/test_decision_models.py -q`
  — 73 passed; `poetry run ruff check src tests` — passed; `git diff --check`
  — passed.

- Depends on: IMPL-DAR-001 and IMPL-DAR-002.
- Trace: FR-005/009; AC-001/006.
- Touch points: `external_adapter.py`, its existing tests, new contract tests.
- Test first: parity for text descriptor identity, request/response shapes,
  structured output, tool-call coordinator re-entry, timeout/cancellation,
  redaction, and rejection of undeclared tool calling.
- Implement: project v1 descriptors into the shared text-only capability
  relation while preserving the exact serialized v1 descriptor and existing
  façade behavior.
- Validation: focused external-adapter tests and unchanged legacy test suite.

### IMPL-DAR-004: Map legacy decision adapters explicitly

- Status: complete (2026-12-01). Added explicit profile/capability, request,
  and result projections for legacy choice, ordered score, and abstention
  contracts. Executor validates the shared request before adapter invocation
  and validates the projected result before routing; the legacy adapter API
  and route behavior remain intact.
- Evidence: `poetry run pytest tests/test_model_adapter_execution.py
  tests/test_model_adapter_contracts.py tests/test_external_adapter_protocol.py
  tests/test_decision_models.py tests/test_executor.py -q` — 325 passed;
  `poetry run ruff check src tests`
  — passed; `git diff --check` — passed.

- Depends on: IMPL-DAR-001 and IMPL-DAR-002.
- Trace: FR-006/009; AC-005/006.
- Touch points: `decision_models.py`, `executor.py`, package exports, existing
  decision tests.
- Test first: lossless identity, ordered question IDs, option IDs, score order
  and semantics, calibration ID, and abstention mapping; malformed or
  undeclared capabilities fail before workflow routing.
- Implement: an explicit compatibility projection for current choice/score/
  abstention callers. Do not infer multimodal evidence or calibrated meaning.
- Validation: focused decision and executor tests; run the legacy decision
  suite unchanged.

## DAR-M3 — Invocation media lifecycle

### IMPL-DAR-005: Bind and resolve input media references

- Status: complete (2026-12-01). A distinct in-memory receiver-owned media
  handle service binds opaque references to adapter/profile digest, model
  material, issuer, invocation, part, modality, format, digest, size, and
  expiry. It validates the exact operation/input/output capability and byte
  bound, reserves references atomically, resolves only through a scoped
  resolver, enforces a receiver-wide retained-byte cap, and drops its
  DAR-owned media records on revoke. Execution façade terminal-path wiring
  remains in IMPL-DAR-007.
- Evidence: `poetry run pytest tests/test_model_adapter_execution.py -q`
  — 13 input-lifecycle tests passed; combined focused suite — 337 passed;
  Ruff and `git diff --check` passed.

- Depends on: IMPL-DAR-001 and IMPL-DAR-002.
- Trace: FR-002/003/008; AC-002/003/004/007.
- Touch points: selected receiver-owned input-handle service, new adapter
  execution façade, `tests/test_model_adapter_execution.py`.
- Test first: forged, stale, replayed, expired, wrong-issuer, wrong-profile,
  wrong-invocation, wrong-material, wrong-modality, oversized, and duplicate
  references reject before dispatch; resolution works only during the owning
  invocation and is revoked on success, error, cancellation, and deadline.
- Implement: receiver-private issuer/material/invocation/expiry binding and a
  scoped `ModelInputResolver`. Keep caller-owned model binding separate from
  workflow sealed-converter authority.
- Validation: focused handle lifecycle tests and existing workflow-handle
  regression tests.

### IMPL-DAR-006: Stage, validate, and publish media outputs

- Status: complete (2026-12-01). Added an invocation-scoped output publisher
  with modality/format checks, byte/sample/duration/pixel/frame bounds,
  receiver-wide staging quota, atomic complete-set promotion, one-time host
  materialization, and cleanup on failed publication.
- Evidence: focused contract/compatibility suite — 357 passed; full runner
  suite — 3061 passed, 3 skipped, 7 deselected; Ruff, docs build,
  `git diff --check`, and `poetry build` pass. Tests cover image/audio/video
  bounds, multi-output atomicity, cancellation, late results, and cleanup
  failures.
- Follow-up race evidence (2026-12-02): a focused facade test signals
  cancellation immediately after atomic output promotion. The invocation
  returns its completed result and the committed handle remains readable;
  another signals immediately before promotion, after the facade's final
  context check, and has the same completed outcome. Cancellation observed by
  the final context check still discards staged output. This defines the final
  context check as the cancellation observation point and atomic promotion as
  the publication commit; the three focused race/rollback tests pass.
- Follow-up host-limit evidence (2026-12-02): found that façade admission and
  final-result validation used intersected host limits, but scoped output
  staging still used only profile limits. `create_publisher` now accepts the
  effective limits and binds their intersection into the invocation publisher.
  A regression proves host-provided audio byte/sample/duration bounds admit a
  valid result and reject a sample overflow when the profile omits those
  bounds. `PYTHONPATH=src poetry run pytest
  tests/test_model_adapter_execution.py -q` — 41 passed; the full runner suite
  — 3066 passed, 3 skipped, 7 deselected; Ruff and `git diff --check` pass.

- Depends on: IMPL-DAR-005.
- Trace: FR-008/010; AC-003/007/009.
- Touch points: receiver-owned output service, adapter execution façade, `tests/test_model_adapter_execution.py`.
- Test first: undeclared modality/format, byte/duration/sample overflow,
  identity mismatch, partial output, failed validation, cancellation, deadline,
  cleanup failure, and late output never publish; successful multi-output
  publication is atomic.
- Implement: scoped `ModelOutputPublisher`, private staging, complete-result
  validation before promotion, cleanup of DAR-owned buffers and staged handles.
- Validation: focused publication/cleanup tests and redaction assertions.

### IMPL-DAR-007: Enforce lifecycle and error behavior at the adapter boundary

- Status: complete (2026-12-01). Added generation and decision invocation
  façades with exact capability admission, scoped input resolution, cooperative
  cancellation/deadline checks, late-result suppression, result validation,
  stable redacted errors, and staged-output cleanup. The adapter call boundary
  separately redacts adapter-raised exceptions, including DAR exception types.
- Evidence: focused contract/compatibility suite — 357 passed; full runner
  suite — 3061 passed, 3 skipped, 7 deselected; Ruff and `git diff --check`
  pass. Pre-dispatch unsupported capability, deadline, cancellation, in-call
  cancellation, late result, malformed result, cleanup failure, and no-runtime-
  termination guarantees are covered.
- Follow-up behavior evidence (2026-12-01): a new regression test failed for
  both sync and awaitable adapters when they cooperatively raised cancellation
  inside the call; the facade reported a generic failure. `_invoke_operation`
  now checks the DAR-owned context after an adapter exception and classifies an
  already-signaled cancellation/deadline while preserving generic redaction
  otherwise. Focused test: 2 passed after the fix.

- Depends on: IMPL-DAR-005 and IMPL-DAR-006.
- Trace: FR-008; AC-003/004/007.
- Touch points: adapter execution façade, package-owned errors/traces, and
  `tests/test_model_adapter_execution.py`.
- Test first: pre-dispatch rejection of an undeclared operation or input/output
  variant with zero adapter calls; pre-dispatch deadline/cancellation,
  cancellation during adapter execution, late result, adapter exception,
  malformed result, cleanup failure, and redaction. Assert cooperative signal,
  authority revocation, late-result
  suppression, and DAR-owned cleanup; do not assert forced in-process stop or
  runtime-memory reclamation.
- Implement: admission/publication checks, cooperative cancellation
  propagation, host-declared runtime limits as qualification evidence, and
  stable package-owned error categories.
- Validation: focused lifecycle tests and existing external-adapter lifecycle
  regression tests.

## DAR-M4 — Typed multimodal decision validation

### IMPL-DAR-008: Add typed decision answers and evidence validators

- Status: complete (2026-12-01). Added immutable typed measures, text/image/
  audio/video evidence, numeric/date/text extraction, numeric intervals,
  option selection, ordinal, probability, and spatial answer values. Closed
  discriminants enforce option membership, units/bounds, calibration-material
  identity, normalized/independent probabilities, interval kinds, spatial
  counts and source-bound evidence.
- Evidence: focused contract/compatibility suite — 357 passed; full runner
  suite — 3061 passed, 3 skipped, 7 deselected; Ruff and `git diff --check`
  pass. Valid/invalid cases cover every answer kind, numeric states, measures,
  intervals, ordinal/spatial outputs, and evidence bounds.

- Depends on: IMPL-DAR-001 through IMPL-DAR-007.
- Trace: FR-006/007/009; AC-005/006/008.
- Touch points: `model_adapter_contracts.py`, `decision_models.py`,
  `executor.py`, package exports, `tests/test_decision_models.py`, and a
  focused `tests/test_decision_model_executor.py`.
- Test first: every valid and invalid discriminant; question/result identity,
  order, cardinality; option membership; finite values; normalized versus
  independent probabilities; calibration basis; null/found/parse/abstention
  distinctions; inclusive and quantile intervals; ordinal readouts; spatial
  count/lower-bound/P(count>=k); and evidence offsets/units/bounds.
- Implement: the closed answer and evidence unions in D1.2. Reject evidence
  unless it refers to an exact request part and obeys its declared units and
  canonical coordinate frame. Keep unsupported source semantics unavailable.
- Validation: focused deterministic answer tests, existing decision tests, and
  executor routing tests.

## DAR-M5 — Documentation, package, and consumer handoff

### IMPL-DAR-009: Document public API and add interoperability fixture

- Status: complete (2026-12-01). Added authored API guidance and a deterministic
  fixture that imports public exports only and demonstrates text generation,
  multimodal generation, and typed decisions.
- Evidence: `tests/test_model_adapter_public_fixture.py` passes;
  `poetry run make -C docs html` succeeds; full suite — 3061 passed, 3 skipped,
  7 deselected; Ruff passes.

- Depends on: IMPL-DAR-001 through IMPL-DAR-008.
- Trace: FR-001–010; AC-001–009; DAR-M5.
- Touch points: authored docs under `docs/files/`, package exports, public
  fixture and `tests/test_model_adapter_public_fixture.py`.
- Test first: a deterministic fixture test imports only supported public types
  and demonstrates text-only generation, one multimodal generation request and
  result, and one typed decision request and result.
- Implement: user-facing contract guidance and the public fixture. State the
  host/runtime lifecycle boundary and avoid claiming LFM3-specific behavior in
  DAR docs.
- Validation: focused fixture tests, `poetry run make -C docs html`, and
  `poetry run ruff check src tests`.

### IMPL-DAR-010: Final compatibility, validation, and consumable artifact

- Status: complete (2026-12-01). Final ADP-M2.1 witness is recorded in the
  sibling adapter plan; the public fixture and all final validation pass. Built
  `dynamic-agent-runner` 0.3.0 at source revision
  `98d8a1a8bac1ab6b06d28f7c62a57811a915b667` using `poetry build --format
  wheel`. Artifact:
  `dist/dynamic_agent_runner-0.3.0-py3-none-any.whl`, SHA-256
  `3d7fd1a0fa36c75feef7a6964bc6dfd6a04f6f469cf90632f4499fcb88f397fd`.
- Evidence: focused suite — 357 passed; `poetry run pytest -q` — 3063 passed,
  3 skipped, 7 deselected; `poetry run ruff check src tests` and
  `git diff --check` passed; `poetry run make -C docs html` and
  `poetry build --format wheel` succeeded before commit. The lockfile was
  regenerated with Poetry 2.5.2 to include the declared
  `openai-model-registry` dependency. Public-only fixture passes.
- Trace: AC-001–009; DAR-M5 exit; cross-repository sequencing agreement.
- Depends on: IMPL-DAR-001 through IMPL-DAR-009 and the adapter's final
  ADP-M2.1 six-profile mapping recheck against implemented exports/validators,
  completed before DAR-M5 exit. ADP-M3.1 consumes the artifact after DAR-M5
  makes the immutable package available; actual adapter consumption is not a DAR-M5
  prerequisite.
- Touch points: package metadata only if required, tests, build output, and
  validation record.
- Test/validate: focused suites, `poetry run pytest -q`,
  `poetry run ruff check src tests`, and `poetry build`. Record exact commands
  and outcomes; build the consumable DAR artifact and record package identity,
  immutable source revision, and wheel digest.
- Complete when the immutable consumable artifact is built, the final ADP-M2
  mapping recheck has no semantic gap, and AC-008's reviewed mapping witness is
  recorded. Adapter consumption using public exports is verified later by
  ADP-M3.1 and does not block DAR-M5 completion. Do not tag, upload, or publish
  externally; release
  publication has a separate approval gate.

## Review-to-readiness — 2026-12-01

Council's system-design triad (Ada, Feynman, Torvalds) reviewed both proposed
implementation task lists. Ada and Torvalds read the initial DAR-M5 handoff as a
completion cycle; Feynman noted the plan could be read as an artifact-ready
intermediate state. The list and plan now state explicitly that DAR-M5 completes
on the immutable package and pre-M5 mapping witness, and adapter consumption
occurs after the package is available. The review also led to explicit per-task
dependency edges and concrete test modules. Ponytail review found no
remaining blocker after those edits. Runtime qualification remains outside
DAR's contract completion and is not claimed by these tasks.

The pre-approval source audit also clarified that IMPL-DAR-001 validates
capability selection without claiming dispatch behavior; IMPL-DAR-007 owns the
execution-level zero-call assertion for unsupported variants. The digest test
now explicitly varies each admission-affecting field.

## Approval and execution state

The user approved the DAR and adapter implementation task lists on 2026-12-01.
IMPL-DAR-001–010 and DAR-M1–M5 are complete. The 0.3.0 wheel and digest are
recorded under IMPL-DAR-010, and adapter consumption is tracked separately in
the sibling ADP-M3.1 task. ADP-M4 runtime qualification and external release
remain separately gated.

## Current workspace revalidation — 2026-12-01

- Source revision: `d75e0e7bfe1bf6e667736d6c357a06b8570e06a9`.
- `env -u VIRTUAL_ENV poetry run python -m pytest -q` — 3065 passed, 1
  skipped, 7 deselected.
- This revalidation confirms the current DAR workspace. It does not replace
  the immutable 0.3.0 wheel identity recorded under IMPL-DAR-010.
