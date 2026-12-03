"""Unit coverage for the shared deterministic model-interface catalog."""

from model_interface_matrix import (
    controlled_tool_registry,
    controlled_tool_scenarios,
    controlled_tool_workflow,
)


def test_shared_catalog_contains_every_current_matrix_scenario() -> None:
    scenarios = controlled_tool_scenarios()

    assert [scenario.id for scenario in scenarios] == [
        "S1",
        "S2",
        "S2-invalid",
        "S2-wrong-type",
        "S2-invalid-enum",
        "S2-unknown",
        "S2-malformed",
        "S3",
        "S4",
        "S5",
        "S6",
    ]
    assert controlled_tool_workflow(scenarios[0]).runtime_manifest.package_id == (
        "controlled-tool-matrix"
    )


def test_s3_allows_final_text_after_the_required_initial_tool_call() -> None:
    scenario = next(item for item in controlled_tool_scenarios() if item.id == "S3")

    policy = controlled_tool_workflow(scenario).runtime_manifest.execution_policy

    assert policy["tool_choice_policy"] == {
        "initial": "required",
        "after_tool_result": "auto",
    }
    assert (
        "Do not call any other tool until lookup_record has returned its result."
        in scenario.prompt
    )


def test_controlled_workflow_passes_a_bounded_token_limit_to_the_model() -> None:
    scenario = next(item for item in controlled_tool_scenarios() if item.id == "S3")

    workflow = controlled_tool_workflow(
        scenario,
        model_parameters={"max_tokens": 256},
    )

    assert workflow.runtime_manifest.nodes[0].raw["model_parameters"] == {
        "max_tokens": 256
    }


def test_shared_registry_is_harmless_and_records_one_invocation() -> None:
    registry, invocations, results = controlled_tool_registry()

    assert registry.get_tool("create_record").handler(
        {"title": "DAR", "body": "controlled"}
    ) == {"record_id": "record-created"}
    assert invocations == [("create_record", {"title": "DAR", "body": "controlled"})]
    assert results == [("create_record", {"record_id": "record-created"})]
