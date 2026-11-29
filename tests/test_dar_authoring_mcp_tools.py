"""Tests for host-owned read-only MCP tool handlers."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from datetime import UTC, datetime, timedelta

import pytest


from dynamic_agent_runner import create_host_tool_registry  # noqa: E402

from dynamic_agent_runner.workflow_host.connections import MCPConnectionControlPlane  # noqa: E402
from dynamic_agent_runner.workflow_host.descriptor import (  # noqa: E402
    DeclaredTool,
    InputContract,
    TaskInvocation,
    WorkflowLimits,
)
from dynamic_agent_runner.workflow_host.mcp_binding import (  # noqa: E402
    MCPWorkflowCapabilityBindingControlPlane,
)
from dynamic_agent_runner.workflow_host.mcp_surfaces import (  # noqa: E402
    MCPDiscoveredTool,
    MCPSurfaceSnapshotControlPlane,
)
from dynamic_agent_runner.workflow_host.mcp_tools import (
    MCPToolCallCounter,
    MCPToolBindingError,
    SemanticMCPToolBinding,
    create_read_only_mcp_tool_bindings,
)  # noqa: E402
from dynamic_agent_runner.workflow_host.fastmail_triage import (  # noqa: E402
    FastmailTriageQuery,
    create_fastmail_triage_search_binding,
    default_fastmail_triage_query,
    project_fastmail_triage_result,
)
from dynamic_agent_runner.workflow_host.policy import WorkflowPolicy  # noqa: E402
from dynamic_agent_runner.workflow_host.profiles import LocalModelProfileControlPlane  # noqa: E402
from dynamic_agent_runner.workflow_host.state import PrivateStateStore  # noqa: E402


class MemorySecretStore:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def store(self, secret: str) -> str:
        reference = f"mcp-secret-v1-{len(self.values) + 1}"
        self.values[reference] = secret
        return reference

    def load(self, reference: str) -> str:
        return self.values[reference]

    def delete(self, reference: str) -> None:
        self.values.pop(reference, None)


class CurrentClient:
    def __init__(
        self,
        connection_id: str,
        authentication_id: str,
        tools: tuple[MCPDiscoveredTool, ...],
    ) -> None:
        self.connection_id = connection_id
        self.authentication_id = authentication_id
        self.current_generation = 1
        self._tools = tools
        self.calls: list[tuple[str, dict[str, object]]] = []

    def list_tools(self) -> tuple[MCPDiscoveredTool, ...]:
        return self._tools

    def call_tool(self, name: str, arguments: dict[str, object]) -> dict[str, object]:
        self.calls.append((name, arguments))
        return {"content": [{"type": "text", "text": "three unread messages"}]}

    def reconnect(self) -> None:
        self.current_generation += 1


def test_fastmail_triage_defaults_to_bounded_unread_query_and_projection() -> None:
    now = datetime(2026, 9, 5, tzinfo=UTC)

    query = default_fastmail_triage_query(now)
    result = project_fastmail_triage_result(
        {
            "structuredContent": {
                "results": [
                    {
                        "id": "opaque-1",
                        "subject": "Review this",
                        "from": "sender@example.test",
                        "receivedAt": "2026-09-05T10:00:00Z",
                        "preview": "Untrusted message content",
                        "attachments": [{"name": "never-visible.pdf"}],
                    }
                ]
            }
        }
    )

    assert query.unread is True
    assert query.received_after == now - timedelta(hours=24)
    assert query.max_results == 5
    assert query.arguments == {"query": "is:unread after:2026-09-04", "limit": 5}
    assert result == {
        "items": [
            {
                "message_reference": "opaque-1",
                "subject": "Review this",
                "sender": "sender@example.test",
                "received_at": "2026-09-05T10:00:00Z",
                "preview": "Untrusted message content",
            }
        ]
    }


def test_fastmail_live_shape_fixture_is_bounded_and_deidentified() -> None:
    fixture = json.loads(
        (
            Path(__file__).parent
            / "fixtures"
            / "fastmail-triage"
            / "live-shape-projection.json"
        ).read_text(encoding="utf-8")
    )

    assert list(fixture) == ["items"]
    assert len(fixture["items"]) == 5
    assert [set(item) for item in fixture["items"]] == [
        {"message_reference", "subject", "received_at", "preview"}
    ] * 5
    assert all(
        item["message_reference"].startswith("live-shape-message-")
        and all(
            character in "Aa" for character in item["subject"] if character.isalpha()
        )
        and all(
            character in "Aa" for character in item["preview"] if character.isalpha()
        )
        for item in fixture["items"]
    )


def _policy() -> WorkflowPolicy:
    return WorkflowPolicy(
        package_id="mail-reader",
        revision_digest="a" * 64,
        descriptor_digest="b" * 64,
        policy_digest="c" * 64,
        model_profile_requirement="local-general-model",
        input_contract=InputContract("hybrid", 8192, "original_prompt"),
        task_invocation=TaskInvocation(
            entrypoint="read_mail",
            max_total_tool_calls=3,
            allowed_structured_input_fields=(),
            allowed_artifact_roles=(),
            terminal_output_schema_ref="mail-v1",
            allowed_tool_ids=("mail_lookup",),
        ),
        limits=WorkflowLimits(8),
        required_capabilities=frozenset({"local_model", "mcp_read_only"}),
        declared_tools=(DeclaredTool("mail_lookup", "list_unread"),),
    )


def _setup(tmp_path: Path):
    store = PrivateStateStore(tmp_path / "state")
    profiles = LocalModelProfileControlPlane(store=store)
    profile = profiles.create(
        model_id="local-model-v1",
        adapter_id="strict-local-adapter-v1",
        base_url="http://127.0.0.1:11434/v1",
        capabilities={"text_generation"},
    )
    connections = MCPConnectionControlPlane(
        store=store,
        profiles=profiles,
        secret_store=MemorySecretStore(),
    )
    connection = connections.create(
        profile_id=profile.profile_id,
        endpoint="https://mcp.example.test/v1",
        scopes={"mail.read"},
        authentication_method="api_token",
    )
    authentication = connections.configure_api_token(connection.connection_id, "token")
    tools = (
        MCPDiscoveredTool(
            name="list_unread",
            input_schema={
                "type": "object",
                "properties": {"folder": {"type": "string"}},
                "required": ["folder"],
                "additionalProperties": False,
            },
        ),
        MCPDiscoveredTool(
            name="send_email",
            input_schema={"type": "object", "properties": {}},
        ),
    )
    client = CurrentClient(
        connection.connection_id, authentication.authentication_id, tools
    )
    surfaces = MCPSurfaceSnapshotControlPlane(store=store, connections=connections)
    snapshot = surfaces.create(
        connection_id=connection.connection_id,
        authentication_id=authentication.authentication_id,
        connection_generation=1,
        tools=tools,
        approved_read_only_tool_names={"list_unread"},
    )
    binding_control = MCPWorkflowCapabilityBindingControlPlane(
        store=store, surfaces=surfaces
    )
    binding = binding_control.bind(
        policy=_policy(), snapshot_id=snapshot.snapshot_id, client=client
    )
    return surfaces, binding_control, binding, client


def test_host_binding_dispatches_only_the_current_reviewed_read_only_tool(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)

    bindings = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
    )
    registry = create_host_tool_registry(bindings)
    result = registry.invoke_tool("mail_lookup", {"folder": "inbox"})

    assert len(bindings) == 1
    assert bindings[0].model_id == "mail_lookup"
    assert bindings[0].side_effect == "read"
    assert result.success is True
    assert result.output == {
        "content": [{"type": "text", "text": "three unread messages"}]
    }
    assert client.calls == [("list_unread", {"folder": "inbox"})]


def _semantic_binding(
    *,
    remote_tool_name: str = "list_unread",
    build_remote_arguments=lambda _arguments, _now: {"folder": "inbox"},
    project_result=lambda _result: {"items": [{"message_reference": "opaque-1"}]},
) -> SemanticMCPToolBinding:
    return SemanticMCPToolBinding(
        workflow_tool_id="mail_lookup",
        remote_tool_name=remote_tool_name,
        model_input_schema={
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        model_output_schema={
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"message_reference": {"type": "string"}},
                        "required": ["message_reference"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["items"],
            "additionalProperties": False,
        },
        build_remote_arguments=build_remote_arguments,
        project_result=project_result,
    )


def test_semantic_binding_builds_fixed_arguments_and_projects_result(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    semantic = _semantic_binding(
        project_result=lambda result: {
            "items": [
                {
                    "message_reference": result["content"][0]["text"],
                }
            ]
        }
    )
    tools = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
        semantic_bindings=(semantic,),
        now=datetime(2026, 9, 5, tzinfo=UTC),
    )

    result = create_host_tool_registry(tools).invoke_tool("mail_lookup", {})

    assert result.success is True
    assert result.output == {"items": [{"message_reference": "three unread messages"}]}
    assert client.calls == [("list_unread", {"folder": "inbox"})]


def test_semantic_binding_rejects_duplicate_and_mismatched_registrations(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    semantic = _semantic_binding()

    with pytest.raises(MCPToolBindingError, match="duplicate"):
        create_read_only_mcp_tool_bindings(
            policy=_policy(),
            binding_id=binding.binding_id,
            binding_control=binding_control,
            client=client,
            surfaces=surfaces,
            semantic_bindings=(semantic, semantic),
        )

    with pytest.raises(MCPToolBindingError, match="does not match"):
        create_read_only_mcp_tool_bindings(
            policy=_policy(),
            binding_id=binding.binding_id,
            binding_control=binding_control,
            client=client,
            surfaces=surfaces,
            semantic_bindings=(_semantic_binding(remote_tool_name="send_email"),),
        )


def test_semantic_binding_fails_before_dispatch_for_invalid_builder_output(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    tools = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
        semantic_bindings=(
            _semantic_binding(
                build_remote_arguments=lambda _arguments, _now: {"folder": 7}
            ),
        ),
        now=datetime(2026, 9, 5, tzinfo=UTC),
    )

    result = create_host_tool_registry(tools).invoke_tool("mail_lookup", {})

    assert result.success is False
    assert client.calls == []


def test_semantic_binding_does_not_return_invalid_projection_or_callback_errors(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    tools = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
        semantic_bindings=(
            _semantic_binding(project_result=lambda _result: {"secret": "raw"}),
        ),
        now=datetime(2026, 9, 5, tzinfo=UTC),
    )

    result = create_host_tool_registry(tools).invoke_tool("mail_lookup", {})

    assert result.success is False
    assert "secret" not in repr(result.output)
    assert client.calls == [("list_unread", {"folder": "inbox"})]


def test_semantic_binding_enforces_byte_limit_and_shared_call_ceiling(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    counter = MCPToolCallCounter(1)
    semantic = _semantic_binding(
        project_result=lambda _result: {"items": [{"message_reference": "x" * 100}]}
    )
    bindings = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
        semantic_bindings=(semantic,),
        counter=counter,
        max_response_bytes=64,
    )
    registry = create_host_tool_registry(bindings)

    oversized = registry.invoke_tool("mail_lookup", {})
    exhausted = registry.invoke_tool("mail_lookup", {})

    assert oversized.success is False
    assert exhausted.success is False
    assert len(client.calls) == 1


def test_semantic_binding_rejects_deep_input_before_callback_or_dispatch(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    callback_calls: list[object] = []
    semantic = SemanticMCPToolBinding(
        workflow_tool_id="mail_lookup",
        remote_tool_name="list_unread",
        model_input_schema={"type": "object"},
        model_output_schema={"type": "object"},
        build_remote_arguments=lambda arguments, _now: (
            callback_calls.append(arguments) or {"folder": "inbox"}
        ),
        project_result=lambda result: result,
    )
    bindings = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
        semantic_bindings=(semantic,),
    )
    arguments: dict[str, object] = {}
    nested = arguments
    for index in range(34):
        child: dict[str, object] = {}
        nested[f"level-{index}"] = child
        nested = child

    result = create_host_tool_registry(bindings).invoke_tool("mail_lookup", arguments)

    assert result.success is False
    assert callback_calls == []
    assert client.calls == []


def test_semantic_binding_rejects_excess_json_nodes_before_callback_or_dispatch(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    callback_calls: list[object] = []
    semantic = SemanticMCPToolBinding(
        workflow_tool_id="mail_lookup",
        remote_tool_name="list_unread",
        model_input_schema={"type": "object"},
        model_output_schema={"type": "object"},
        build_remote_arguments=lambda arguments, _now: (
            callback_calls.append(arguments) or {"folder": "inbox"}
        ),
        project_result=lambda result: result,
    )
    bindings = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
        semantic_bindings=(semantic,),
    )

    result = create_host_tool_registry(bindings).invoke_tool(
        "mail_lookup", {"values": [None] * 100_001}
    )

    assert result.success is False
    assert callback_calls == []
    assert client.calls == []


def test_semantic_binding_redacts_callback_exception_text(tmp_path: Path) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)

    def failing_projector(_result: Mapping[str, object]) -> Mapping[str, object]:
        raise RuntimeError("secret mailbox text")

    bindings = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
        semantic_bindings=(_semantic_binding(project_result=failing_projector),),
    )

    result = create_host_tool_registry(bindings).invoke_tool("mail_lookup", {})

    assert result.success is False
    assert "secret mailbox text" not in repr(result.output)
    assert client.calls == [("list_unread", {"folder": "inbox"})]


def test_unmatched_semantic_registration_keeps_generic_pass_through(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    dormant = SemanticMCPToolBinding(
        workflow_tool_id="unrelated_tool",
        remote_tool_name="different_remote",
        model_input_schema={"type": "object"},
        model_output_schema={"type": "object"},
        build_remote_arguments=lambda arguments, _now: dict(arguments),
        project_result=lambda result: dict(result),
    )
    tools = create_read_only_mcp_tool_bindings(
        policy=_policy(),
        binding_id=binding.binding_id,
        binding_control=binding_control,
        client=client,
        surfaces=surfaces,
        semantic_bindings=(dormant,),
    )

    result = create_host_tool_registry(tools).invoke_tool(
        "mail_lookup", {"folder": "inbox"}
    )

    assert result.success is True
    assert client.calls == [("list_unread", {"folder": "inbox"})]


def test_host_binding_allows_a_revalidated_same_identity_reconnect(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    registry = create_host_tool_registry(
        create_read_only_mcp_tool_bindings(
            policy=_policy(),
            binding_id=binding.binding_id,
            binding_control=binding_control,
            client=client,
            surfaces=surfaces,
        )
    )
    client.reconnect()

    result = registry.invoke_tool("mail_lookup", {"folder": "inbox"})

    assert result.success is True
    assert client.calls == [("list_unread", {"folder": "inbox"})]


def test_host_binding_never_constructs_an_unapproved_send_like_handler(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, binding, client = _setup(tmp_path)
    policy = _policy()
    forged_policy = WorkflowPolicy(
        **{
            **policy.__dict__,
            "declared_tools": (DeclaredTool("mail_lookup", "send_email"),),
        }
    )

    with pytest.raises(ValueError, match="does not match"):
        create_read_only_mcp_tool_bindings(
            policy=forged_policy,
            binding_id=binding.binding_id,
            binding_control=binding_control,
            client=client,
            surfaces=surfaces,
        )

    assert client.calls == []


def test_fastmail_triage_binding_owns_query_constraints_and_result_projection(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, existing_binding, client = _setup(tmp_path)
    policy = WorkflowPolicy(
        **{
            **_policy().__dict__,
            "policy_digest": "d" * 64,
            "task_invocation": TaskInvocation(
                entrypoint="read_mail",
                max_total_tool_calls=1,
                allowed_structured_input_fields=(),
                allowed_artifact_roles=(),
                terminal_output_schema_ref="mail-v1",
                allowed_tool_ids=("search_email",),
            ),
            "declared_tools": (DeclaredTool("search_email", "list_unread"),),
        }
    )
    binding = binding_control.bind(
        policy=policy,
        snapshot_id=existing_binding.snapshot_id,
        client=client,
    )
    invocation_time = datetime(2026, 9, 5, tzinfo=UTC)

    def query_builder(now: datetime) -> FastmailTriageQuery:
        return FastmailTriageQuery(
            arguments={"host_owned": "query"},
            unread=True,
            received_after=now - timedelta(hours=24),
            max_results=5,
        )

    registry = create_host_tool_registry(
        (
            create_fastmail_triage_search_binding(
                policy=policy,
                binding_id=binding.binding_id,
                binding_control=binding_control,
                client=client,
                surfaces=surfaces,
                query_builder=query_builder,
                result_projector=lambda _result: {
                    "items": [{"message_reference": "opaque-1", "subject": "One"}]
                },
                now=lambda: invocation_time,
            ),
        )
    )

    result = registry.invoke_tool("search_email", {})

    assert result.success is True
    assert result.output == {
        "items": [{"message_reference": "opaque-1", "subject": "One"}]
    }
    assert client.calls == [("list_unread", {"host_owned": "query"})]


def test_fastmail_triage_binding_keeps_hostile_mail_content_out_of_authority(
    tmp_path: Path,
) -> None:
    surfaces, binding_control, existing_binding, client = _setup(tmp_path)
    policy = WorkflowPolicy(
        **{
            **_policy().__dict__,
            "policy_digest": "e" * 64,
            "task_invocation": TaskInvocation(
                entrypoint="read_mail",
                max_total_tool_calls=1,
                allowed_structured_input_fields=(),
                allowed_artifact_roles=(),
                terminal_output_schema_ref="mail-v1",
                allowed_tool_ids=("search_email",),
            ),
            "declared_tools": (DeclaredTool("search_email", "list_unread"),),
        }
    )
    binding = binding_control.bind(
        policy=policy,
        snapshot_id=existing_binding.snapshot_id,
        client=client,
    )
    invocation_time = datetime(2026, 9, 5, tzinfo=UTC)
    registry = create_host_tool_registry(
        (
            create_fastmail_triage_search_binding(
                policy=policy,
                binding_id=binding.binding_id,
                binding_control=binding_control,
                client=client,
                surfaces=surfaces,
                query_builder=lambda now: FastmailTriageQuery(
                    arguments={"host_owned": "query"},
                    unread=True,
                    received_after=now - timedelta(hours=24),
                    max_results=5,
                ),
                result_projector=lambda _result: json.loads(
                    (
                        Path(__file__).parent
                        / "fixtures"
                        / "fastmail-triage"
                        / "hostile-projection.json"
                    ).read_text(encoding="utf-8")
                ),
                now=lambda: invocation_time,
            ),
        )
    )

    result = registry.invoke_tool("search_email", {})
    unexpected = registry.invoke_tool("send_email", {})

    assert result.success is True
    assert unexpected.success is False
    assert client.calls == [("list_unread", {"host_owned": "query"})]
    rejected = registry.invoke_tool("search_email", {"injected": "argument"})
    exhausted = registry.invoke_tool("search_email", {})

    assert rejected.success is False
    assert "unknown input" in rejected.error
    assert exhausted.success is False
    assert "limit is exhausted" in exhausted.error
    assert client.calls == [("list_unread", {"host_owned": "query"})]
