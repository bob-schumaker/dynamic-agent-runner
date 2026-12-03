# Integration Interface Map

Use this as a compact agent reference. The complete client-facing recipes are
in [`docs/files/integration-recipes.rst`](../../../files/integration-recipes.rst).
The host owns models, tools, policies, storage, and service lifecycle; DAR
validates package declarations and coordinates explicit collaborators.

## Workflow entry points

- `load_agent_workflow(...)`: parse and validate a package.
- `run_agent_workflow(...)` / `run_agent_workflow_async(...)`: simple final result.
- `execute_workflow(...)` / async variant: `WorkflowResult` and execution state.
- `WorkflowExecutionContext`: reuse a loaded workflow and collaborators.
- `AgentSession` + `InMemorySessionStore`: process-local bounded history.
- `accept_stream(...)`: redacted progress and terminal events.
- `dynamic-agent-runner --package ... --prompt ...`: CLI integration.

See `quickstart.rst` and `python-api.rst` for signatures and examples.

## Chat and generation models

- Default OpenAI adapter is available for eligible OpenAI models.
- Built-in factories cover supported hosted providers, LiteLLM, local OpenAI
  endpoints, llama.cpp, MLX, and Apple Foundation Models; see `python-api.rst`.
- For a native runtime, implement `DARExternalAdapterProtocol`: describe an
  exact adapter/model identity, capabilities, execution modes, and limits;
  implement health and `create_response(OpenAIModelRequest) -> ModelResponse`.
- External adapter v1 accepts text messages and does not provide provider token
  streaming or persistent provider sessions. Declare tool calling or structured
  output only when actually implemented.
- The host loads, health-checks, and manages the runtime. DAR does not start or
  supervise model servers.
- Match the workflow model alias to the descriptor. Use
  `model_adapter_coverage="strict"` when supplied adapters must be the complete
  path and default-adapter fallback is prohibited.

## Typed decision models

- Decision execution is separate from chat `model_adapter`.
- Declare a `decision_step` with `decision_subtype: decision_model` and an exact
  `decision_profile`; declare route conditions using stable option IDs.
- The host supplies `decision_model_bindings`, keyed by exact profile ID, with a
  `DecisionModelBinding` containing the matching profile and adapter.
- Adapter `.decide(request)` returns a `DecisionModelResult` bound to the exact
  `DecisionModelIdentity`, with one item per question in request order. Choice
  IDs must exactly match declared options; score outputs must follow the
  declared score semantics and bounds.
- DAR validates request bounds, identity, order, options, permitted use, and
  result bounds before routing. Context retention requires explicit permission
  in both profile and binding.
- Model loading and lifecycle remain host-owned. Evaluation/benchmark results
  do not admit a runtime profile: check the exact registered profile and model
  identity (for example, DMS-20 evidence for Jev-Style-2B does not imply the
  DMS-17 0.8B profile supports 2B).

## Tools, policy, and observation

- Executable tools require a caller-owned `ToolRegistry`, callable handler, and
  input schema. Manifest and `tool-index.yaml` declarations are metadata only.
- Register MCP or other service clients explicitly; DAR does not discover,
  start, or supervise them. See `tool-registry.rst`.
- Supply `guardrail_registry` for declared live input guardrails. Missing
  handlers fail closed; see `runtime-policies.rst`.
- Use `WorkflowLifecycleHooks` for trusted in-process callbacks and `trace_sink`
  for event delivery. Redact sensitive data before external trace export; see
  `tracing-and-observability.rst`.
- Capability inspection is preflight evidence; it does not infer missing
  adapters or provision services.

## State and retrieval

- Reuse `WorkflowExecutionContext` when runs share a workflow and collaborators.
- `InMemorySessionStore` is process-local. Durable persistence and child-session
  lifecycle belong to the host; `CollaborativeAgentSessionManager` uses a
  host-provided child-session factory.
- Context selectors and embedding producers are explicit host collaborators.
  Retrieval, indexing, embedding services, vector stores, and durable storage
  remain host-owned; packages declare intent only.
- See `artifact-package.rst` for package contracts and
  `validation-and-testing.rst` for deterministic fake-collaborator validation.
  Live model calls are not unit-test dependencies.
