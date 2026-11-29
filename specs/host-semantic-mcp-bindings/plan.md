# Host Semantic MCP Bindings Plan

## Status

Approved for implementation on 2026-11-28. The separate local-model source
portability decision is outside this contract.

## Goal

Replace the Fastmail profile-ID dispatch branch with an opt-in host-installed
semantic transform that remains bound to one declared tool and one reviewed
read-only MCP target.

## Delivery order

### M1 — Freeze the transform contract

1. Approve the host registration entry point, immutable binding value, callback
   arguments, model-facing input/output schemas, and proposed JSON bounds: the
   MCP `max_response_bytes` ceiling (at most 1 MiB), depth 32, and 100,000
   total JSON nodes. **Complete:** user approval recorded on 2026-11-28.
2. Preserve generic pass-through for tools without a registered semantic
   binding. Require exact declared workflow tool ID, reviewed remote name, and
   read-only binding match for transformed tools.
3. Keep callback code host-installed and host-owned; workflow package content
   cannot declare or replace callbacks. Registrations for unrelated tool IDs
   remain dormant; a matching tool ID must match the sealed remote target.

### M2 — Test and implement composition

1. Add fake-only tests first and observe RED for duplicate/missing/mismatched
   registration, invalid model arguments, invalid builder output, stale
   binding/surface, invalid projected output, oversized output, hostile remote
   result, and invocation-limit exhaustion.
2. Implement bounded JSON traversal before schema validation; preserve the
   current transport response-byte cap and shared workflow call counter.
3. Map callback and validation failures to package-owned errors without
   returning raw remote content or callback exception text to the model.
4. Route explicitly registered semantic bindings through the generic host
   registration path and preserve ordinary pass-through. Retain the legacy
   Fastmail adapter-ID fallback until examples acceptance passes and M2.4b
   removes it.

### M3 — Integrate and remove duplicate Fastmail host code

1. Adapt Fastmail query/result functions to the approved generic callback
   contract and register them by declared tool/remote target.
2. Run focused MCP and runner suites, full pytest, Ruff, and diff checks.
3. Extract the examples-owned Fastmail source only after the local DAR wheel
   contains the approved contract and examples acceptance passes against that
   wheel.

## Verification

Use deterministic fake MCP surfaces, binding controls, clients, and callbacks;
never make live MCP or mailbox calls in unit tests. Verify rejection occurs
before dispatch for stale or incompatible composition. Verify the generic
pass-through mapping still uses the discovered input schema and unchanged
arguments. Local wheels remain the dependency source until feature completion;
final packaging remains the last step under the repository-split plan.
