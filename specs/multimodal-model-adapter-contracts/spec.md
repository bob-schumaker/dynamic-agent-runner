# Multimodal Model Adapter Contracts Specification

## Metadata

- Feature slug: `multimodal-model-adapter-contracts`
- Mode: guided
- Artifact type: feature and contract specification
- Status: Approved for implementation (2026-12-01); implementation complete
  (2026-12-01); clarified AC-008 confirmed by user (2026-12-01)
- Owner: dynamic-agent-runner public model boundary
- Date: 2026-11-30
- Component manifest: [`discovery.md`](discovery.md)
- First consumer: `dynamic-agent-adapters` spec `specs/lfm3-family-adapter/spec.md`
- Related DAR contracts:
  - [`external-model-adapter-protocol`](../external-model-adapter-protocol/spec.md)
  - [`multimodal-model-runner-protocol`](../multimodal-model-runner-protocol/spec.md)
  - [`decision-model-support`](../decision-model-support/spec.md)
  - [`workflow-model-materials`](../workflow-model-materials/spec.md)

## Objective

Give DAR adapters a provider-neutral contract for text and multimodal model
capabilities, generation inputs/outputs, and typed decisions. Keep the existing
text-only external adapter behavior as a strict text-only use of the shared
contract, and let decision adapters accept bounded multimodal inputs and return
validated typed answers without exposing provider payloads to workflows.

## Users and problem

- **Users:** DAR maintainers, adapter authors, and hosts composing model
  implementations through DAR.
- **Problem:** `dar.external-model.v1` only describes text input/output, while
  `DecisionModelRequest` accepts JSON-compatible context and decision results
  are limited to choices and scores. These gaps prevent one safe, consistent
  adapter boundary from covering multimodal generation and multimodal decision
  models.
- **Success:** A text-only adapter, a multimodal generator, and a multimodal
  decision adapter can declare exact capabilities, receive only permitted
  bounded inputs, and return DAR-owned normalized results through separate
  operation contracts.

## Design boundary

DAR adds public Python value contracts for provider-neutral identity,
capabilities, and input parts, plus separate generation and decision adapter
protocols. DAR owns pre-dispatch validation, media-handle
binding/materialization, receiver-enforced input/output bounds, cooperative
cancellation signaling, invocation-authority revocation, late-result
suppression, result validation, and redaction. The host owns the in-process
runtime and its working-set and execution-time enforcement, including
cooperative stop behavior. Adapters own model-specific preprocessing and
postprocessing and translation to and from provider APIs.

The contract vocabulary for media inputs and capability profiles may be shared
between generation and decision operations. Generation and decision remain
separate typed operations; this feature does not create one method with
optional generation/decision fields or an unconstrained `Any` result.

The existing `dar.external-model.v1` wire ID and its exact text-only descriptor
remain valid. Its façade must use the shared validation/lifecycle pattern with
the capability profile `{input: text, output: text}`. This slice adds no
serialized multimodal external-plugin protocol. Any such protocol requires a
concrete caller and a separate compatibility/versioning decision; this
specification does not silently widen v1.

The existing `dar.multimodal-runner.v1` remains the separate
material-bound workflow runner. This feature does not transfer its sealed
workflow execution, converter, worker, or publication responsibilities to an
external model adapter.

## Functional requirements

- **[MUST] FR-001 — Capability profile:** DAR can represent an exact adapter
  identity, supported operation(s), input/output modalities, structured output
  or decision answer types, execution modes, and enforceable limits. The
  capability digest covers every field that affects admission.
- **[MUST] FR-002 — Multimodal inputs:** A request can combine text/JSON state
  with supported image, audio, and video inputs. Binary media is represented by
  opaque receiver-created handles, not raw bytes, filesystem paths, URLs,
  credentials, or model-runtime objects.
- **[MUST] FR-003 — Handle binding:** DAR validates each media handle against
  the selected adapter descriptor, invocation, issuer, expiry, material or
  converter identity where applicable, declared modality, and configured byte
  or token bounds before adapter execution. Media resolution authority is
  scoped to the invocation and revoked on every terminal path. The contract
  does not promise erasure of bytes already copied by a trusted in-process
  adapter; untrusted adapters require the existing isolated-worker boundary.
- **[MUST] FR-004 — Distinct operations:** Generation and decision use separate
  request and result contracts. A selected adapter must advertise the exact
  operation and modalities required by the caller; unsupported requests fail
  before dispatch.
- **[MUST] FR-005 — Text-only compatibility:** Existing v1 text-only adapters
  continue to pass descriptor validation and retain their current model,
  response-format, timeout, cancellation, redaction, and tool-call behavior.
  Their shared capability profile declares text modalities and separately
  preserves operation modes, response formats, and tool-calling capability.
  DAR continues to validate structured output against its declared format and
  route tool calls through the existing coordinator. Requests requiring
  undeclared tool calling are rejected. No v1 caller must provide media fields.
- **[MUST] FR-006 — Typed decisions:** A decision request can carry bounded
  multimodal state, ordered questions, and a declared answer contract per
  question. DAR validates exact identity, result cardinality and order,
  answer discriminants, option membership, finite values, and declared limits.
- **[MUST] FR-007 — General answer values:** The decision result contract can
  express existing choice/score/abstention forms and typed extraction, estimate,
  selection, and spatial answers without raw vendor objects. Text evidence uses
  zero-based half-open Unicode scalar offsets into the exact referenced input
  part. Image and video regions use normalized `[0,1]` top-left coordinates in
  canonical display orientation; video evidence also names an integer
  presentation timestamp in milliseconds. Audio evidence uses integer
  millisecond intervals. Estimates contain finite values, explicit units, and
  optional inclusive bounds. Selection identifies declared option IDs and
  does not imply probabilities sum to one. Probability,
  calibrated-probability, and ranking-score semantics remain distinct; a
  calibrated probability carries its declared calibration basis.
- **[MUST] FR-008 — Fail-closed lifecycle:** The adapter receives only
  DAR-approved request values and scoped input materialization capability. DAR
  owns preflight, its own byte/token/count limits, cancellation signaling,
  resolver/output authority revocation, late-result suppression, cleanup of
  DAR-owned buffers and staged outputs, redacted errors, tracing, and exact
  adapter/model identity. The host owns in-process runtime working-set and
  execution-time enforcement and must provide evidence that its runtime
  responds to cooperative cancellation and performs its declared cleanup. DAR
  does not promise forced termination or reclamation of runtime-owned memory.
  No fallback or second adapter dispatch occurs after selection.
- **[MUST] FR-009 — Existing decisions:** Existing text/JSON decision adapters
  continue to use the current choice/score behavior or an explicit compatibility
  mapping. Existing inputs/results are not reinterpreted as multimodal or
  calibrated by default.
- **[MUST] FR-010 — Normalized media outputs:** A generation profile that
  advertises media output returns it through receiver-owned bounded output
  handles. DAR validates declared modality, format, size, and ownership before
  publication, and cleans up failed or abandoned publication. Provider paths,
  raw runtime objects, and unvalidated bytes do not enter workflow state.

## Acceptance criteria

- **AC-001:** Given a descriptor with only text input and output, the v1 text
  adapter is admitted with the same observable model, response-format,
  timeout, cancellation, redaction, structured-output, and tool-call behavior as
  before this feature. A tool call is routed through the existing coordinator;
  a request for tools when the profile does not declare tool calling is rejected.
- **AC-002:** Given a request with a modality or operation not declared by the
  selected adapter, DAR rejects it before materialization or model dispatch.
- **AC-003:** Given a request with valid text plus receiver-bound media handles,
  the adapter can resolve only material bound to that invocation. After any
  terminal path, resolution and output authority is revoked, replay fails,
  late results are suppressed, and DAR-owned temporary buffers and staged
  outputs are cleaned up. The in-process adapter contract prohibits retaining
  copies, but DAR cannot enforce that prohibition or securely erase runtime-
  owned copies; runtime lifecycle evidence is a host responsibility.
- **AC-004:** Given malformed, stale, mismatched, oversized, or wrong-modality
  media handles, DAR rejects the request and emits no media bytes or secret
  values in diagnostics.
- **AC-005:** Given a multimodal decision request, DAR accepts valid declared
  typed answers and rejects missing/duplicate question IDs, invalid answer
  types, undeclared options, non-finite values, estimates outside declared
  bounds, evidence offsets outside the exact source part, reversed/empty audio
  intervals, and spatial coordinates outside `[0,1]`. Video evidence without
  a valid timestamp is rejected.
- **AC-006:** Existing choice/score decision adapters and existing text-only
  external adapters retain their current public compatibility surface and pass
  deterministic fake-backed contract tests.
- **AC-007:** Tests prove that capability rejection, material mismatch,
  deadline, cancellation signaling, malformed result, and adapter failure
  preserve DAR's receiver-enforced limits, authority revocation, late-result
  suppression, DAR-owned cleanup, and redaction guarantees. They do not assert
  forced termination or runtime-memory reclamation for in-process adapters.
- **AC-008:** Before DAR declares this feature complete, a reviewed six-profile
  mapping record identifies each LFM3 target's operation, input/output
  modalities, output forms, and d1 answer semantics against the exported DAR
  types. It identifies unsupported combinations explicitly and demonstrates
  that no LFM3 model names, processors, codecs, or backend assumptions enter
  DAR. Runtime qualification is separate and is not required to prove this
  contract-level mapping.
- **AC-009:** A generation profile advertising audio output returns a bounded,
  receiver-owned audio handle; an invalid or failed publication is rejected,
  cleaned up, and excluded from workflow state.

## Non-functional requirements

- **[MUST] NFR-001:** DAR enforces receiver-configured byte, token, count, and
  other declared limits over data and buffers it owns, including staged output
  limits. In-process runtime working-set and execution-time limits are enforced
  by the host/runtime and evidenced during profile qualification. DAR propagates
  deadlines and cooperative cancellation, revokes authority, and suppresses
  late publication; it does not guarantee hard in-process termination or
  runtime-memory reclamation. A profile without sufficient host/runtime
  evidence remains unavailable.
- **[MUST] NFR-002:** Model/provider payloads, secrets, raw bytes, local paths,
  and unreviewed runtime objects are excluded from traces, receipts, and
  package-owned error messages.
- **[MUST] NFR-003:** Contract tests use deterministic fakes; unit tests make no
  live model, Hugging Face, or external service calls.
- **[MUST] NFR-004:** Implementation follows TDD: add focused failing contract
  tests for each acceptance behavior before implementing that behavior, observe
  the expected failure, then make the tests pass.

## Boundaries

### In scope

- Shared modality/capability declarations and safe input-material references.
- A reusable text-only projection for `dar.external-model.v1`.
- A distinct multimodal typed-decision contract that preserves existing
  choice/score callers.
- Normalized media outputs when needed for generation adapters.
- Compatibility and fail-closed acceptance criteria for both old and new
  contracts.

### Out of scope

- LFM3 checkpoint loading, tokenization, audio codec, model prompts, runtime
  installation, or hardware-specific tuning.
- Changing `dar.multimodal-runner.v1` workflow material/converter/worker
  ownership.
- Streaming, persistent conversations, provider-native callbacks, model
  downloads, or automatic model/runtime fallback.
- Workflow-domain interpretation of extraction, estimates, or regions.
- A breaking change to the `dar.external-model.v1` wire contract.

## Dependencies and assumptions

- **Dependency:** `dynamic-agent-adapters` feature `lfm3-family-adapter`
  consumes this contract after it is approved and implemented.
- **Assumption:** Receiver-created media references and bounded materialization
  can reuse DAR's existing sealed artifact and workflow material mechanisms
  where their trust bindings fit; the implementation plan must identify any
  required new binding fields.
- **Assumption:** Model-specific answer types are normalized into stable
  provider-neutral variants only where their semantics can be preserved.

## Open questions for the plan gate

- Which media handle/part abstraction composes cleanly with
  `dar.multimodal-runner.v1` without exposing converter payloads or duplicating
  material lifecycle policy?
- Which exact typed answer variants and coordinate/evidence normalization are
  required by the first decision consumer?
- Which compatibility bridge preserves existing `DecisionModelRequest` and
  `DecisionModelResult` callers with the least parallel public surface?
- Which exact public Python type names and module exports should expose the
  shared value contracts and separate operation protocols?

## Review checklist

- [x] Confirm the boundary between generic adapter contracts and the existing
  sealed workflow runner.
- [x] Confirm compatibility strategy for text external adapters and current
  decision adapters.
- [x] Keep the first general contract as public Python API; do not add a new
  serialized external-plugin protocol in this feature.
- [x] User approved this spec before creating implementation plans/tasks or
  changing runtime code.

## Review-to-readiness record — 2026-12-01

- Council used the system-design triad roster (Ada, Feynman, Torvalds). Feynman
  and Torvalds completed independent reviews and challenged each other's
  findings; Ada's worker stalled, so her perspective was completed as a
  sequential fallback. The reviewers found that text-only
  modality compatibility did not state structured-output and tool-call parity;
  handle lifetime overstated what an in-process adapter can guarantee; typed
  evidence lacked stable units; media output was optional despite the first
  consumer requiring it; and implementation TDD was not specified. These are
  addressed in FR-003, FR-005, FR-007, FR-010, AC-001/003/005/009, and NFR-004.
- Ponytail review identified the same concrete compatibility, lifetime, and
  typed-answer gaps, plus the contradiction between the spec and
  `discovery.md`. The contract gaps are addressed above; the discovery conflict
  is corrected in `discovery.md`. The exact public type names and the reuse
  point for DAR's existing media/material lifecycle remain plan-stage design
  questions because they do not change the required behavior. No code or tests
  were run because this is a specification review.
- Disposition: review findings were addressed before approval. The user
  approved planning on 2026-12-01; implementation remains gated on approval of
  the coordinated plans and subsequent task lists.

## Approval record — 2026-12-01

The user approved this specification and authorized creation of the coordinated
DAR and LFM3 adapter implementation plans. This approval covers planning only;
implementation tasks and runtime changes require the plan gate.

Plan review refined AC-008's verification evidence: the existing six-profile
mapping outcome must be recorded and reviewed before DAR declares the contract
complete. This preserves the six-profile scope and does not require runtime
qualification. The user confirmed this wording and approved both coordinated
plans on 2026-12-01. Only discovery/design task-list creation is authorized;
source implementation remains gated on later task approval.

The coordinated discovery/design task lists passed review-to-readiness on
2026-12-01. Review corrections were limited to task traceability, independent
profile sequencing, and repository edit ownership; no requirement or acceptance
criterion changed. The user approved both discovery/design task lists on
2026-12-01; implementation tasks and source changes remain separately gated.

Post-discovery review on 2026-12-01 records D1.1's source route table and the
sibling adapter's pinned ADP-M1 evidence as inputs to D1.2. All six candidate
profiles remain unresolved and unqualified. D1.2 will distinguish generic
contract decisions from profile availability/qualification blockers; D1.3 will
review the provisional design against the six-profile mapping before DAR-M1
closes. No requirement, acceptance criterion, or ownership boundary changed.

On 2026-12-01 the user selected host-owned in-process runtimes with cooperative
cancellation and narrower DAR guarantees. FR-008, AC-003, AC-007, and NFR-001
now assign DAR-owned bounds, authority revocation, late-result suppression, and
DAR-owned cleanup to DAR; the host/runtime owns runtime working-set and
execution-time enforcement and supplies lifecycle evidence. No hard in-process
termination or runtime-memory reclamation is promised. This resolves the
contract-level lifecycle choice; profile availability remains evidence-gated.
