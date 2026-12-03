# Multimodal Model Adapter Contracts Discovery and Design Tasks

## Status and authority

- State: discovery/design in progress; D1.1–D1.2 complete, D1.3 next.
- Mode: guided. D1.3 is in progress; source implementation remains gated.
- Source: [approved specification](spec.md) and [coordinated plan](plan.md).
- The user confirmed the clarified AC-008 and approved both coordinated plans
  on 2026-12-01. The user approved this discovery/design task list for
  execution. D1.1–D1.4 are complete; implementation task lists await user approval.
- Scope: DAR-M1 API and material-lifecycle design, informed by the sibling
  adapter's read-only ADP-M1 evidence, then review of provisional ADP-M2
  mapping. No implementation, runtime execution, tests, installation,
  qualification, or release activity is authorized by this list.

## Evidence and change rules

Record the DAR-M1 design in the M1 section of
[`plan.md`](plan.md), adding a linked contract-design note only if the evidence
is too detailed for that section. Keep claims tied to source locations and
cite the sibling's pinned profile evidence. Unknown behavior remains unknown.
If evidence shows the approved requirements or ownership boundaries need to
change, stop at the affected task, propose the spec/plan reconciliation, and
obtain approval before continuing past that boundary.

Validation in this list means documentary review and Markdown/diff hygiene
only. It does not include pytest, imports, installations, model/provider
execution, or qualification.

## DAR-M1 — Freeze API and material-lifecycle design

- [x] D1.1 [discovery] Trace current model and material lifecycle seams.
  - Spec: FR-001/002/006/007/010; AC-001/006/007.
  - Plan: Current state; DAR-M1 touch points and step 1.
  - Depends on: user approval of this task list.
  - Evidence: source-linked route table in this plan covering the v1 external
    adapter descriptor/façade, decision binding/request/result and executor
    call path, multimodal runner boundary, sealed input materializer/output
    publisher, cleanup, cancellation, and package exports. Identify additive
    reuse candidates and ownership/lifecycle mismatches.
  - Validation: verify each route against current source and its owning spec;
    preserve the distinction between caller-owned adapter bindings and the
    workflow runner's sealed converter material.
  - Completion: source route table and ownership/lifecycle disposition recorded
    in the DAR-M1 source evidence section of the plan.

- [x] D1.2 [design] Freeze a provisional public contract and lifecycle design.
  - Spec: FR-001–010; AC-001–007.
  - Plan: Design decisions required before API freeze; DAR-M1 step 2.
  - Depends on: D1.1 and sibling ADP-M1 evidence delivered at ADP T1.7.
  - Evidence: dated provisional design record in this plan with proposed
    module/type names, generation and decision operation shapes, capability
    identity/admission fields and the exact operation × input-combination ×
    output-mode capability relation; receiver-created media reference issuer,
    material, invocation, and expiry binding; resolver authority/lifetime;
    output ownership/publication path; error/cleanup semantics; typed answer
    variants for nullable extraction, parse failure, abstention, measures,
    ordinal distributions, and multi-region counts; evidence units; explicit
    legacy decision mappings; and the text-only v1 projection. Record three decision
    gates: (1) capability admission and legacy compatibility; (2) host
    attestation, media authority, deadlines, cancellation, late-result
    suppression, and resource ownership; (3) typed-answer/evidence meanings
    and units. Trace each to pinned profile evidence; retain unknowns with
    owners and state whether they affect the generic contract or only profile
    availability/qualification.
  - Validation: documentary cross-check against the approved spec, D1.1 route
    table, and all six ADP-M1 evidence rows. Confirm v1 wire identity and
    behavior remain unchanged, no workflow-runner authority leaks into client
    adapters, and no typed answer is guessed or lossy. A profile limitation
    may remain a named availability blocker only when it does not change the
    generic contract. Any necessary semantic or acceptance change returns to
    spec reconciliation and approval.
  - Lifecycle decision: the user selected host-owned in-process runtimes with
    cooperative cancellation and narrower DAR guarantees on 2026-12-01. The
    adopted boundary is recorded in the approved spec amendment and D1.2
    design record; host/runtime evidence remains a profile-availability gate.
  - Completion: candidate API and lifecycle design is reconciled with the
    approved specification and all six pinned ADP-M1 records; no generic
    contract blocker remains. D1.3 reviews the provisional ADP-M2 mapping.

- [x] D1.3 [design checkpoint] Review the provisional six-profile mapping.
  - Spec: FR-001–010; AC-001/005/007/008.
  - Plan: DAR-M2 dependencies; DAR-M1 exit; AC-008.
  - Depends on: D1.2 and sibling adapter ADP T2.3 after provisional ADP-M2.
  - Evidence: dated DAR-owner review in this plan of all six mapping rows
    against the frozen design. Record each gap, incompatibility, unresolved
    semantic claim, disposition, and owner; confirm whether a spec/plan
    reconciliation or implementation-task revision is required.
  - Validation: confirm there is no known semantic or authority gap before
    accepting the candidate contract for DAR-M1 exit. If mapping exposes a
    contract-semantic or authority gap, reopen the affected D1.2 decision and
    reconcile the owning spec/plan before accepting the design. This review is
    provisional design evidence only; it does not satisfy AC-008's completion
    witness, establish runtime
    qualification, or claim implemented conformance.

## Slice exit and later gates

- [x] D1.4 [documentation checkpoint] Close discovery/design records.
  - Spec: AC-008/009; plan approval and completion gates.
  - Plan: DAR-M1 exit and coordinated milestone table.
  - Depends on: D1.1–D1.3 and completion of sibling ADP T1.1–T1.7 and T2.1–T2.3.
  - Evidence: the DAR maintainer reconciles DAR-owned spec/plan changes and
    records the coordinated review with links to the sibling adapter's
    feasibility/mapping evidence. The adapter maintainer reconciles adapter-
    owned artifacts in that repository. Each maintainer prepares their own
    implementation task list for user review; neither list is executed. The
    proposals are [DAR implementation tasks](implementation-tasks.md) and
    [adapter implementation tasks](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/implementation-tasks.md).
  - Validation: trace DAR FR-001–010 and AC-001–009, plus adapter FR-001–011
    and AC-001–009, across the coordinated artifacts. Verify cross-links and
    `git diff --check`. Do not run code tests.

## DAR-M1 mapping and reconciliation — 2026-12-01

The adapter maintainer completed the six-row provisional mapping and recorded
T2.3 in the [adapter plan](../../../dynamic-agent-adapters/specs/lfm3-family-adapter/plan.md).
The DAR owner reviewed all six rows against D1.2: known answer semantics are
represented or explicitly unavailable where evidence identity/precision is
missing; unsupported combinations are excluded; host/runtime lifecycle
qualification remains a profile-availability gate. No generic semantic or
authority gap requires reopening D1.2. D1.3 is accepted as provisional DAR-M1
design exit, not runtime qualification or AC-008's final implementation
witness.

D1.4 cross-repository documentary reconciliation confirmed the approved
lifecycle wording in both specifications, plans, and task lists. The adapter
feasibility records retain unknown runtime and media evidence without claiming
support. Cross-links resolve locally; spec and plan artifacts retain AC-008 as
a later final witness. No requirements or modality scope changed. Implementation
remains gated on separate implementation task lists and user approval.

This list ends before DAR-M2 implementation. Source changes and test execution
require separate approval of the reconciled implementation task lists. DAR-M2
through DAR-M5, final AC-008 mapping evidence, profile runtime qualification,
acceptance, and external publication remain later gated work.

## Initial review-to-readiness record — 2026-12-01

- Council used the `system-design` triad (Ada, Feynman, Torvalds) in independent
  first passes followed by a challenge round. All agreed D1.3 cited adapter-only
  FR-011 as though it belonged to the DAR spec; the reference now covers DAR
  FR-001–010. Ada also identified unclear ownership in D1.4; it now assigns
  repo-specific edits to each maintainer and keeps DAR closeout to DAR-owned
  changes plus coordinated evidence links.
- Ponytail review found the same traceability and ownership problems and
  confirmed the lists otherwise preserve the discovery/design-only gate. No
  requirements, acceptance criteria, or contract scope changed, so the approved
  spec remains unchanged. The coordinated plan remains approved for task-list
  creation; at that review this list awaited user approval. The approval and
  execution state are recorded below.
- Review was documentary only. No tests, installations, runtime execution,
  qualification, or implementation were performed.

## Approval record — 2026-12-01

The user approved this discovery/design task list. Implementation tasks and
source changes remain gated on a later reconciled task list and approval.

## Post-discovery review-to-readiness — 2026-12-01

Council's system-design triad (Ada, Feynman, Torvalds) reviewed the executed
discovery state. They agreed D1.1 and all six ADP-M1 records are evidence, not
runtime qualification. The review clarified that D1.2 records a provisional
design across capability/compatibility, host/media lifecycle, and typed-answer
semantics; D1.3 then accepts that candidate design against the provisional
six-profile mapping or reopens the affected decision before DAR-M1 closes.
Runtime compatibility and profile qualification
may remain blockers only when they do not leave a generic-contract semantic or
authority gap. Ponytail found stale progress/approval wording and an ambiguous
freeze sequence; the current status above and D1.2/D1.3 criteria address them.
No approved requirement or acceptance criterion changed. Source work remains
gated on reconciled implementation task lists and their approval.
