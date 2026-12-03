# Multimodal Model Adapter Contracts Discovery

## Outcome

Define reusable DAR contracts for generation and typed decisions across text
and multimodal inputs, while preserving the existing text-only external
adapter behavior. The sibling `dynamic-agent-adapters` repository will provide
the first family implementation through LFM3's six variants.

## Confirmed component manifest

The user requested two specifications, establishing these planning components:

| ID | Component | Responsibility | Dependency |
| --- | --- | --- | --- |
| DAR-1 | `multimodal-model-adapter-contracts` | Define provider-neutral modality/capability contracts, a text-only compatibility profile, and multimodal typed-decision requests/results in DAR. | None |
| ADP-1 | `lfm3-family-adapter` | Implement LFM3 family profiles that exercise DAR's generation and decision contracts across all six variants. | DAR-1; the adapter spec must conform to the DAR contract. |

Shared decision: input media, capability declaration, bounds, and execution
lifecycle are DAR-owned concepts; generation and decision remain distinct
operations with distinct result types. LFM3 checkpoints, processors, codec,
runtime bindings, and provider-specific translation remain adapter-owned.

## Existing contract context

- DAR's `dar.external-model.v1` descriptor and normalized request/response are
  explicitly text-only. Preserve that wire contract; do not silently widen its
  meaning.
- DAR's `dar.multimodal-runner.v1` is a separate sealed, material-bound
  workflow runner. The new model-adapter contracts must not replace or weaken
  its material, converter, worker, and output-publication guarantees.
- `DecisionModelRequest` currently carries JSON-compatible context and finite
  questions; `DecisionModelResultItem` carries a choice, scores, or abstention.
  It cannot represent media inputs or the richer typed responses described for
  d1 models.
- The user confirmed the two-component split by asking for one DAR spec and one
  adapter spec that exercises it.

## Assumptions and unresolved planning decisions

- The six target checkpoints are LFM3-1.7B, LFM3-VL-2B, LFM3-Audio-2B,
  LFM3-Omni-2B, d1-2B, and d1-Omni-2B.
- The adapter distribution will expose explicit per-variant capabilities; it
  will not imply that the six checkpoints are one interchangeable runtime
  model.
- Backend/runtime support and exact public Python type names are plan-stage
  decisions. This feature adds public Python contracts only; any serialized
  external multimodal protocol requires a separate spec and version decision.
- LFM3 integration is local/model-material-bound in the first slice. The
  adapter must not download weights, execute unpinned model code, or select a
  fallback model implicitly.

## Review-to-readiness record — 2026-12-01

Council and Ponytail review found this discovery record incorrectly left a new
serialized protocol decision open despite the spec explicitly excluding one.
The statement is corrected above. The DAR specification remains Draft pending
user approval; no planning or implementation is authorized yet.
