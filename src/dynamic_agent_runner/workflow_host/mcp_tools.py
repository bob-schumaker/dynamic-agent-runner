"""Host-owned read-only MCP handlers derived from reviewed capability bindings."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from types import MappingProxyType
from threading import Lock
from typing import Callable, Protocol

from jsonschema import Draft202012Validator, SchemaError, ValidationError

from dynamic_agent_runner import HostToolBinding

from dynamic_agent_runner.workflow_host.descriptor import DeclaredTool
from dynamic_agent_runner.workflow_host.mcp_binding import (
    MCPWorkflowCapabilityBindingControlPlane,
    MCPWorkflowCapabilityBindingError,
)
from dynamic_agent_runner.workflow_host.mcp_surfaces import (
    CurrentMCPSurfaceClient,
    MCPDiscoveredTool,
    MCPSurfaceSnapshotControlPlane,
    MCPSurfaceSnapshotError,
)
from dynamic_agent_runner.workflow_host.policy import WorkflowPolicy


class MCPReadOnlyToolClient(CurrentMCPSurfaceClient, Protocol):
    """A live MCP client that can call one host-approved remote tool."""

    def call_tool(
        self, name: str, arguments: Mapping[str, object]
    ) -> Mapping[str, object]:
        """Call one remote tool through its authenticated connection."""


class MCPToolBindingError(ValueError):
    """Raised when host-owned MCP tool construction or dispatch is unsafe."""


SemanticArgumentBuilder = Callable[
    [Mapping[str, object], datetime], Mapping[str, object]
]
SemanticResultProjector = Callable[[Mapping[str, object]], Mapping[str, object]]


@dataclass(frozen=True)
class SemanticMCPToolBinding:
    """Trusted host transformation for one reviewed read-only MCP tool."""

    workflow_tool_id: str
    remote_tool_name: str
    model_input_schema: Mapping[str, object]
    model_output_schema: Mapping[str, object]
    build_remote_arguments: SemanticArgumentBuilder
    project_result: SemanticResultProjector

    def __post_init__(self) -> None:
        if (
            not isinstance(self.workflow_tool_id, str)
            or not self.workflow_tool_id.strip()
            or self.workflow_tool_id != self.workflow_tool_id.strip()
            or not isinstance(self.remote_tool_name, str)
            or not self.remote_tool_name.strip()
            or self.remote_tool_name != self.remote_tool_name.strip()
        ):
            raise MCPToolBindingError("semantic MCP binding identity is invalid")
        if not callable(self.build_remote_arguments) or not callable(
            self.project_result
        ):
            raise MCPToolBindingError("semantic MCP callbacks are invalid")
        try:
            input_schema = _freeze_json_schema(self.model_input_schema)
            output_schema = _freeze_json_schema(self.model_output_schema)
            Draft202012Validator.check_schema(_thaw_json(input_schema))
            Draft202012Validator.check_schema(_thaw_json(output_schema))
        except (TypeError, ValueError, RecursionError, SchemaError) as error:
            raise MCPToolBindingError("semantic MCP schema is invalid") from error
        object.__setattr__(self, "model_input_schema", input_schema)
        object.__setattr__(self, "model_output_schema", output_schema)


class MCPToolCallCounter:
    """One workflow-wide tool-call ceiling shared by all reviewed MCP handlers."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._count = 0
        self._lock = Lock()

    def claim(self) -> None:
        with self._lock:
            if self._count >= self._limit:
                raise MCPToolBindingError("workflow tool-call limit is exhausted")
            self._count += 1


def create_read_only_mcp_tool_bindings(
    *,
    policy: WorkflowPolicy,
    binding_id: str,
    binding_control: MCPWorkflowCapabilityBindingControlPlane,
    client: MCPReadOnlyToolClient,
    surfaces: MCPSurfaceSnapshotControlPlane,
    tools: tuple[DeclaredTool, ...] | None = None,
    counter: MCPToolCallCounter | None = None,
    semantic_bindings: tuple[SemanticMCPToolBinding, ...] = (),
    now: datetime | None = None,
    max_response_bytes: int = 1_048_576,
) -> tuple[HostToolBinding, ...]:
    """Create host handlers solely from a loaded current read-only binding."""

    try:
        binding = binding_control.load(binding_id)
        expected = _policy_tool_mapping(policy)
        selected = _selected_read_only_tool_mapping(policy, tools)
        semantic_by_id = _semantic_bindings_by_id(semantic_bindings)
        if any(
            tool_id in expected and tool_id not in selected
            for tool_id in semantic_by_id
        ):
            raise MCPToolBindingError(
                "semantic MCP binding does not match a read-only tool"
            )
        if (
            type(max_response_bytes) is not int
            or not 0 < max_response_bytes <= 1_048_576
        ):
            raise MCPToolBindingError("MCP response size limit is invalid")
        invocation_time = now or datetime.now(UTC)
        if (
            not isinstance(invocation_time, datetime)
            or invocation_time.tzinfo is None
            or invocation_time.utcoffset() is None
        ):
            raise MCPToolBindingError("semantic MCP invocation time is invalid")
        if binding.policy_digest != policy.policy_digest or (
            dict(binding.tool_id_to_remote_name) != expected
        ):
            raise MCPToolBindingError("MCP capability binding does not match policy")
        snapshot, current_tools = surfaces.verify_reconnected_client_tools(
            binding.snapshot_id, client
        )
        discovered = _tools_by_name(current_tools)
        if set(selected.values()) - set(snapshot.read_only_tool_names):
            raise MCPToolBindingError("MCP tool is not approved for read-only use")
        result: list[HostToolBinding] = []
        for tool_id, remote_name in selected.items():
            semantic = semantic_by_id.get(tool_id)
            if semantic is not None and semantic.remote_tool_name != remote_name:
                raise MCPToolBindingError(
                    "semantic MCP binding does not match reviewed tool"
                )
            binding_factory = (
                _semantic_host_binding if semantic is not None else _host_binding
            )
            kwargs: dict[str, object] = {
                "tool_id": tool_id,
                "remote_name": remote_name,
                "input_schema": discovered[remote_name].input_schema,
                "binding_id": binding.binding_id,
                "binding_control": binding_control,
                "client": client,
                "surfaces": surfaces,
                "counter": counter,
            }
            if semantic is not None:
                kwargs.update(
                    semantic=semantic,
                    invocation_time=invocation_time,
                    model_input_schema=semantic.model_input_schema,
                    model_output_schema=semantic.model_output_schema,
                    max_response_bytes=max_response_bytes,
                )
            result.append(binding_factory(**kwargs))  # type: ignore[arg-type]
        return tuple(result)
    except (MCPWorkflowCapabilityBindingError, MCPSurfaceSnapshotError) as error:
        raise MCPToolBindingError(str(error)) from error


def _host_binding(
    *,
    tool_id: str,
    remote_name: str,
    input_schema: Mapping[str, object],
    binding_id: str,
    binding_control: MCPWorkflowCapabilityBindingControlPlane,
    client: MCPReadOnlyToolClient,
    surfaces: MCPSurfaceSnapshotControlPlane,
    counter: MCPToolCallCounter | None,
) -> HostToolBinding:
    def handler(arguments: Mapping[str, object]) -> Mapping[str, object]:
        try:
            binding = binding_control.load(binding_id)
            surfaces.verify_reconnected_client_tools(binding.snapshot_id, client)
            if binding.tool_id_to_remote_name.get(tool_id) != remote_name:
                raise MCPToolBindingError(
                    "MCP capability binding does not match policy"
                )
            surfaces.require_read_only_tool(binding.snapshot_id, remote_name)
            if counter is not None:
                counter.claim()
            return client.call_tool(remote_name, dict(arguments))
        except MCPSurfaceSnapshotError as error:
            raise MCPToolBindingError(str(error)) from error

    return HostToolBinding(
        canonical_id=f"mcp:{binding_id}:{tool_id}",
        model_id=tool_id,
        handler=handler,
        label=tool_id,
        description="Call the workflow's reviewed read-only MCP tool.",
        input_schema=input_schema,
        side_effect="read",
        approval_required="no",
    )


def _semantic_host_binding(
    *,
    tool_id: str,
    remote_name: str,
    input_schema: Mapping[str, object],
    binding_id: str,
    binding_control: MCPWorkflowCapabilityBindingControlPlane,
    client: MCPReadOnlyToolClient,
    surfaces: MCPSurfaceSnapshotControlPlane,
    counter: MCPToolCallCounter | None,
    semantic: SemanticMCPToolBinding,
    invocation_time: datetime,
    model_input_schema: Mapping[str, object],
    model_output_schema: Mapping[str, object],
    max_response_bytes: int,
) -> HostToolBinding:
    try:
        Draft202012Validator.check_schema(_thaw_json(input_schema))
    except (TypeError, ValueError, SchemaError) as error:
        raise MCPToolBindingError("reviewed MCP input schema is invalid") from error

    def handler(arguments: Mapping[str, object]) -> Mapping[str, object]:
        try:
            binding = binding_control.load(binding_id)
            surfaces.verify_reconnected_client_tools(binding.snapshot_id, client)
            if binding.tool_id_to_remote_name.get(tool_id) != remote_name:
                raise MCPToolBindingError(
                    "MCP capability binding does not match policy"
                )
            surfaces.require_read_only_tool(binding.snapshot_id, remote_name)
            bounded_model_arguments = _bounded_json_object(
                arguments, max_response_bytes=max_response_bytes
            )
            _validate_json_schema(bounded_model_arguments, model_input_schema)
            try:
                built_arguments = semantic.build_remote_arguments(
                    bounded_model_arguments, invocation_time
                )
            except Exception as error:
                raise MCPToolBindingError(
                    "semantic MCP argument builder failed"
                ) from error
            remote_arguments = _bounded_json_object(
                built_arguments,
                max_response_bytes=max_response_bytes,
            )
            _validate_json_schema(remote_arguments, input_schema)
            if counter is not None:
                counter.claim()
            raw_result = _bounded_json_object(
                client.call_tool(remote_name, remote_arguments),
                max_response_bytes=max_response_bytes,
            )
            try:
                projected_result = semantic.project_result(raw_result)
            except Exception as error:
                raise MCPToolBindingError(
                    "semantic MCP result projection failed"
                ) from error
            projected = _bounded_json_object(
                projected_result,
                max_response_bytes=max_response_bytes,
            )
            _validate_json_schema(projected, model_output_schema)
            return projected
        except MCPToolBindingError:
            raise
        except (MCPSurfaceSnapshotError, MCPWorkflowCapabilityBindingError) as error:
            raise MCPToolBindingError("reviewed MCP surface is unavailable") from error
        except Exception as error:  # callbacks and clients may carry sensitive text.
            raise MCPToolBindingError("semantic MCP invocation failed") from error

    return HostToolBinding(
        canonical_id=f"mcp:{binding_id}:{tool_id}",
        model_id=tool_id,
        handler=handler,
        label=tool_id,
        description="Call the workflow's reviewed read-only MCP tool.",
        input_schema=_thaw_json(model_input_schema),
        side_effect="read",
        approval_required="no",
    )


def _semantic_bindings_by_id(
    semantic_bindings: tuple[SemanticMCPToolBinding, ...],
) -> dict[str, SemanticMCPToolBinding]:
    result = {binding.workflow_tool_id: binding for binding in semantic_bindings}
    if len(result) != len(semantic_bindings):
        raise MCPToolBindingError("duplicate semantic MCP workflow tool ID")
    return result


def _validate_json_schema(
    value: Mapping[str, object], schema: Mapping[str, object]
) -> None:
    try:
        Draft202012Validator(_thaw_json(schema)).validate(value)
    except (SchemaError, ValidationError, TypeError, ValueError) as error:
        raise MCPToolBindingError(
            "semantic MCP value does not match its schema"
        ) from error


def _bounded_json_object(
    value: object, *, max_response_bytes: int
) -> dict[str, object]:
    normalized = _bounded_json_value(value, max_response_bytes=max_response_bytes)
    if not isinstance(normalized, dict):
        raise MCPToolBindingError("semantic MCP value must be a JSON object")
    return normalized


def _bounded_json_value(  # noqa: C901 - validate a closed JSON value in one traversal.
    value: object, *, max_response_bytes: int
) -> object:
    node_count = 0

    def normalize(item: object, depth: int) -> object:
        nonlocal node_count
        node_count += 1
        if depth > 32 or node_count > 100_000:
            raise MCPToolBindingError("semantic MCP value exceeds structural limits")
        if item is None or isinstance(item, (str, bool, int)):
            return item
        if isinstance(item, float):
            if not math.isfinite(item):
                raise MCPToolBindingError("semantic MCP value is not valid JSON")
            return item
        if isinstance(item, Mapping):
            result: dict[str, object] = {}
            for key, nested in item.items():
                if not isinstance(key, str):
                    raise MCPToolBindingError(
                        "semantic MCP object keys must be strings"
                    )
                result[key] = normalize(nested, depth + 1)
            return result
        if isinstance(item, list):
            return [normalize(nested, depth + 1) for nested in item]
        raise MCPToolBindingError("semantic MCP value is not JSON-compatible")

    normalized = normalize(value, 0)
    try:
        encoded = json.dumps(
            normalized, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as error:
        raise MCPToolBindingError("semantic MCP value is not valid JSON") from error
    if len(encoded) > max_response_bytes:
        raise MCPToolBindingError("semantic MCP value exceeds the byte limit")
    return normalized


def _freeze_json_schema(schema: Mapping[str, object]) -> Mapping[str, object]:
    if not isinstance(schema, Mapping):
        raise TypeError("JSON schema must be an object")
    frozen = _freeze_json(schema)
    if not isinstance(frozen, Mapping):
        raise TypeError("JSON schema must be an object")
    return frozen


def _freeze_json(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType(
            {key: _freeze_json(item) for key, item in value.items()}
        )
    if isinstance(value, list):
        return tuple(_freeze_json(item) for item in value)
    return value


def _thaw_json(value: object) -> object:
    if isinstance(value, Mapping):
        return {key: _thaw_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_thaw_json(item) for item in value]
    return value


def _policy_tool_mapping(policy: WorkflowPolicy) -> dict[str, str]:
    if not policy.declared_tools:
        raise MCPToolBindingError("policy does not declare read-only MCP capability")
    tool_ids = tuple(tool.tool_id for tool in policy.declared_tools)
    if tool_ids != policy.task_invocation.allowed_tool_ids:
        raise MCPToolBindingError("policy tool declaration is invalid")
    mapping = {tool.tool_id: tool.remote_tool_name for tool in policy.declared_tools}
    if len(mapping) != len(policy.declared_tools) or any(
        not key or not value for key, value in mapping.items()
    ):
        raise MCPToolBindingError("policy tool declaration is invalid")
    return mapping


def _selected_read_only_tool_mapping(
    policy: WorkflowPolicy, tools: tuple[DeclaredTool, ...] | None
) -> dict[str, str]:
    selected = policy.declared_tools if tools is None else tools
    if (
        "mcp_read_only" not in policy.required_capabilities
        or not selected
        or any(tool.side_effect != "read" for tool in selected)
    ):
        raise MCPToolBindingError("policy does not declare read-only MCP capability")
    expected = _policy_tool_mapping(policy)
    mapping = {tool.tool_id: tool.remote_tool_name for tool in selected}
    if any(
        expected.get(tool_id) != remote_name for tool_id, remote_name in mapping.items()
    ):
        raise MCPToolBindingError("policy tool declaration is invalid")
    return mapping


def _tools_by_name(
    tools: tuple[MCPDiscoveredTool, ...],
) -> dict[str, MCPDiscoveredTool]:
    result = {tool.name: tool for tool in tools}
    if len(result) != len(tools):
        raise MCPToolBindingError("MCP tool surface is invalid")
    return result
