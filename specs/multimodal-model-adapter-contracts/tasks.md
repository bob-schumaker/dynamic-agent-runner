# Multimodal Model Adapter Contracts Discovery and Design Tasks

## Status and authority

- State: approved for discovery/design execution (2026-12-01).
- Mode: guided. No task below has been executed.
- Source: [approved specification](spec.md) and [coordinated plan](plan.md).
- The user confirmed the clarified AC-008 and approved both coordinated plans
  on 2026-12-01. That authorized discovery/design task-list creation; the user
  later approved this list for execution. No task has started.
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

- [ ] D1.1 [discovery] Trace current model and material lifecycle seams.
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

- [ ] D1.2 [design] Freeze the public contract and lifecycle decisions.
  - Spec: FR-001–010; AC-001–007.
  - Plan: Design decisions required before API freeze; DAR-M1 step 2.
  - Depends on: D1.1 and sibling ADP-M1 evidence delivered at ADP T1.7.
  - Evidence: dated design record in this plan with proposed module/type names,
    generation and decision operation shapes, capability identity/admission
    fields, receiver-created media reference binding, resolver authority and
    lifetime, output ownership/publication path, error/cleanup semantics,
    decision answer/evidence units, explicit legacy decision mappings, and
    the text-only v1 projection. Trace material semantics to source-backed
    evidence for every relevant profile; retain explicit unknowns and owners.
  - Validation: documentary cross-check against the approved spec, D1.1 route
    table, and all six ADP-M1 evidence rows. Confirm v1 wire identity and
    behavior remain unchanged, no workflow-runner authority leaks into client
    adapters, and no typed answer is guessed or lossy. Any necessary semantic
    change returns to spec reconciliation and approval.

- [ ] D1.3 [design checkpoint] Review the provisional six-profile mapping.
  - Spec: FR-001–010; AC-001/005/007/008.
  - Plan: DAR-M2 dependencies; DAR-M1 exit; AC-008.
  - Depends on: D1.2 and sibling adapter ADP T2.3 after provisional ADP-M2.
  - Evidence: dated DAR-owner review in this plan of all six mapping rows
    against the frozen design. Record each gap, incompatibility, unresolved
    semantic claim, disposition, and owner; confirm whether a spec/plan
    reconciliation or implementation-task revision is required.
  - Validation: confirm there is no known semantic or authority gap before
    DAR-M2 source work. The review is provisional design evidence only; it
    does not satisfy AC-008's completion witness, establish runtime
    qualification, or claim implemented conformance.

## Slice exit and later gates

- [ ] D1.4 [documentation checkpoint] Close discovery/design records.
  - Spec: AC-008/009; plan approval and completion gates.
  - Plan: DAR-M1 exit and coordinated milestone table.
  - Depends on: D1.1–D1.3 and completion of sibling ADP T1.1–T1.7 and T2.1–T2.3.
  - Evidence: the DAR maintainer reconciles DAR-owned spec/plan changes and
    records the coordinated review with links to the sibling adapter's
    feasibility/mapping evidence. The adapter maintainer reconciles adapter-
    owned artifacts in that repository. Each maintainer prepares their own
    implementation task list for user review; neither list is executed.
  - Validation: trace DAR FR-001–010 and AC-001–009, plus adapter FR-001–011
    and AC-001–009, across the coordinated artifacts. Verify cross-links and
    `git diff --check`. Do not run code tests.

This list ends before DAR-M2 implementation. Source changes and test execution
require separate approval of the reconciled implementation task lists. DAR-M2
through DAR-M5, final AC-008 mapping evidence, profile runtime qualification,
acceptance, and external publication remain later gated work.

## Review-to-readiness record — 2026-12-01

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
  creation; this task list is proposed and awaits user approval before execution.
- Review was documentary only. No tests, installations, runtime execution,
  qualification, or implementation were performed.

## Approval record — 2026-12-01

The user approved this discovery/design task list. Implementation tasks and
source changes remain gated on a later reconciled task list and approval.
