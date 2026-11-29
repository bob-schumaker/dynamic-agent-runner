.. header1:: Downstream Integration Recipes

This page maps the supported interfaces a host application uses to connect its
own models, tools, policies, and runtime services to DAR. The host owns those
services and passes explicit collaborators to DAR. DAR validates workflow
artifacts, applies its execution contract, and coordinates calls during a run.

.. header2:: Choose an integration recipe

* Load a package and run a workflow: :doc:`quickstart` and :doc:`python-api`.
* Supply a chat or generation model: `Bring your own text model`_ below.
  Provider, local endpoint, MLX, llama.cpp, and Apple Foundation Models recipes
  are in :doc:`python-api`.
* Supply a decision model: `Bring your own decision model`_ below.
* Register host tools, MCP tools, or injected service clients:
  :doc:`tool-registry`.
* Enforce input guardrails and workflow policies:
  :doc:`runtime-policies` and :doc:`python-api`.
* Inspect capabilities before a run: :doc:`python-api`.
* Observe lifecycle and trace events: :doc:`tracing-and-observability`.
* Retain bounded session state or coordinate child sessions: :doc:`python-api`.
* Author or validate workflow manifests: :doc:`artifact-package`.
* Run embedding-backed retrieval: :doc:`artifact-package`; retrieval, indexing,
  and durable storage remain host-owned.

.. header2:: Bring your own text model

For a native model or runtime that does not use one of DAR's built-in
providers, implement the external model adapter contract. The adapter receives
normalized ``OpenAIModelRequest`` values and returns ``ModelResponse``; the
host keeps model loading, health checks, and runtime lifecycle. This example
advertises text generation only, so workflows using tool calls or structured
JSON must use a descriptor that truthfully declares and implements those
capabilities.

.. code-block:: python

   from dynamic_agent_runner import (
       ExternalModelAdapterHealth,
       ModelResponse,
       run_agent_workflow_async,
   )
   from dynamic_agent_runner.external_adapter import (
       build_external_adapter_descriptor,
   )

   descriptor = build_external_adapter_descriptor(
       adapter_id="acme.local-model.v1",
       provider_id="acme-runtime",
       model_alias="acme-chat",
       canonical_model_id="acme/Model-7B",
       execution_modes=frozenset({"sync"}),
       capabilities=frozenset({"text_generation"}),
       limits={"max_context_tokens": 8192, "max_output_tokens": 512},
   )

   class AcmeAdapter:
       adapter_id = descriptor.adapter_id
       protocol_id = "dar.external-model.v1"
       protocol_version = "1.0"

       def describe(self):
           return descriptor

       def health(self):
           return ExternalModelAdapterHealth(status="ready")

       def create_response(self, request):
           text = acme_runtime.generate(
               messages=request.messages,
               max_tokens=512,
           )
           return ModelResponse(content=text)

   result = await run_agent_workflow_async(
       prompt="Answer using the supplied workflow.",
       package_directory="path/to/agent-package",
       model_adapter=[AcmeAdapter()],
       model_adapter_coverage="strict",
   )

The workflow's selected model name must match the adapter's ``model_alias``.
Use ``model_adapter_coverage="strict"`` when the host requires the supplied
adapter to be the complete model path; this prevents default-adapter fallback.
For hosted APIs, LiteLLM, and supported local model helpers, prefer the
corresponding factory documented in :doc:`python-api`. The external v1
contract is text-only and does not expose provider token streaming.

.. header2:: Bring your own decision model

Decision models use a separate typed contract from chat generation. Implement
``decide(request)`` and return one choice or score result per question, with the
same identity declared by the profile. Bind it under the profile ID named by
the workflow's ``decision_profile``. The host owns the implementation and any
model lifecycle.

The manifest declares the profile and stable option IDs that the adapter must
return:

.. code-block:: yaml

   nodes:
   - id: route
     kind: decision_step
     decision_subtype: decision_model
     decision_profile: acme.route.v1
     context_from: prompt
     question:
       id: route-choice
       text: Choose the best route.
       options:
       - id: answer
         label: Answer now
       - id: investigate
         label: Investigate first
   edges:
   - source: route
     target: answer
     edge_kind: branch
     condition: answer
   - source: route
     target: investigate
     edge_kind: branch
     condition: investigate

.. code-block:: python

   from dynamic_agent_runner import (
       DecisionMode,
       DecisionModelBinding,
       DecisionModelIdentity,
       DecisionModelProfile,
       DecisionModelResult,
       DecisionModelResultItem,
       DecisionModelUse,
       WorkflowExecutionContext,
       load_agent_package_workflow,
       run_agent_workflow_async,
   )

   identity = DecisionModelIdentity(
       profile_id="acme.route.v1",
       adapter_id="acme.router",
       model_id="acme/RouteModel",
       model_revision="sha-or-release-id",
       runtime_id="acme-runtime-1",
   )

   profile = DecisionModelProfile(
       identity=identity,
       max_input_bytes=100_000,
       max_input_tokens=8_192,
       max_questions=1,
       max_options_per_question=8,
       max_result_bytes=8_000,
       supported_modes=frozenset({DecisionMode.CHOICE}),
   )

   class AcmeDecisionAdapter:
       permitted_uses = frozenset({DecisionModelUse.WORKFLOW_DECISION})

       async def decide(self, request):
           items = []
           for question in request.questions:
               # Call the host-owned model and return a declared option ID.
               option_id = await acme_runtime.choose(
                   context=request.context,
                   question=question.text,
                   options=question.options,
               )
               items.append(DecisionModelResultItem(question.id, choice=option_id))
           return DecisionModelResult(identity, tuple(items))

   workflow = load_agent_package_workflow("path/to/agent-package")
   context = WorkflowExecutionContext(
       workflow=workflow,
       model_adapter=[chat_adapter],
       model_adapter_coverage="strict",
       decision_model_bindings={
           identity.profile_id: DecisionModelBinding(
               profile=profile,
               adapter=AcmeDecisionAdapter(),
               permitted_uses=frozenset(
                   {DecisionModelUse.WORKFLOW_DECISION}
               ),
           )
       },
   )
   result = await run_agent_workflow_async(
       execution_context=context,
       prompt="Route this request.",
   )

The manifest's decision node must declare ``decision_subtype:
decision_model`` and the matching ``decision_profile``; its route conditions
must match the option IDs returned by the adapter. DAR validates request bounds,
result identity, question order, selected options, and declared use before
routing. A decision binding is not a chat-model adapter and cannot be used for
context retention unless its profile and binding explicitly permit that use.

.. header2:: Connect tools and host services

Use a caller-owned ``ToolRegistry`` for executable tools. A tool entry needs a
callable handler and an input schema; manifest metadata alone does not execute a
tool. See :doc:`tool-registry` for recipes covering direct registrations,
``HostToolBinding``, MCP bindings, web search/fetch clients, workspace stores,
and bounded subagent runners. DAR does not discover or start those services.

When a workflow needs a model-facing tool with host-owned argument or result
semantics, install a ``SemanticMCPToolBinding`` while opening
``LocalWorkflowHost``. It binds one workflow tool ID to one fixed reviewed
read-only remote tool. The model schema, argument builder, and result projector
are host-owned; callbacks receive only JSON-like values and the invocation time.
DAR validates the model schema, revalidates the reviewed remote surface,
validates the built arguments against the discovered remote schema, caps the
result, and validates the projected output before returning it to the model.

.. code-block:: python

   from dynamic_agent_runner.workflow_host.host import LocalWorkflowHost
   from dynamic_agent_runner.workflow_host.mcp_tools import (
       SemanticMCPToolBinding,
   )

   search_email = SemanticMCPToolBinding(
       workflow_tool_id="search_email",
       remote_tool_name="list_messages",
       model_input_schema={"type": "object", "additionalProperties": False},
       model_output_schema={"type": "object", "required": ["items"]},
       build_remote_arguments=build_fixed_search,
       project_result=project_messages,
   )
   host = LocalWorkflowHost.open(
       "path/to/host-state",
       semantic_mcp_bindings=(search_email,),
   )

Use this for trusted task-specific MCP policy, such as applying a fixed search
window and removing fields before the model sees them. Do not put callback code
or remote-tool selection in a workflow package. Duplicate host registration IDs
and bindings that conflict with the reviewed read-only declaration fail closed;
unmatched registrations remain dormant. Ordinary MCP bindings retain generic
argument pass-through.

.. header2:: Add policy and observation collaborators

Supply a ``guardrail_registry`` when a workflow declares live input guardrails;
missing handlers fail closed. Use ``WorkflowLifecycleHooks`` for trusted
in-process callbacks and ``trace_sink`` for trace delivery. Read
:doc:`runtime-policies` for guardrail declarations, and
:doc:`tracing-and-observability` for event coverage and redaction guidance.

.. header2:: Reuse host state across runs

Use ``WorkflowExecutionContext`` to reuse a workflow and its collaborators.
Use ``AgentSession`` with ``InMemorySessionStore`` for process-local retained
history, or ``CollaborativeAgentSessionManager`` when the host already has a
child-session factory. The host remains responsible for durable persistence and
child lifecycle. See :doc:`python-api` for complete recipes.

.. header2:: Keep the artifact and host boundaries explicit

Workflow packages declare nodes, model aliases, tool IDs, decision profiles,
and policy metadata. The host resolves those declarations to actual model and
service collaborators. Use :doc:`artifact-package` for the manifest contract
and :doc:`validation-and-testing` for deterministic fake-collaborator
validation. Live model calls are not unit-test dependencies.
