# Multimodal Model Adapter Contracts Implementation Plan

## Status and traceability

- Status: DAR-M1 through DAR-M5 complete (2026-12-01); immutable package
  handoff recorded under IMPL-DAR-010
- Spec: [`spec.md`](spec.md)
- Discovery: [`discovery.md`](discovery.md)
- Coordinated consumer plan:
  [`lfm3-family-adapter plan`](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/plan.md)
- Approved discovery/design tasks: [`tasks.md`](tasks.md), 2026-12-01.
- Approved implementation tasks: [`implementation-tasks.md`](implementation-tasks.md),
  approved 2026-12-01.
- Planning approval recorded: 2026-12-01

## Outcome

Deliver public, provider-neutral Python contracts for generation and
multimodal decisions, preserve the exact `dar.external-model.v1` behavior, and
validate inputs, outputs, limits, cleanup, and redaction through the existing
DAR-owned call paths. Build a versioned DAR artifact and pin-able immutable
source revision that the LFM3 adapter can consume without a private
compatibility shim. External registry or GitHub release publication is a
separate approval gate.

## Current state

- `src/dynamic_agent_runner/external_adapter.py` implements the text-only v1
  descriptor, façade, capability checks, JSON-schema response validation,
  tool-call return path, deadlines, cancellation, and bounded dispatch.
- `src/dynamic_agent_runner/decision_models.py` defines caller-bound
  `DecisionModelBinding`, request/result values, choice/score/abstention
  validation, and per-profile limits. `executor.py` invokes and routes one
  workflow decision step.
- `src/dynamic_agent_runner/multimodal_model_runner.py` and the
  `multimodal-runner` specs handle a separate sealed workflow-host runner and
  its material-bound converter/output lifecycle. This feature must not alter
  that protocol's meaning or turn model adapters into workflow runners.
- Sealed artifact input and output helpers exist in the workflow host. Their
  binding and lifecycle rules differ from caller-owned model-adapter bindings;
  M1 will decide which value/lifecycle primitives can be reused safely.
- No model generation adapter protocol currently accepts receiver-bound image,
  audio, or video input as a public DAR Python contract.
- The first consumer is the approved LFM3 family adapter in the sibling repo.

### DAR-M1 source route table

| Boundary | Current route | Material, lifecycle, and ownership evidence |
| --- | --- | --- |
| Text external adapters | [`DARExternalAdapterProtocol`](../../src/dynamic_agent_runner/external_adapter.py#L264) → [`ExternalModelAdapterFacade`](../../src/dynamic_agent_runner/external_adapter.py#L410) | The v1 descriptor declares text-only input/output; facade admission checks identity, rejects non-text messages, and owns bounded dispatch, cancellation context, response normalization, and redacted adapter failures. It accepts `OpenAIModelRequest` and returns `ModelResponse`; no media handles enter the request. |
| Existing typed decisions | [`DecisionModelBinding`](../../src/dynamic_agent_runner/decision_models.py#L292) → [`executor._execute_decision_step_async`](../../src/dynamic_agent_runner/executor.py#L2258) | Caller supplies one exact profile/adapter binding and limits. Requests contain JSON-compatible context and typed questions; executor checks lifecycle, calls `decide`, validates result identity/order/limits, then routes choice or scores. No binary material or multimodal evidence value exists here. |
| Sealed multimodal workflow runner | [`DARMultimodalModelRunnerProtocol`](../../src/dynamic_agent_runner/multimodal_model_runner.py#L60) → [`MultimodalRunnerBinding.dispatch`](../../src/dynamic_agent_runner/multimodal_model_runner.py#L660) | Receiver-installed runner requests use `SealedMultimodalRequest` and receiver-created handles bound to package, revision, invocation, material lock, and converter digest. The converter-input materializer resolves one workflow-owned handle; dispatch clears inputs, releases reservations, and completes worker cleanup before exposing the result. This is a workflow/converter boundary, not a caller-owned model-adapter binding. |
| Sealed artifact input | [`SealedArtifactHandleService.prepare/consume`](../../src/dynamic_agent_runner/workflow_host/sealed_artifact_runner.py#L716) and [`LocalWorkflowHost.prepare_sealed_artifact_input`](../../src/dynamic_agent_runner/workflow_host/host.py#L2033) | Host preparation binds receiver, revision, invocation, role, media type, schema, size, and expiry; reserve/consume is one-shot and bytes stay in private state until consumption. It is not yet bound to a model adapter identity or a declared modality profile. |
| Sealed artifact output | [`SealedArtifactOutputHandleService`](../../src/dynamic_agent_runner/workflow_host/sealed_artifact_runner.py#L906) and [`LocalWorkflowHost.publish_multimodal_result`](../../src/dynamic_agent_runner/workflow_host/host.py#L1454) | The workflow runner stages output privately, validates declared output slots, then promotes handles as a set. Materialization and publication bind workflow invocation and descriptor; failures discard private staged outputs. This lifecycle may inform reuse, but its workflow ownership cannot be assumed for model adapters. |
| Public exports | [`dynamic_agent_runner.__init__`](../../src/dynamic_agent_runner/__init__.py#L35) | Existing decision contracts, external-adapter types, and sealed workflow-runner types are exported additively from the package root. New model-adapter types will need their own public export review. |

**D1.1 disposition:** source routes are confirmed. Reusable invariants include
immutable identity, caller/receiver-owned bounds, redacted public errors, and
post-terminal cleanup. The material handles are not interchangeable: the
existing runner handle is converter/workflow-bound, while artifact input/output
services are role/schema/workflow-bound. DAR-M1 must define model-adapter
identity, modality, invocation, resolver lifetime, and output publication
binding explicitly rather than passing either existing handle through by
implication. Existing synchronous adapter dispatch also does not establish
forced termination of caller-owned in-process runtimes.

### DAR-M1 D1.2 provisional contract design — 2026-12-01

**Disposition:** candidate Python API design for profile mapping. This does not
select or qualify a runtime, establish profile availability, add a serialized
external protocol, or close DAR-M1; D1.3 must accept it against the six-profile
mapping or reopen an affected decision.

**Status:** D1.2 complete. The user selected host-owned in-process runtimes
with cooperative cancellation and narrower DAR guarantees on 2026-12-01.
This provisional contract is ready for ADP-M2 mapping; D1.3 must accept it
against all six profile mappings or reopen an affected decision. It does not
select or qualify a runtime.

#### Public module and operation shape

Create `dynamic_agent_runner.model_adapter_contracts` for shared immutable
values, validators, and protocols. Export its supported public values from the
package root. Keep one shared capability model and two separate operations:

| Contract element | Candidate public name and shape |
| --- | --- |
| Identity/provenance | `ModelAdapterIdentity` contains exact `adapter_id`, `profile_id`, `model_id`, `model_revision`, and `runtime_id`. `ModelMaterialIdentity` records a material role, immutable revision, and digest for weights, tokenizer, processor, codec, executable helpers, and calibration assets where present. These material assertions are part of the descriptor digest. `ModelAdapterBinding` pairs that descriptor with the caller-owned adapter object; the host assertions are not cryptographic proof of loaded weights. |
| Capabilities | `ModelCapabilityProfile` declares permitted uses and a tuple of `ModelCapabilityVariant` rows. Each row binds one operation, one exact input-modality combination, one output mode, output modalities/formats, response formats, operation capabilities, execution modes, decision answer kinds where applicable, and `ModelAdapterLimits` for that combination. This explicit relation avoids treating independent modality/output sets as their Cartesian product. `ModelAdapterDescriptor` binds the profile and material identities to `contract_version` and a canonical digest covering every admission field. Host limits are intersected with the matching variant's limits. |
| Shared request parts | `ModelInputPart` is an ordered, uniquely identified text, JSON-state, or media part. A JSON-state part carries both its bounded value and the exact bounded rendered text supplied to the adapter; text-span offsets index that immutable text. `ModelMediaInputReference` is an opaque receiver-created handle with a private receiver record binding issuer, invocation, adapter/profile digest, applicable material identity, stable part ID, modality, declared format, size, digest, and expiry; it contains no bytes, paths, URLs, or runtime objects. A converter identity is bound only when a separately approved converter path applies. |
| Invocation context | `ModelAdapterExecutionContext` carries invocation/correlation identity, monotonic deadline, cancellation token, effective limits, `ModelInputResolver`, and `ModelOutputPublisher`. Resolver access and staged output authority are scoped to one invocation. |
| Generation | `ModelGenerationRequest` carries ordered input parts, output mode/format, and bounded generation parameters. `ModelGenerationResult` carries the exact `ModelAdapterIdentity`, optional normalized final text, and zero or more opaque `ModelMediaOutputHandle`s; result validation requires the exact outputs declared by the selected variant. `ModelGenerationAdapterProtocol.generate(request, *, context)` returns that result synchronously or awaitably, matching the declared execution mode. |
| Decision | `ModelDecisionRequest` carries ordered input parts and questions; each question has a declared answer contract, options, units, and bounds as applicable. `ModelDecisionResult` carries the exact `ModelAdapterIdentity` and exactly one typed `ModelDecisionAnswer` per requested question, in order; each answer binds its `question_id`. `ModelDecisionAdapterProtocol.decide(request, *, context)` returns that result synchronously or awaitably, matching the declared execution mode. |

`ModelAdapterLimits` carries receiver-enforceable optional bounds for input
bytes/tokens/part counts, decoded image pixels, audio/video duration and item
counts, output tokens/bytes/audio samples or duration, decision question and
option counts, and result bytes. It records runtime working-set and execution-
time limits as host-enforced qualification declarations, separate from DAR
receiver-enforced bounds. A missing DAR-enforceable bound denies admission for
requests that require it; the host effective limit supplies the bound when the
profile leaves it unset and can only lower an explicit profile bound. If
neither source provides a required bound, admission is denied. Host evidence
must establish the declared runtime limits and cooperative cancellation/cleanup
behavior before a profile is available.

`ModelDecisionAnswer` is a closed tagged union with these payload variants:

- `ModelChoiceAnswer` selects one declared option; `ModelScoreVectorAnswer`
  retains option order, values, score semantics, and calibration evidence;
  `ModelAbstentionAnswer` is distinct from a valid no-match or parse failure.
- `ModelTextExtractionAnswer` carries nullable extracted text, found
  probability, source span, and optional JSON pointer.
  `ModelDateExtractionAnswer` carries a nullable calendar date, raw text,
  found probability, parse state, and evidence.
  `ModelNumericEstimateAnswer` carries nullable parsed value, raw text, unit,
  found probability, parse state, and optional interval tagged as inclusive
  bounds or central quantiles. Missing value, parse failure, and abstention
  remain different states.
- `ModelOptionSelectionAnswer` carries selected option IDs and optional
  per-option probabilities tagged as a normalized distribution or independent
  probabilities; the independent values need not sum to one.
  `ModelOrdinalRatingAnswer` carries the finite rating, ordered level labels,
  median/mean/argmax readout, optional level distribution, and separate
  confidence where supplied.
  `ModelProbabilityAnswer` carries a scalar event probability, including
  d1's P(yes) form.
- `ModelSpatialAnswer` carries ordered regions with optional boxes, each
  region's presence probability and localization confidence, plus optional
  collection `count`, `at_least`, and per-k P(count ≥ k) values. It preserves
  exact-count versus lower-bound semantics.

`ModelDecisionMeasure` keeps probability, calibrated probability, confidence,
and ranking-score meanings distinct. A calibrated probability requires its
exact declared calibration basis. Probability distributions, independent
per-option probabilities, and confidence values retain their distinct
normalization rules; each such value carries the appropriate measure tag and
calibration basis when applicable. No adapter may substitute one measure for
another or return raw vendor objects.

Evidence is a separate tagged union: `TextSpanEvidence` identifies the exact
input part and zero-based, start-inclusive/end-exclusive Unicode-scalar
offsets into the part's exact text projection, with an optional JSON pointer;
`ImageRegionEvidence` identifies the image part and normalized
canonical-display box; `VideoRegionEvidence` adds an integer presentation
timestamp in milliseconds; `AudioIntervalEvidence` identifies an audio part
and a non-empty millisecond interval. Evidence cannot point to a different
invocation or to a part omitted from the request. If a processor cannot map its
offset or coordinate frame losslessly to these source parts, that evidence
form is unavailable for the profile.

#### Result validation and compatibility mapping

Before dispatch, DAR validates the selected binding identity and descriptor
digest, the exact capability variant, question contracts, unique input-part
and question IDs, declared output mode, and the receiver's stricter limits.
After dispatch, it requires the result identity to equal the selected profile;
decision answer IDs must equal the requested question IDs in order with no
duplicates or omissions. Every answer discriminant must be allowed by both the
variant and that question's answer contract. Choices and selections must name
declared option IDs; numeric values, intervals, boxes, timestamps, durations,
and probabilities must be finite and within the declared units/bounds. A
probability vector follows its declared normalized or independent semantics;
calibration evidence must match the selected material identity. Evidence spans
must be inside the exact rendered source part, media references must belong to
the active invocation, video timestamps and audio intervals must fit the
declared media duration, and spatial values must use the declared canonical
coordinate frame. Invalid values fail closed before routing or publication.

Legacy `DecisionModelResult` conversion preserves its identity, ordered
question IDs, choice IDs, score values/order/semantics/calibration ID, and
abstention state. It does not invent evidence or a richer answer. The external
v1 text projection remains on its existing façade path, which preserves the
exact descriptor digest, `OpenAIModelRequest` and `ModelResponse` shapes,
response-format validation, redaction, timeout/cancellation behavior, and tool
coordinator re-entry.

#### Admission, material authority, and lifecycle

The host selects and constructs one exact binding before invocation. DAR
compares the immutable descriptor/profile digest and host attestation, checks
operation, modality combination, output form, execution mode, permitted use,
and effective bounds, then validates all handles before materialization. Host
attestation is an assertion about already-loaded objects, not cryptographic
proof of their weights or executable code; DAR does not load model assets or
inspect opaque runtime objects. The host owns model/runtime/processor/codec
lifetime. DAR owns invocation handles, resolver access, staging, validation,
publication, redacted errors, and tracing. These model-adapter handles are
separate public capabilities even if an implementation later reuses internal
sealed-storage primitives.

The resolver is callable only while its invocation is active and only for
bound media references; each reference is consumed at most once. The adapter
may use the returned in-memory value during the call but must not retain it.
The output publisher accepts only declared modality/format data within the
effective byte/duration/sample limits, stages it privately, and returns opaque
staged handles. DAR validates the complete result before atomically promoting
all staged handles. Any failure, cancellation, or late result discards staged
outputs; no handle enters workflow state before promotion. Invocation cleanup
revokes resolver and publisher capabilities, releases reservations, and clears
DAR-owned temporary buffers. It cannot erase copies or reclaim memory owned by
a trusted in-process runtime.

The final context check immediately before publication is the last cooperative
cancellation observation point. A cancellation detected there discards staged
outputs. Once the synchronous publication attempt begins, an atomic promotion
that succeeds wins a concurrent cancellation race and returns a completed
result; the facade does not roll back already-published handles.

Admission failures are rejected before dispatch. Adapter exceptions map to a
redacted adapter-failure error; malformed results map to a redacted
result-validation error; cancellation, deadline expiry, and cleanup failure
retain distinct package-owned error categories. Lifecycle states are
`rejected`, `completed`, `cancelled`, `deadline_exceeded`, `adapter_failed`,
`invalid_result`, and `cleanup_failed`. Only `completed` publishes output
handles; cleanup failure publishes none. Underlying exception text and model
or media payloads never enter public errors or traces.

Deadline and cancellation are admission/publication controls plus a
cooperative signal to the host-owned runtime. DAR checks them before dispatch
and after adapter return, revokes media/output authority when cancellation or
expiry is observed, suppresses late results, and cleans up DAR-owned temporary
buffers and staged outputs. This contract does not promise forced termination
of trusted in-process inference, a hard per-call completion deadline, or
erasure/reclamation of runtime-owned tensors and caches. The host/runtime owns
and must evidence working-set/time enforcement and cooperative stop/cleanup
behavior. A profile without that evidence remains unavailable. An isolated
worker may additionally be terminated and reaped by its existing owner.

#### Compatibility projections

`dar.external-model.v1` remains byte-for-byte unchanged as a descriptor and
wire identity. Its in-memory capability projection is generation with text
input/output, the existing response formats, execution modes, limits, and
structured-output/tool-calling flags. `ExternalModelAdapterFacade` continues
to call `create_response(OpenAIModelRequest)`, preserve the same request and
response types, normalize JSON-schema results, redact metadata, and re-enter
the existing tool coordinator. The projection shares admission rules without
adding required fields or multimodal values to v1.

The existing `DecisionModelBinding`, request/result constructors, adapter call
shape, `DecisionModelUse`, and workflow choice/score routing remain supported.
An explicit lossless projection maps legacy choice to one selected option,
legacy score vectors to an ordered tagged score vector with the same semantics
and calibration ID, and abstention to the empty abstained status. It does not
infer probability, calibration, media evidence, or typed extraction from a
legacy result.

#### Six-profile evidence disposition

| Profile(s) | Mapping evidence and design limit |
| --- | --- |
| [LFM3-1.7B](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/profile-feasibility/profiles/lfm3-1.7b.md) | Text-to-text generation maps to `ModelGenerationRequest`/`Result`; candidate Transformers `5.26.0.dev0` is not selected. Only cooperative stopping hooks are source-evidenced; no hard in-process cancellation, runtime compatibility, or host object attestation is proved. |
| [LFM3-VL-2B](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/profile-feasibility/profiles/lfm3-vl-2b.md) | Text/image/video-to-text generation uses the same operation. Candidate video timestamps are derived from sampled frames and formatted to 0.1 seconds; the generic video evidence type remains integer milliseconds, but this source cannot justify finer precision. Runtime, decoder, media limits, and cancellation remain unresolved. |
| [LFM3-Audio-2B](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/profile-feasibility/profiles/lfm3-audio-2b.md) | Text/audio-to-final-text and/or-audio generation maps to the same result; source-backed decoded audio is mono float at 24 kHz with 12 codec codebooks. Container/encoding and hard size/duration bounds remain unresolved; source rejects custom stopping criteria and non-inert `max_time`. |
| [LFM3-Omni-2B](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/profile-feasibility/profiles/lfm3-omni-2b.md) | Text/image/video/audio-to-final-text and/or-audio generation maps to the same operation. Only individually documented combinations may be advertised; video timing is sampled/rounded and many modality combinations, limits, and output encoding remain unknown. Source rejects custom stopping criteria and non-inert `max_time`. |
| [d1-2B](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/profile-feasibility/profiles/d1-2b.md) | Decision mapping must preserve `noul` P(yes), mutually exclusive choice probabilities, independent multi-choice probabilities, ordinal score/readout/distribution, extraction found probabilities, date/number units and quantile interval meaning, and box presence versus localization confidence. JSON spans refer to the rendered JSON state; mapping them to an exact request part and box coordinates to canonical orientation must be proven in ADP-M2. Video evidence and audio intervals are not exposed by this profile source. |
| [d1-Omni-2B](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/profile-feasibility/profiles/d1-omni-2b.md) | Same typed-answer mapping as d1 with text/JSON, image, and audio input; video remains excluded by the approved adapter spec. Source exposes no audio interval evidence. Object association, runtime compatibility, synchronous cancellation, and source-part/coordinate mapping remain unresolved. |

The three candidate Transformers versions remain per-profile evidence, not a
selected shared runtime or dependency lock. The adapter may require separate
optional environments; ADP-M2 must name the supported packaging choice. No
profile is presently available or qualified. Any d1 value or evidence form
that cannot be mapped losslessly remains unsupported for that profile and is
returned to D1.3 for a contract/scope decision if it conflicts with the
approved required answer coverage.

**Lifecycle decision recorded — 2026-12-01:** The user selected host-owned
in-process runtimes with cooperative cancellation and narrower DAR guarantees.
The spec now distinguishes receiver-enforced DAR-owned data/buffer bounds and
publication controls from host/runtime-enforced working-set and execution-time
limits. DAR signals cancellation, revokes resolver/output authority, suppresses
late results, and cleans DAR-owned buffers and staged outputs; it cannot force
stop in-process inference or reclaim runtime-owned memory. Host/runtime evidence
is required before a profile is available.

Other owners: runtime owners must demonstrate cancellation and cleanup or leave
the profile unavailable; ADP-M2 must resolve decoded-video timing, audio
publication format/bounds, d1 JSON-part identity and spatial transforms, and
per-profile dependency packaging. These remain unproven by the candidate design.

**Candidate-design audit — 2026-12-01:** an independent documentary audit found
that independent modality/output sets could over-admit combinations, d1
numeric extraction and multi-box results needed explicit states/fields, and
media-handle issuer/material bindings needed to be stated. The candidate design
above now records an exact capability-variant relation, nullable parse-state
answers and collection-level spatial measures, and receiver-private issuer and
material bindings. These clarify FR-001/003/004/006/007 without changing
approved acceptance criteria. The lifecycle boundary is now explicit in the
approved spec amendment above; no known contract-level D1.2 blocker remains.

## Scope and ownership

### In scope

1. Provider-neutral capability and modality values, separate generation and
   decision operations, and typed general decision answers.
2. The text-only projection of `dar.external-model.v1`, with v1 wire identity
   and behavior unchanged, including JSON-schema and tool-call semantics.
3. Receiver-created media input handles, scoped materialization, validation,
   bounds, normalized media output handles, cleanup, redaction, and failure
   behavior for the new Python adapter boundary.
4. Compatibility adapters or validators that let existing
   `DecisionModelRequest`/`DecisionModelResult` and model façade callers keep
   working through an explicit mapping.
5. Fake-backed contract coverage, public exports/documentation, a built DAR
   artifact, and its immutable source revision for the sibling adapter.

### Out of scope

- Changes to `dar.multimodal-runner.v1`, its sealed workflow, converters,
  workers, or material-lock responsibilities.
- Model loading, provider SDKs, checkpoint names, codecs, processor code, or
  hardware support in DAR core.
- A new serialized external multimodal plugin protocol or changes to the
  `dar.external-model.v1` wire contract.
- Streaming, persistent model sessions, remote-code loading, or automatic
  adapter/model fallback.
- Implementation tasks or source changes before this plan is approved.

## Architecture and data flow

1. The host selects one immutable adapter identity and validates its capability
   profile against the requested operation, modalities, output mode, and
   limits before dispatch.
2. Text and JSON-compatible state pass as bounded values. Binary inputs use
   receiver-created opaque references bound to the selected adapter and
   invocation; a scoped resolver grants access only during that invocation.
3. A generation adapter returns text and, only when declared, bounded media
   outputs through receiver-owned handles. DAR validates ownership, format,
   size, declared modality, and result shape before publication.
4. A decision adapter returns one typed answer per requested question. DAR
   validates identity, ordering, declared answer kind, options, numeric bounds,
   source-relative evidence, and modality-specific coordinates before use.
5. Existing text external adapters project to the shared capability profile
   with text input/output, their existing operations/formats, and their exact
   declared capabilities. Their wire descriptor, requests, responses, and
   tool-call coordinator remain v1-compatible.
6. Existing choice/score decision adapters use an explicit lossless mapping
   where possible. No existing result is silently reinterpreted as a richer
   calibrated or multimodal answer.
7. DAR owns admission, validation, bounded execution context, cancellation,
   errors, cleanup, tracing, and publication checks. Client-owned adapters
   retain runtime/model loading; DAR does not claim to erase bytes copied by a
   trusted in-process adapter. Untrusted code requires an existing isolated
   worker boundary.

### Design decisions required before provisional API freeze

M1 must record the public type/module names and settle these mechanics against
current code before any contract implementation begins:

- Reuse only the handle structure and receiver-owned materialization behavior
  whose issuer, invocation, expiry, one-shot use, and cleanup guarantees match
  this contract. Do not pass the workflow runner's `converter_input` handle as
  a model-adapter media reference by implication.
- Keep the new generation request/result protocol separate from
  `DARExternalAdapterProtocol`; its v1 façade remains the text-only adapter.
- Extend or bridge decision values without changing existing constructors or
  routing semantics unless an additive compatibility mapping is proven.
- Store coordinate, timestamp, text-offset, interval, score, and calibration
  semantics in the validated public contract, not provider-specific code.

If M1 cannot preserve these boundaries with additive changes, stop at M1 and
return a design decision for approval before implementing a breaking surface.

## Milestones

### DAR-M1 — Freeze API and material-lifecycle design

**Dependencies:** approved discovery/design tasks; the relevant per-profile
source and answer-semantic evidence from ADP-M1 must be available before M1
freezes the public contract.

**Touch points:** `external_adapter.py`, `decision_models.py`,
`multimodal_model_runner.py`, workflow-host sealed artifact input/output
helpers, their specs, and package exports.

1. Trace the current caller-owned model binding, v1 façade, decision binding,
   sealed input materializer, and sealed output publisher.
2. Select public module/type names and record the exact adapter call shape,
   media handle binding fields, resolver lifetime, output ownership, and
   compatibility mappings in the plan or a contract document owned by this
   spec.
3. Confirm that v1 remains a text-only profile and does not require a wire
   version change. Record any unresolved runtime or semantic facts that could
   change the generic contract; do not freeze over them.

**Provisional freeze (D1.2):** the design record resolves public names, API
shapes, compatibility, host/media authority, lifecycle, and typed-answer
semantics against D1.1 and all six pinned ADP-M1 records. For each remaining
unknown, state whether it could change the generic contract or only profile
availability/qualification, with an owner. Do not freeze over a generic
contract or authority gap; reconcile any required semantic change with the
approved spec before continuing.

**DAR-M1 exit (D1.3–D1.4):** the provisional design has been reviewed against
the adapter's six-profile mapping and accepted, or any affected D1.2 decision
has been reopened and reconciled; no known semantic or authority gap remains,
and no workflow-runner ownership leaks into client adapters. Runtime
compatibility and qualification unknowns may remain only as explicit profile
availability blockers when they do not change generic contract semantics.

### DAR-M2 — Add shared capabilities and Python operation contracts

**Dependencies:** D1.2 provisional design freeze and D1.3 review, plus a
reviewed provisional ADP-M2 mapping of all six profiles. A generic contract,
semantic, or authority gap stops contract implementation until the DAR and
adapter plans/specs are reconciled. Profile feasibility/qualification blockers
remain explicit and do not imply support.

**Touch points:** package-owned model adapter contract module, `__init__.py`,
`external_adapter.py`, `decision_models.py`, and focused contract tests.

1. Write focused failing tests for immutable capability identity/digest,
   operation and modality admission, execution modes, limits, closed values,
   and unsupported combinations.
2. Add the additive generation and decision adapter protocols and shared
   provider-neutral value types.
3. Add the text-only v1 projection and test descriptor, text/JSON-schema,
   response normalization, tool-call coordinator reentry, cancellation,
   timeout, and redaction parity.
4. Add explicit compatibility mapping for current choice/score/abstention
   bindings and reject undeclared capabilities before adapter invocation.

**Exit:** legacy v1 and decision tests pass unchanged; new tests prove text-only
profiles preserve wire and observable behavior, and unsupported operations do
not dispatch.

### DAR-M3 — Bind multimodal input and output lifecycle

**Dependencies:** DAR-M1 and DAR-M2.

**Touch points:** selected receiver-owned input/output handle services, model
adapter execution façade, cleanup/error shaping, and focused lifecycle tests.

1. Write failing tests for forged, stale, replayed, wrong-owner, wrong-modality,
   expired, oversized, or invocation-mismatched handles and for resolver
   revocation on success, error, timeout, and cancellation.
2. Implement scoped input resolution and bounded media outputs without
   exposing bytes, paths, or native runtime objects in workflow state or
   diagnostics.
3. Add tests for output ownership/format/size checks, failed publication,
   abandoned output cleanup, and redaction.
4. Verify that process-isolation guarantees are claimed only where a worker is
   actually terminated and reaped.

**Exit:** no invalid handle reaches the adapter; terminal paths revoke
resolution authority; invalid or unpublished outputs do not escape; tests do
not claim secure erasure of in-process copies.

### DAR-M4 — Add typed multimodal decision validation

**Dependencies:** DAR-M1, DAR-M2, and DAR-M3. Media and decision types share
the same public contract boundary, so typed-decision implementation follows
the lifecycle API freeze and integration rather than racing it.

**Touch points:** decision value validation, decision invocation in
`executor.py`, exports, and `tests/test_decision_models.py` plus focused
executor tests.

1. Write failing tests for per-question answer declarations, identity/order,
   cardinality, choice/selection option membership, finite estimates and
   inclusive bounds, score semantics/calibration basis, text evidence offsets,
   audio intervals, image/video regions, display orientation, and video
   timestamps.
2. Implement typed provider-neutral answers and validation; keep domain
   interpretation outside DAR.
3. Prove current choice, score, and abstention callers preserve existing
   behavior and malformed results fail before workflow routing.

**Exit:** all accepted answer forms have deterministic valid/invalid cases;
legacy decision adapters retain their compatibility contract.

### DAR-M5 — Package and hand off the stable contract

**Dependencies:** DAR-M2, DAR-M3, DAR-M4, and ADP-M2's final six-profile
mapping recheck against the implemented public exports and validator tests.

**Touch points:** public docs authored under `docs/files/`, package exports,
`pyproject.toml`/release metadata as needed, and adapter interoperability
fixtures.

1. Add user-facing API guidance and an interoperability fixture demonstrating
   text-only generation, one multimodal generation request/result, and one
   typed decision request/result using only exported public types.
2. Run focused and full DAR validation and build a distributable package.
3. Record the exact immutable source revision, package version, wheel digest,
   and successful public-contract fixture for the adapter plan. The fixture
   demonstrates the public import/consumption surface; the adapter repository
   pins and verifies the exact artifact in its later ADP-M3.1 gate. Do not rely
   on an unversioned local tree or private module. Do not create/push a tag or
   publish to an external registry
   as part of this milestone; that requires a separate explicit release gate.

**Handoff evidence (2026-12-01):** source revision
`98d8a1a8bac1ab6b06d28f7c62a57811a915b667`; package
`dynamic-agent-runner` 0.3.0; wheel
`dist/dynamic_agent_runner-0.3.0-py3-none-any.whl`; SHA-256
`3d7fd1a0fa36c75feef7a6964bc6dfd6a04f6f469cf90632f4499fcb88f397fd`.
Built with `poetry build --format wheel`; the full suite now passes 3063 tests
with 3 skipped and 7 deselected, including sync/awaitable in-call cooperative
cancellation classification. The sibling adapter plan records the
final six-profile mapping witness; its public API fixture passes. Adapter
installation is the next ADP-M3.1 step and is not a DAR-M5 completion gate.

**Exit:** the contract is exported, documented, packaged, the sibling adapter
can consume it using only the public API, and ADP-M2's reviewed six-profile
mapping has no semantic gap. Validation evidence is recorded before the DAR
feature is marked complete. The interoperability fixture created in this
milestone is handed to ADP-M3; it is not a prerequisite for ADP-M2. External
publication remains separately gated.

## Cross-repository sequencing agreement

| Work | May start when | Must wait for |
| --- | --- | --- |
| ADP-M1 backend/profile feasibility research | Both specs and plans approved; discovery tasks separately approved | Provide pinned modality and answer-semantic evidence before DAR-M1 freezes; unknown runtime feasibility remains an implementation stop condition |
| DAR-M1 API/material-lifecycle design | Both plans and discovery/design task lists approved | D1.2 provisionally freezes the design from ADP-M1 evidence; D1.3 reviews the six-profile mapping before M1 exit; contract-changing gaps return to spec reconciliation |
| ADP-M2 provisional profile-to-contract mapping | D1.2 provisional design freeze | Complete all six rows and distinguish contract/authority gaps from profile feasibility/qualification blockers before DAR-M2 starts |
| ADP-M2 final mapping recheck | DAR-M2, DAR-M3, DAR-M4 exports, validators, and contract-test results available | Complete before DAR-M5 exit and before ADP-M3 implementation; does not depend on the M5 interoperability fixture |
| ADP-M3 adapter implementation | DAR-M2, DAR-M3, and DAR-M4 complete and consumable package available | No adapter-local imitation of pending DAR types |
| ADP-M4 six-profile qualification | ADP-M3 fake-backed profiles pass | Exact checkpoint, processor, and runtime revisions admitted for each profile |

Both repositories keep implementation status separate. DAR contract completion
does not mean all LFM3 variants are supported; an adapter qualification failure
does not weaken the generic DAR contract.

## Verification strategy

- **Contract/unit:** focused deterministic fake tests for profile validation,
  legacy compatibility, typed result validation, handle lifecycle, publication,
  redaction, timeout, and cancellation.
- **Integration:** exercise the public adapters through DAR's existing client
  execution path; prove invalid requests fail before dispatch and tool calls
  re-enter the existing coordinator.
- **Regression:** run the existing external adapter and decision model test
  suites without changing their accepted public behavior.
- **Cross-repository:** build/install the DAR artifact from the recorded
  immutable source revision in the adapter environment and run the public
  interoperability fixture. No live
  model or Hugging Face calls occur in ordinary tests.
- **Known commands:** run the existing focused suites, the full suite, lint, and
  build. The focused test command is:

  ```bash
  poetry run pytest \
    tests/test_external_adapter_protocol.py \
    tests/test_decision_models.py -q
  ```

  Also run `poetry run pytest -q`, `poetry run ruff check src tests`, and
  `poetry build`.
- **TDD:** every implementation behavior starts with focused failing tests;
  record the failing result before implementation and the passing command after.

## Risks and mitigations

| Risk | Impact / trigger | Mitigation and gate | Owner |
| --- | --- | --- | --- |
| Handle reuse creates a second authority model | Media can escape the invocation or conflict with workflow-runner ownership | M1 compare the issuer/binding/revocation semantics; reuse only matching primitives; fail closed before API freeze otherwise | DAR |
| In-process adapter copies media bytes | Resolver revocation could be mistaken for secure erasure | State the trusted-process limit; prohibit retention contractually; require isolated worker termination for erasure claims | DAR |
| Text v1 projection drops capabilities | Existing structured output or tool calls regress | AC-001 parity matrix and unchanged v1 tests block M2 exit | DAR |
| Typed answer normalization changes meaning | Evidence coordinates, scores, or calibration become ambiguous | Define source references and units; reject unsupported answer mappings; consumer mapping gate in ADP-M2 | DAR + adapters |
| DAR artifact and adapter pin drift | Adapter imports unavailable names or version | Build one consumable artifact and public fixture before ADP-M3; update pins only after contract passes | Both |
| Runtime support varies across six profiles | Family package overstates tested support | Keep profiles unavailable until individually qualified; all-six claim waits for six passing rows | Adapters |

## Rollback and compatibility

- Keep `dar.external-model.v1` descriptor, wire values, and text-only
  semantics unchanged. If shared validation breaks parity, retain or restore
  the v1 façade while correcting the new projection; do not add multimodal
  fields to v1.
- Preserve existing decision constructors and behavior through explicit
  mappings. If lossless mapping is impossible for a legacy call, stop and
  revise the compatibility design before merging.
- Add new public APIs additively. Do not delete the existing multimodal runner
  or sealed workflow paths.
- Adapter users select only individually qualified profiles; no automatic
  fallback is allowed.

## Plan approval gate

The user confirmed revised AC-008, approved the plans, and later approved both
implementation task lists on 2026-12-01. DAR-M1 and the provisional six-profile
ADP-M2 mapping are complete; implementation is authorized under the approved
task list. IMPL-DAR-001–010 and DAR-M1–M5 are complete, including the final
ADP-M2 consumer witness and immutable package handoff. Adapter runtime
qualification remains separately owned by ADP-M4; it does not reopen DAR
contract completion. External release publication requires separate explicit
authorization.

## Review-to-readiness record — 2026-12-01

- Council used the `system-design` triad (Ada, Feynman, Torvalds) in three
  clean, parallel first passes, followed by a challenge round. The panel found
  a circular task-entry phrase around DAR-M1 and found that the former AC-008
  was not tied to DAR completion. These are corrected in the approval gate,
  cross-repository sequence, DAR-M1/M2/M4/M5 dependencies, and spec AC-008.
  The Council agreed feasibility and semantic discovery must inform contract
  freeze; Feynman dissented from the majority that plan approval may precede
  feasibility discovery, arguing that feasibility should block plan approval.
  The adopted boundary permits only discovery/design tasks first; feasibility
  and mapping block implementation approval.
- Ponytail review confirmed the circular gate and missing AC-008 witness, and
  flagged that “publish” could be read as permission to create a GitHub release
  or upload to a registry. M5 now builds and identifies a consumable artifact;
  external publication has its own approval gate. Primary re-review also found
  and removed a dependency cycle in which M5's fixture was required by ADP-M2,
  while ADP-M2 was required to exit M5.
- No code, tests, runtime qualification, tag, upload, or release action was
  performed. The user confirmed revised AC-008, approved both plans for
  discovery/design task creation, and later approved both discovery/design task
  lists. Implementation readiness is not claimed.

## Discovery/design task-list review — 2026-12-01

Council's system-design triad and Ponytail reviewed both proposed task lists.
The review corrected DAR requirement traceability, removed unnecessary
dependencies between independent adapter profile research, and clarified that
each repository maintainer owns edits to that repository's artifacts. These
changes affect task decomposition and ownership only; the approved requirements
and plan milestones remain unchanged. The user approved both discovery/design
task lists on 2026-12-01. Later implementation tasks and source changes remain
gated on a separate approval.

## Discovery execution reconciliation — 2026-12-01

D1.1 is complete and its source route table is recorded above. The sibling
ADP-M1 matrix and six pinned profile records are now complete; all six remain
unresolved for runtime or host/material reasons documented in
[`profile-feasibility.md`](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/profile-feasibility.md).
These records establish source-backed declared modality and answer facts, not
runtime compatibility or qualification. D1.2 is complete. The adapter
maintainer completed the provisional six-profile mapping, and the DAR owner
accepted it at D1.3; no generic semantic or authority gap requires reopening
the design. Cross-repository documentary reconciliation confirmed both
repositories' lifecycle wording and cross-links. Both maintainers prepared
repository-owned [DAR implementation tasks](implementation-tasks.md) and
[adapter implementation tasks](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/implementation-tasks.md)
for user review at that point. The user approved both implementation task
lists on 2026-12-01. DAR-M2 is complete (IMPL-DAR-001–004); DAR-M3 and DAR-M4
are complete (IMPL-DAR-005–008); API guidance and interoperability fixture
are complete (IMPL-DAR-009). DAR-M5 packaging and handoff are complete
(IMPL-DAR-010), with the final six-profile consumer witness recorded in the
adapter plan. All six
profiles remain unresolved/unavailable pending host/runtime and media
evidence. No feature requirements, modality scope, or acceptance criteria
changed.
