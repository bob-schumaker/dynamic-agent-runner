# Host Semantic MCP Bindings

## Metadata

- Feature slug: `host-semantic-mcp-bindings`
- Mode: light
- Status: DAR contract implemented; Fastmail source transfer and offline suite
  are complete; accepted-package compatibility and legacy fallback removal
  remain open
- Owner: dynamic-agent-runner maintainers
- Related: [`repository-split`](../repository-split/spec.md),
  [`mcp-runtime-integration`](../mcp-runtime-integration/spec.md),
  [`fastmail-inbox-triage`](../fastmail-inbox-triage/spec.md)

## Objective

Allow trusted host composition to expose a bounded, semantic model-facing tool
over a reviewed read-only MCP binding. Some tools must translate model arguments
into fixed host policy and project remote results before the model sees them.
The transformation must not let an adapter or workflow package acquire the MCP
client, credentials, dispatcher, or authority to select a different remote
tool.

Fastmail inbox triage is the motivating use: expose a zero-argument
`search_email` operation that applies a fixed recent, unread query capped at
five messages and projects attachment-free fields. Its behavior currently
depends on a Fastmail-specific runner branch; generic MCP bindings pass model
arguments through and use the discovered remote schema.

## Requirements

- **MUST** let trusted host code associate a model-facing tool schema, bounded
  argument builder, and result projector with one reviewed read-only remote
  binding. The builder receives validated model arguments and the invocation
  timestamp; the projector receives the byte-bounded MCP result mapping.
- **MUST** select transformations by explicit host-installed binding identity,
  never by model or adapter ID, workflow-provided executable code, or model
  metadata.
- **MUST** keep remote tool selection, binding snapshot verification,
  read-only authority, schema validation, shared dispatch/invocation limits,
  tracing, and bounded error/result shaping under DAR control.
- **MUST** pass callbacks only bounded JSON-like arguments or results. Callbacks
  must not receive an MCP client, credentials, dispatcher, raw binding control
  plane, or arbitrary remote tool name.
- **MUST** validate model arguments against the host-installed model-facing
  schema before invoking the builder, validate builder output as JSON-like data
  against the reviewed remote input schema before dispatch, and validate the
  projected result against the host-installed output schema and response-size
  limit before returning it to the model.
- **MUST** fail closed when a selected host transformation is malformed,
  incompatible with the reviewed binding, or returns invalid/out-of-bound
  data. Do not fall back to pass-through after selecting a transformation.
- **MUST** preserve the existing generic pass-through path for bindings that do
  not opt into semantic transformation.
- **MUST** provide deterministic fake-MCP tests for fixed argument mapping,
  projection, hostile content, invalid outputs, limits, and pre-dispatch
  rejection. No live MCP or Fastmail call is required.

## Acceptance criteria

1. Given a host-installed zero-argument binding, when a model invokes its
   semantic tool, DAR dispatches only the reviewed remote tool with host-built
   arguments and returns only the validated projected result.
2. Given a duplicate or mismatched semantic registration, when host bindings
   are composed, DAR rejects it before remote dispatch. A workflow with no
   matching host semantic registration retains generic pass-through behavior.
3. Given hostile remote content or a projector output that violates the
   declared bounds/schema, DAR does not expose the raw content to the model.
4. Given an ordinary read-only MCP binding without a semantic transformation,
   existing generic schema and argument pass-through behavior remains intact.
5. Given a workflow package attempting to declare or replace the transformer,
   host admission ignores or rejects the declaration; workflow package code is
   never imported to implement the transformation.

## Boundaries and open design questions

- The host owns the task-specific query and projection semantics; DAR owns the
  capability binding, validation, dispatch, limits, and result boundary.
- Coordinate Fastmail report validation through DAR's existing
  package-declared terminal-output processor chain; the semantic MCP binding
  handles only MCP argument and result boundaries.
- **PROPOSED:** add a host-installed semantic binding keyed to the reviewed MCP
  binding identity and exact workflow tool ID/remote tool name. Proposed
  immutable value shape:

  ```python
  SemanticMCPToolBinding(
      workflow_tool_id=...,       # must match the sealed policy declaration
      remote_tool_name=...,       # must match the reviewed binding snapshot
      model_input_schema=...,     # what the model is allowed to provide
      model_output_schema=...,    # what the model may receive
      build_remote_arguments=..., # (validated_args, invocation_time) -> JSON
      project_result=...,         # bounded MCP result -> JSON
  )
  ```

  The host supplies an immutable tuple of these bindings when opening the
  workflow host. DAR resolves an entry when its workflow tool ID is declared
  by a workflow, then checks the sealed policy and loaded reviewed binding.
  Duplicate registration IDs always fail; a matching tool ID with a remote-name
  mismatch or a non-read-only declaration fails before invocation. Registrations
  for other tool IDs are dormant and do not affect unrelated workflows. A
  selected mapping replaces the generic pass-through handler for that exact
  declared tool; it cannot add tools or change the remote target.
- Callbacks receive only bounded JSON-like values and a timestamp. DAR validates
  model-facing arguments, verifies the reviewed read-only binding and current
  surface, builds remote arguments, validates them against the discovered
  remote schema, and dispatches the one fixed remote name. The HTTPS transport
  already caps response bytes before JSON parsing; DAR also validates the
  projected schema and serialized response size before returning it to the
  model. Callback errors or invalid output fail closed with a package-owned
  tool error; there is no pass-through fallback for a selected semantic
  binding. The shared workflow invocation counter is claimed exactly once for
  each dispatched call.
- The binding is selected by host-installed binding identity, never by model
  or adapter ID. The MCP client, credentials, binding control plane, and
  dispatcher remain private to DAR.
- **APPROVED LIMITS:** cap callback input/output JSON at the MCP configuration's
  `max_response_bytes` value (which DAR currently constrains to at most 1 MiB),
  maximum nesting depth at 32, and total JSON nodes at 100,000. Enforce the
  depth/node/byte bounds before applying the corresponding JSON Schema.
- The user approved the host registration entry point, immutable binding
  shape, callback types, and proposed bounds on 2026-11-28. Current source
  inspection on 2026-11-28 found no `SemanticMCPToolBinding` implementation or
  runner/host registration path; implementation and current validation remain
  open.
- **WONT:** allow model-selected remote tools, general MCP write access, or
  workflow-supplied executable callbacks.

## Validation checklist

- [x] Review the existing MCP binding, read-only tool handler, and sealed
  terminal processor contracts. Generic MCP bindings currently pass arguments
  through, Fastmail still uses a profile-ID branch, and the HTTPS MCP transport
  rejects oversized responses before parsing.
- [x] Add fake-only tests for fixed mapping, projection, invalid output,
  response-size limits, shared invocation ceiling, duplicate/mismatched
  registration, dormant bindings, and runner/host installation. The tests first
  failed to import the absent binding API, then passed against the implementation.
- [x] Run full pytest, Ruff, and affected docs checks. The DAR suite passed
  3,196 tests, Ruff passed, and the Sphinx docs build succeeded. Wheel
  verification passed with the installed local DAR validation wheel for the
  focused MCP, runner, and host suite (124 passed); final packaging remains T019.
- [x] Update the repository-split inventory; retain the existing DAR source
  through the additive split. Remove DAR's Fastmail-specific constructors only
  after examples acceptance passes through the generic path (M3.2/T012c).
