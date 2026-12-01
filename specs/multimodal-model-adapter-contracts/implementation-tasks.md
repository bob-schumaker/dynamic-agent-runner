# Multimodal Model Adapter Contracts Implementation Tasks

## Status and approval gate

- State: proposed for user review; implementation is not authorized yet.
- Mode: guided.
- Authority: [approved specification](spec.md), [approved plan](plan.md),
  and completed [discovery/design tasks](tasks.md).
- Scope: DAR-M2 through DAR-M5, after explicit approval of this task list.
  Source edits, test execution, package builds, and adapter implementation do
  not begin before that approval.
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

### IMPL-DAR-001: Define immutable capability and material identity values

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

## Approval

This task list is a proposed implementation handoff. No task above is approved
or started. Source changes, test execution, builds, profile qualification, and
release activity remain gated on user approval of the reconciled implementation
task lists.
