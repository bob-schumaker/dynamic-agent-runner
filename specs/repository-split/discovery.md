<!-- rumdl-disable MD013 -->

# Repository Split Discovery

## Confirmed component manifest

The user confirmed the two-component split on 2026-11-21.

| ID | Component | Goal and responsibility | Inputs and outputs | Dependency |
| --- | --- | --- | --- | --- |
| `ADAPTERS` | `dynamic-agent-adapters` | Distribute reusable model- and provider-specific adapters built on DAR's public base structures. | Input: stable DAR protocols and host extension seams. Output: separately installable adapter implementations and compatibility metadata. | Depends on DAR; must not be imported by DAR. |
| `EXAMPLES` | `dynamic-agent-examples` | Own task-specific workflows and experiments, including floorplan and Fastmail. | Input: DAR runtime and optional adapters. Output: runnable example packages, workflow assets, probes, and their task-specific tests/docs. | Depends on DAR and optionally ADAPTERS; neither repo depends on EXAMPLES. |

## Shared decisions

- DAR remains the owner of generic runtime contracts, material verification,
  capability admission, lifecycle/resource controls, and normalized results.
- Adapter code may specialize a model/provider through DAR's public contracts;
  task prompts, task tools, and workflow-specific policies belong to EXAMPLES.
- Model weights and per-revision locks are data owned by model/workflow packages,
  not source code or a catalog that must be updated in DAR for every revision.
- The migration must preserve the existing behavior and acceptance evidence for
  the Fastmail and floorplan experiments.
- Both sibling repositories use the same baseline repository structure and
  build/test/lint/documentation support, modeled on DAR's current Python/Poetry
  conventions.

## Assumptions and open items

- Local staging checkout paths are `../dynamic-agent-adapters` and
  `../dynamic-agent-examples`. They are not the official sibling repositories
  until each has a GitHub remote. Git setup has no OCI Build configuration
  requirement. Local wheel builds support staging integration checks before then.
- Remote ownership/hosting details must be resolved for official repositories;
  OCI Build configuration is not part of Git setup. Publication and releases
  are separate from local staging and require their own authorization.
- Adapter integrations that need a new DAR extension contract must wait for the
  corresponding DAR contract to be approved and released. The existing
  `model-execution-plugin-interface` spec is the likely owner for nonstandard
  local model execution.
- The migration inventory will classify every current adapter/example file as
  moved, retained in DAR as generic infrastructure or contract coverage, or
  retired, with rationale.
