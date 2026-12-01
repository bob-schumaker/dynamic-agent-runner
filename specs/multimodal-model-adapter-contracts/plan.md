# Multimodal Model Adapter Contracts Implementation Plan

## Status and traceability

- Status: Approved for discovery/design task creation (2026-12-01)
- Spec: [`spec.md`](spec.md)
- Discovery: [`discovery.md`](discovery.md)
- Coordinated consumer plan:
  [`lfm3-family-adapter plan`](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/plan.md)
- Approved discovery/design tasks: [`tasks.md`](tasks.md), 2026-12-01.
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

### Design decisions required before API freeze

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

**Exit:** reviewed design note resolves the open API names and lifecycle seam;
ADP-M1 has supplied pinned source evidence for all six profiles' declared
modalities and answer semantics; no unresolved fact that could change the
generic contract is carried forward; no workflow-runner ownership leaks into
client adapters. If semantics differ from the approved spec, obtain a spec
amendment before continuing.

### DAR-M2 — Add shared capabilities and Python operation contracts

**Dependencies:** DAR-M1 and a reviewed provisional ADP-M2 mapping of all six
profiles to the frozen design. A mapping gap stops contract implementation
until the DAR and adapter plans/specs are reconciled.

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
   and successful contract fixture for the adapter plan. The adapter may pin
   that exact source revision; do not rely on an unversioned local tree or
   private module. Do not create/push a tag or publish to an external registry
   as part of this milestone; that requires a separate explicit release gate.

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
| DAR-M1 API/material-lifecycle design | Both plans approved; discovery/design tasks approved | Relevant ADP-M1 semantic evidence; unresolved contract-changing facts block M1 exit |
| ADP-M2 provisional profile-to-contract mapping | DAR-M1 design frozen | Complete and review all six rows before DAR-M2 starts; any semantic gap returns to DAR-M1/spec reconciliation |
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

The user confirmed the revised DAR spec AC-008 and approved this plan together
with the sibling adapter plan on 2026-12-01. This approval permits creation of
discovery/design tasks only: DAR-M1 and ADP-M1, followed by the provisional
ADP-M2 mapping after DAR-M1. It does not authorize source implementation. After
those tasks, reconcile any evidence-driven spec or plan changes and obtain
explicit approval of the implementation task list before DAR-M2 or any source
changes begin. The final ADP-M2 mapping and immutable DAR artifact remain hard
completion/consumer gates. External release publication requires separate
explicit authorization.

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
