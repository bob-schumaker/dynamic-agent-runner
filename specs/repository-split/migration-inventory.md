<!-- rumdl-disable MD013 -->

# Repository Split Migration Inventory

Status: T001–T004, T005a, T006, T007, T008a, T008b1, T008b2, T008c, T011,
T013, T014a–T014d, T015–T018, and Fastmail report/package transfers are
complete; T005b-index and T019 remain open.

## Source baseline

- Commit: `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23` (current `HEAD`).
- Original clean detached snapshot: `/private/tmp/dynamic-agent-runner-repository-split-baseline`.
- The first installed environment lacked `openai_model_registry` and `torch`;
  the original T001 outputs are retained below as the initial environment
  result. The snapshot was later unavailable. After the user updated the active
  Poetry environment, the commands were rerun against the same source commit
  in the active checkout. That checkout has a local test-group `torch` entry
  in `pyproject.toml` and pre-existing `poetry.lock` edits; no source
  implementation was changed. The lockfile was left untouched.
- Refreshed runtime: Python 3.14.6, Poetry 2.5.2, pytest 9.1.1, Ruff 0.15.22,
  `torch 2.15.0`; `openai_model_registry` imports successfully.
- No live model, Fastmail, Hugging Face, Marimo, or external-tool checks ran.

## T001 offline comparison commands

| Command | Initial clean-snapshot result | Refreshed result at pinned source commit |
| --- | --- | --- |
| `poetry run pytest tests/test_transformers_peft_model.py tests/test_qwen25_vl_3b_grpo_converter.py tests/test_dar_authoring_runner.py tests/test_local_model_runners.py -q` | Exit 2; 4 collection errors from missing `openai_model_registry`; no tests executed. | Exit 0; 162 passed in 4.17s. |
| `poetry run pytest tests/test_fastmail_triage_model.py tests/test_fastmail_triage_report.py tests/test_fastmail_live_probe.py tests/test_fastmail_support_probe_script.py tests/test_dar_authoring_runner.py tests/test_dar_authoring_mcp_tools.py -q` | Exit 2; 3 collection errors from missing `openai_model_registry`; no tests executed. | Exit 0; 97 passed in 3.74s. |
| `poetry run pytest -q` | Exit 2; 154 collection errors from missing `cryptography` and `openai_model_registry`; no tests executed. | Exit 1; 3164 passed, 1 failed, 1 skipped, 7 deselected in 83.53s. The failure is `tests/test_agent_engineering_plugin.py::test_classification_manifest_covers_every_source_input_and_mapped_output` (`ClassificationManifestError: classification manifest is stale or invalid`), outside the split components. |
| `poetry run ruff check src tests` | Exit 0; `All checks passed!` in the clean snapshot. | Exit 0; `All checks passed!`. |

The exact updated baseline above is the comparison receipt. The user directed
proceeding with the recorded baseline and inventory; the unrelated full-suite
manifest failure remains documented and out of split scope.

## Production path and symbol ownership

| Source path or symbol | Owner | Rationale and destination/disposition |
| --- | --- | --- |
| `src/dynamic_agent_runner/openai_compatible_external.py` | `ADAPTERS` | Reusable sync/async provider adapter and factories on `DARExternalAdapterProtocol`; moved with its tests to the adapter package and removed from DAR under T014d after installed-wheel acceptance. |
| `src/dynamic_agent_runner/apple_foundation_models.py:create_apple_foundation_external_adapter` | `ADAPTERS` symbol; rest `DAR` | T008b1 extracted the wrapper to `dynamic_agent_adapters.native_external`; its DAR source symbol and focused migration tests were removed under T014d after destination acceptance. Native Apple model loading, host policy, preflight implementation, and local adapter stay in DAR. |
| `src/dynamic_agent_runner/local_models.py:create_llama_cpp_external_adapter` | `ADAPTERS` symbol; rest `DAR` | T008b1 extracted the wrapper to `dynamic_agent_adapters.native_external`; its DAR source symbol and focused migration tests were removed under T014d after destination acceptance. Native loading, endpoint helpers, model-material resolution, local availability, and embedding types stay in DAR. |
| `src/dynamic_agent_runner/mlx_models.py:create_mlx_external_adapter`, `create_mlx_async_external_adapter`, `_create_mlx_external_descriptor`, `_mlx_health` | `ADAPTERS` symbols; rest `DAR` | The external wrapper factories live in `dynamic_agent_adapters.native_external`; their DAR source symbols and focused migration tests were removed under T014d after destination acceptance. MLX model loading, generic runtime, and public metadata/health helpers remain DAR. |
| `src/dynamic_agent_runner/qwen3_mlx_tools.py` and its five root exports | `ADAPTERS` | Moved to `dynamic_agent_adapters.qwen3_mlx_tools` and package root, with optional `mlx` extra and fake-only installed-wheel coverage through DAR 0.1.28. The DAR module, exports, script copy, and mapped tests were removed under T014d. Filtered module/spec history is preserved on sibling ref `history/qwen3`; no live MLX qualification ran. |
| `workflow_host/{jevstyle,julia1,kev,laya_mlx,litellm,von}_decision_adapter.py` | `ADAPTERS` | Reusable model/provider translations implementing public `DecisionModelAdapter`; moved to `dynamic_agent_adapters.decision_adapters` and removed from DAR under T014d after destination acceptance. Keep generic decision protocol, host routing, admission, and conformance in DAR. `jevstyle_decision_adapter.py` additionally uses the public `ModelExecutionBinding`, verified through the installed DAR wheel before extraction. |
| `workflow_host/fastmail_triage_report.py` | `EXAMPLES` | Task-specific report parser moved to `src/dynamic_agent_examples/fastmail/report.py` and the DAR source copy was removed under T014b. The host semantic binding constructor, direct model module, live probe module, and support command were removed after v6 generic host-runtime acceptance; their examples implementations remain canonical. Filtered history is preserved on `history/fastmail-runtime`. |
| `workflow_host/floorplan_mps_completion_probe.py` | `EXAMPLES` | Task-specific floorplan probe moved to `src/dynamic_agent_examples/floorplan/probe.py`; DAR duplicate removed under T014c after destination acceptance. |
| `workflow_host/profiles.py` | Mixed: base profile/control plane `DAR`; removed Fastmail constants, factory, profile creation, and validation branches `EXAMPLES` | Fastmail-specific model/profile behavior was removed after v6 generic host-runtime acceptance under T3.3. Generic profile and DAR pattern selection remain. |
| `workflow_host/host.py` | Mixed: generic host `DAR`; Fastmail configuration and adapter selection `EXAMPLES` | The Fastmail-specific profile constructor, model adapter selection, and configure function were removed after v6 acceptance under T3.3. General local/Apple setup and generic pattern selection remain DAR. |
| `workflow_host/runner.py` | Mixed: generic runner `DAR`; removed Fastmail-specific MCP dispatch and terminal normalization branches `EXAMPLES` | Generic semantic MCP bindings are selected by explicit host registration, while generic read-only dispatch continues to verify the reviewed target. The report normalizer is examples-owned and declared by the accepted successor package. |
| `workflow_host/cli.py` | Mixed: general `dar-workflow` CLI `DAR`; `configure-fastmail-triage-llama-cpp` `EXAMPLES` | The Fastmail-only command and dispatch were removed after v6 acceptance under T3.3; its successor configuration is owned by examples. |
| `tests/fixtures/natural-language-workflow-authoring/floorplan-svg/**` | `EXAMPLES` | All 11 authored workflow, material, descriptor, converter, and task-tool files moved under `examples/floorplan-svg/`; DAR duplicate removed under T014c. |
| `tests/fixtures/fastmail-triage/{hostile-projection,live-shape-projection}.json`; `tests/fixtures/workflow-model-support-matrix/fastmail-triage-synthetic-v1.json` | `EXAMPLES` | Deidentified task fixtures moved intact to examples and the DAR source copies were removed under T014b. |
| Accepted Fastmail v4 authored workflow package (`fastmail-inbox-triage-qwen-v4`, digest `ce7f3d349745ee113ed6d11584cb58e87bdc896a2b1625babcbc9f7ed46a54ec`) | `EXAMPLES`, recovered | Exact five-file package copied from host DAR authoring staging into `dynamic-agent-examples/examples/fastmail-inbox-triage-qwen-v4`; manifest, payload hashes, byte counts, and recomputed content digest match. The descriptor requires DAR 0.2.1. Keep accepted bytes unchanged; runnable acceptance needs approved contracts and a compatible local DAR wheel. |
| `scripts/run_fastmail_support_probe.py` | `EXAMPLES` | Removed from DAR under T014a after the examples-owned command and test passed. |
| `scripts/run_floorplan_mps_completion_probe.py` | `EXAMPLES` | Task-specific direct script entry point moved with its tests and workflow; DAR duplicate removed under T014c. |
| `scripts/run_live_model_interface_matrix.py` | `ADAPTERS` | Moved with Qwen3 qualification support to the adapter repository; DAR script copy removed under T014d. Manual model/provider compatibility runner; live execution remains separately authorized. |
| `src/dynamic_agent_runner/external_adapter.py`, `decision_models.py`, `multimodal_model_runner.py`, `workflow_host/external_adapter_registry.py`, `workflow_host/model_execution_binding.py`, `workflow_host/local_model_runners.py`, `workflow_host/transformers_peft_model.py`, `workflow_host/model_materials.py`, `workflow_host/model_material_admission.py`, `local_model_preparation.py`, `hugging_face_support.py`, `hugging_face_models.py`, `mlx_local_embedding.py`, `workflow_host/{embedding_execution,mlx_embedding_abi,mlx_roberta_embedding_abi,mlx_roberta_weight_preparation,mlx_v4_weight_preparation}.py`, `workflow_host/{mcp_surfaces,mcp_tools}.py`, `workflow_host/descriptor.py`, `errors.py` | `DAR` | Generic protocols, runner/runtime implementations, verified material and descriptor admission, embedding contracts, public Hub discovery/support, native Apple surface integration and package errors stay in DAR. `mlx_local_embedding.py` and the receiver-owned MLX weight preparers are sealed execution/admission boundaries, not provider wrappers. `mcp_tools.py` supports host-installed semantic callbacks bound to one declared workflow tool and reviewed read-only remote; workflows without a matching registration retain schema-validated pass-through. |
| `src/dynamic_agent_runner/openai_client.py`, `litellm_client.py`, `workflow_host/host.py`, `runner.py`, `profiles.py`, `cli.py`, `workflow_host/__init__.py`, and `src/dynamic_agent_runner/__init__.py` | `DAR`, except listed mixed symbols and exports | Keep default transports/auth, generic host lifecycle, and public contracts in DAR. Apply only the symbol/API dispositions listed here. |
| Other files under `src/dynamic_agent_runner/` and `workflow_host/` | `DAR` | `rg --files` and inbound import checks found no other provider/model adapter candidate; generic execution, host, policy, packaging, and authoring modules remain DAR. |

### Public imports, commands, and references

- The OpenAI-compatible adapter's eight `src/dynamic_agent_runner/__init__.py`
  exports and module were removed under T014d after installed-wheel acceptance
  (versioned move; no reverse-dependency shim). Its eight exports remain public
  from the adapter package.
- The four native wrapper factory exports and five Qwen3 exports were removed
  under T014d after destination acceptance. No adapter-owned symbols remain in
  DAR's root `__all__`. The clean-break support floor is reconciled under T017.
- Module-path imports of all six decision adapters are versioned moves. The
  generic `DecisionModelAdapter` protocol, `DecisionModelBinding`, and
  DAR host-facing executor remain in DAR. Their dedicated DAR modules/tests,
  smoke and preflight commands, runtime locks, and qualification receipts were
  removed after their adapter-owned replacements passed; provenance paths in
  the historical decision-model corpus remain as source-history references.
- `dar-workflow configure-fastmail-triage-llama-cpp` is an `EXAMPLES` command
  move. General `dynamic-agent-runner`, `dar-package`, `dar-workflow`, and
  `dar-workflow-run` commands remain DAR.
- `README.md`, `docs/files/python-api.rst`, and
  `docs/files/validation-and-testing.rst` are mixed DAR docs. Move
  adapter-specific how-to sections to ADAPTERS, retain generic contracts in
  DAR, and point floorplan/Fastmail evidence to the canonical examples corpus.

### T017 version and repository alignment

| Repository | Package version | DAR requirement | Related package range |
| --- | --- | --- | --- |
| `dynamic-agent-runner` | `0.3.0` | — | — |
| `dynamic-agent-adapters` | `0.1.0` | `>=0.3.0,<0.4.0` | — |
| `dynamic-agent-examples` | `0.1.0` | `>=0.3.0,<0.4.0` | Optional adapters extra `>=0.1.0,<0.2.0` |

DAR 0.3.0 is the next minor release after the checked package version 0.2.1;
it carries the breaking removal of transferred public imports and the current
generic host contracts required by both siblings. All three READMEs link to
their canonical GitHub `origin`. The group Poetry project installs all three
local repositories. Adapter's standalone lock (still DAR 0.1.28) and the
examples portable lock remain part of the deferred T005b-index gate; no
package has been published.
- `specs/fastmail-inbox-triage/**` moves to EXAMPLES with its redacted receipt.
  Keep `specs/multimodal-model-runner-protocol/**` and
  `specs/natural-language-workflow-authoring/**` as DAR canonical contracts,
  updating implementation/evidence links. Keep
  `specs/external-model-adapter-protocol/**`,
  `specs/model-execution-plugin-interface/**`,
  `specs/local-model-runner-interface/**`, and
  `specs/mlx-local-embedding-adapter/**` in DAR as contract authority.
- Move adapter implementation corpora
  `specs/openai-compatible-external-adapter/**`,
  `specs/native-model-adapter-migration/**`,
  `specs/mlx-local-model-tool-use/**`,
  `specs/litellm-decision-model-adapter/**`, and
  `specs/decision-model-support/references/jev-style-local-options.md` to
  ADAPTERS. Keep `specs/mlx-local-model-adapter/**` and
  `specs/apple-foundation-model-adapter/**` as DAR runtime/API authorities,
  extracting external-wrapper implementation guidance to adapter docs.
- Keep `specs/decision-model-support/{spec,plan,tasks,validation}.md` as mixed
  DAR history with section-level cross-links; move its comparative
  `model-evaluation.md` and experimental evidence to EXAMPLES, with adapter
  qualification receipts linked to their canonical ADAPTERS location.

### `EXAMPLES` test IDs

- Move all tests in `test_fastmail_triage_model.py`:
  `test_fastmail_triage_qwen_binding_is_pinned_and_offline`.
- Move all tests in `test_fastmail_triage_report.py`:
  `test_parse_fastmail_triage_report_accepts_bounded_read_only_report`,
  `test_parse_fastmail_triage_report_rejects_unbounded_or_actionable_output`.
- Move all tests in `test_fastmail_live_probe.py`:
  `test_fastmail_probe_rejects_missing_authorization_before_dispatch`,
  `test_fastmail_probe_rejects_non_supported_cell_before_dispatch`,
  `test_fastmail_probe_rejects_stale_material_before_dispatch`,
  `test_fastmail_probe_dispatches_once_and_renders_only_redacted_receipt`.
- Move all tests in `test_fastmail_support_probe_script.py`:
  `test_command_requires_opt_in_before_inspecting_or_opening_a_host`,
  `test_command_rejects_an_unknown_workflow_before_opening_a_host`,
  `test_command_rejects_static_policy_mismatch_before_opening_a_host`,
  `test_command_rejects_the_removed_support_facts_argument`,
  `test_command_runs_one_inspected_saved_workflow_and_writes_redacted_receipt`.
- Move all tests in `test_floorplan_mps_completion_probe.py`:
  `test_floorplan_profile_derives_all_sealed_output_assets`,
  `test_floorplan_probe_rejects_an_unauthorized_cell_before_dispatch`,
  `test_floorplan_probe_requires_a_complete_reaped_svg_result`,
  `test_floorplan_probe_renders_only_the_fixed_redacted_receipt`.
- Move all tests in `test_floorplan_mps_completion_probe_script.py`:
  `test_command_requires_opt_in_before_inspecting_or_opening_a_host`.
- Move all tests in `test_floorplan_svg_fixture.py`:
  `test_floorplan_matrix_profiles_bind_synthetic_and_mps_facts`,
  `test_floorplan_fixture_stages_a_workflow_owned_svg_validator`,
  `test_floorplan_package_binds_a_sealed_generation_descriptor`,
  `test_floorplan_package_without_materials_rejects_before_converter_validation`
  → `test_floorplan_package_without_materials_is_rejected` (renamed to remove
  the private validation-order assertion),
  `test_floorplan_package_tampering_rejects_before_ingress_or_runner_creation`.
- Move all tests in `test_qwen25_vl_3b_grpo_converter.py`:
  `test_qwen_converter_packs_one_valid_sealed_image`,
  `test_qwen_converter_decodes_its_private_canonical_input`,
  `test_qwen_converter_replays_the_initial_image_for_continuation`,
  `test_floorplan_package_sets_the_qwen_generation_ceiling`,
  `test_qwen_converter_rejects_invalid_or_unsupported_image_bytes`.
- Extract only the following cases from mixed DAR test files:
  - `test_dar_authoring_mcp_tools.py`: `test_fastmail_triage_defaults_to_bounded_unread_query_and_projection`,
    `test_fastmail_live_shape_fixture_is_bounded_and_deidentified`
    → `tests/test_fastmail_triage_model.py`; binding constraint and hostile
    content cases → `tests/test_fastmail_triage_binding.py`. Function IDs are
    preserved.
  - `test_dar_authoring_runner.py`: `test_fastmail_terminal_output_rejects_raw_projected_messages`,
    `test_fastmail_terminal_output_normalizes_a_classified_report`,
    `test_floorplan_run_validates_shaped_terminal_output_after_image_delivery`;
    the Fastmail cases → `tests/test_fastmail_report_processor.py`, the
    floorplan case → `tests/test_floorplan_workflow.py`, unchanged function
    IDs.
  - `test_dar_authoring_profiles.py`:
    `test_control_plane_creates_pinned_fastmail_llama_cpp_profile` was retired
    under T3.3 with the Fastmail-specific profile constructor. Generic GGUF
    pattern-profile behavior remains covered by DAR host-composition tests;
    package identity and pinned material are covered in examples.
  - `test_workflow_model_support_matrix.py`: `test_fastmail_synthetic_profile_requires_fixture_bound_tool_material`,
    `test_fastmail_synthetic_profile_dispatches_one_read_only_tool_call` →
    `tests/test_fastmail_support_matrix.py`, unchanged function IDs.
  - `test_floorplan_cleanup.py`:
    `test_scenario_recipe_records_are_test_fixture_assets` →
    `tests/test_floorplan_workflow.py`, unchanged function ID.
- Move the DMS comparative/experiment test files in full to EXAMPLES:
  `test_context_compression_dms13_runner.py`, `test_decision_model_evaluation.py`,
  `test_decision_transfer_evaluation.py`, `test_dms01_additions_runner.py`,
  `test_dms14_transfer_runner.py`, `test_dms20_batch_runner.py`,
  `test_dms20_extension_runner.py`, `test_dms20_mlx_decision_runner.py`,
  `test_dms20_mlx_runner.py`, `test_dms20_nimble_mps_runner.py`,
  `test_dms20_optimization_runner.py`, `test_dms20_transfer_runner.py`,
  `test_dms20_von_rerun_runner.py`, `test_jevstyle_dms12_runner.py`,
  `test_julia1_dms01_runner.py`, `test_kev08_dms01_runner.py`,
  `test_kev_dms01_runner.py`, `test_laya_mlx_dms08_runner.py`,
  `test_litjev_dms06_runner.py`, `test_poorjev_dms06_runner.py`, and
  `test_von_dms06_runner.py`. Each file's existing collected pytest node IDs
  remain unchanged.

### `ADAPTERS` test IDs

- Move all cases from `test_openai_compatible_external.py`,
  `test_native_model_adapter_migration.py`,
  `test_jevstyle_decision_adapter.py`, `test_julia1_decision_adapter.py`,
  `test_kev_decision_adapter.py`, `test_laya_mlx_decision_adapter.py`,
  `test_litellm_decision_adapter.py`, `test_von_decision_adapter.py`,
  `test_decision_adapter_imports.py`, `test_dms16_smoke_runner.py`,
  `test_preflight_dms16.py`, and `test_jevstyle_dms17_smoke_runner.py`.
  Preserve each collected function ID. These tests use fake model/provider
  collaborators except separately gated manual checks.
- From `test_mlx_models.py`, move Qwen3-specific cases:
  `test_qwen3_helper_owns_native_envelope_codec_for_pinned_model`,
  `test_qwen3_async_helper_owns_native_envelope_codec_for_pinned_model`,
  `test_qwen3_helper_rejects_unsupported_tool_choice_before_generation`,
  `test_qwen3_helper_serializes_concurrent_generation`,
  `test_qwen3_codec_rejects_ambiguous_native_tool_envelopes`,
  `test_qwen3_codec_uses_one_native_tool_envelope_when_prose_surrounds_it` →
  `tests/test_qwen3_mlx_adapter.py`, unchanged function IDs.
  `test_model_interface_parity_mlx_qwen3_owned_codec_native_scenarios` was
  retired under T014d: its pinned-adapter assertions are now covered by the
  destination Qwen3 codec and executor cases; the stock MLX parity test remains
  in DAR.
  Keep the remaining generic MLX runner cases in DAR.
- From `test_executor.py`, move adapter-specific integration cases:
  `test_jevstyle_binding_runs_through_the_workflow_decision_host`,
  `test_jevstyle_binding_obeys_workflow_host_limits`,
  `test_jevstyle_engine_errors_are_redacted_by_the_workflow_host`, and
  `test_execute_workflow_runs_pinned_qwen3_tool_call_through_registry`.
  Move the Jevstyle cases to `tests/test_decision_adapter_execution.py` and the
  Qwen3 case to `tests/test_qwen3_mlx_adapter.py`, preserving function IDs.
  Retain or replace with generic fakes any DAR conformance assertion that must
  continue to prove executor behavior without sibling installation.
- From `test_decision_models.py`, move concrete-adapter cases
  `test_dms16_adapters_bind_only_to_exact_workflow_decision_profiles` and
  `test_dms16_runtime_identity_binds_to_shared_optional_extra_lock` →
  `tests/test_decision_adapters.py`, preserving function IDs; retain
  generic `DecisionModelAdapter` contract tests in DAR.

### `DAR` retained tests and exact commands

- Retain generic/native execution tests, including
  `test_transformers_peft_model.py`, `test_local_model_runners.py`,
  `test_local_models.py`, `test_mlx_local_embedding.py`,
  `test_hugging_face_models.py`, `test_hugging_face_support.py`,
  `test_external_adapter_protocol.py`, `test_external_adapter_registry.py`,
  `test_decision_models.py` generic cases, and generic cases from mixed files.
- Source test IDs map unchanged unless listed above as an extracted test. The
  retained focused command is:
  `poetry run pytest tests/test_transformers_peft_model.py tests/test_local_model_runners.py tests/test_external_adapter_protocol.py tests/test_external_adapter_registry.py -q`.
- Destination examples acceptance commands (with mixed cases split into the
  requested destination test files):
  `poetry run pytest tests/test_floorplan_workflow.py tests/test_floorplan_probe.py tests/test_floorplan_probe_script.py tests/test_qwen25_vl_3b_grpo_converter.py -q`
  and
  `poetry run pytest tests/test_fastmail_triage_model.py tests/test_fastmail_triage_report.py tests/test_fastmail_live_probe.py tests/test_fastmail_support_probe_script.py -q`.
  T011/T012 must document the exact function-to-destination node-ID mapping
  where the source's mixed files are split; the IDs above are the source
  authority.
- Adapter acceptance uses fake transports/models. T006 RED command was
  `poetry run pytest tests/test_openai_compatible_distribution.py -q` in the
  adapter repo, producing two expected missing-module failures. GREEN built
  `dynamic_agent_adapters-0.1.0-py3-none-any.whl`, installed it into the Poetry
  environment with `poetry run pip install --no-deps dist/dynamic_agent_adapters-0.1.0-py3-none-any.whl`,
  then ran `poetry run pytest tests/test_openai_compatible_distribution.py tests/test_openai_compatible_external.py -q`
  (15 passed). This ran beside released DAR 0.1.28; no live endpoint calls ran.
- DMS experiment pytest commands are `poetry run pytest -q` in the examples
  package, with no live calls. Adapter qualification tests run in the adapter
  package with fake runtime injection. Manual preflight/smoke/live commands
  stay opt-in and are never part of ordinary CI.

## Manual scripts and decision-model evidence

- `tests/manual/preflight_dms16.py`, `smoke_dms16.py`, and
  `smoke_jevstyle_dms17.py` move to ADAPTERS as opt-in compatibility/material
  qualification. Matching tests are `test_preflight_dms16.py`,
  `test_dms16_smoke_runner.py`, and `test_jevstyle_dms17_smoke_runner.py`.
- Move to EXAMPLES the comparative/experiment scripts:
  `tests/manual/run_context_compression_dms13.py`,
  `run_dms01_additions.py`, `run_dms14_transfer.py`, every
  `run_dms20_*.py`, `convert_dms20_mlx_4bit.py`,
  `run_jevstyle_dms12.py`, `run_julia1_dms01.py`, `run_kev08_dms01.py`,
  `run_kev_dms01.py`, `run_laya_mlx_dms08.py`, `run_litjev_dms06.py`,
  `run_poorjev_dms06.py`, and `run_von_dms06.py`. Preserve inter-runner
  imports within examples and preserve historical approval receipts unchanged.
- `scripts/evaluate_decision_models.py`,
  `scripts/evaluate_decision_transfer.py`, and their evaluation tests move to
  EXAMPLES; they operate on frozen corpora and aggregate experiment reports,
  not runtime policy.
- Keep `specs/decision-model-support/{spec,plan,tasks,validation}.md` as mixed
  DAR canonical history; move its comparative `model-evaluation.md` and all
  `evaluation/**` to EXAMPLES except adapter technical qualification evidence.
  ADAPTERS canonical exceptions are `dms16-smoke-*.json`,
  `dms17-smoke-*.json`, `preflight-dms16*.json`,
  `preflight-jevstyle-v3-dms17-2026-10-03.json`,
  `jevstyle-v3-dms17-profile-admission.json`,
  `jevstyle-{mlx,gguf,torch}-runtime/**`, and `laya-mlx-runtime/**`.
  Examples links to those receipts; there are no duplicate editable authorities.
- No Poetry console scripts exist for these manual runners/evaluators; their
  command surfaces are direct script paths. Smoke scripts hash source paths,
  root/runtime lockfiles, and authorization scope, so moved paths require a new
  scope and cannot reuse historical approval digests.

## T002 inbound-reference checks and unresolved gates

`rg --files src/dynamic_agent_runner tests/fixtures scripts docs/files specs`
was compared with the ownership tables. The repository has no `.github/`
workflow directory or other tracked CI configuration at this baseline; CI
scaffolding is a T004/T005 destination deliverable, not a file transfer.
`rg` import/reference searches found
the mixed consumers recorded above, including retained generic imports from
`local_models.py`, `mlx_models.py`, and `apple_foundation_models.py`.
`qwen3_mlx_tools.py` is used by generic executor tests and the manual live
matrix; the Qwen3-specific cases are mapped above. No `.codegraph/` index exists
in the pinned repository, so this used direct repository searches and source
inspection.

T003 decisions recorded from the user direction to proceed:

1. The pinned-source baseline is accepted as recorded, including the unrelated
   full-suite classification-manifest failure; no unrelated correction is
   included in this split.
2. This complete path/test/API inventory and the proposed
   `ADAPTERS`/`EXAMPLES` dispositions, including DMS experiment ownership and
   section-level split of mixed DAR files/specs, are accepted for execution.
3. Local staging checkouts are `../dynamic-agent-adapters` and
   `../dynamic-agent-examples`. Both are initialized on `main` without
   remotes, but do not count as the official sibling repositories until each
   has a GitHub remote. Git setup has no OCI Build configuration requirement. Local wheel builds may validate staging integration before
   setup;
   publication and release remain separate.
4. Adapter-owned public imports and CLI entry points use versioned moves, with
   no reverse-dependency shim. Public removal remains gated on destination
   acceptance and a documented release boundary. Remote release policy is
   deferred until publication is requested.
5. Fastmail's fixed MCP query/projection requires a new host semantic-binding
   contract; model selection requires a public host adapter-composition
   contract. Draft DAR feature specs are in
   `specs/host-semantic-mcp-bindings/spec.md` and
   `specs/host-model-adapter-composition/spec.md`. Fastmail source removal
   waits for those contracts to be approved, released, and consumed.
   Floorplan has no new runtime contract gap: replace its tests' private-helper
   usage with existing public host APIs.
6. The accepted Fastmail v4 package bytes were recovered on 2026-11-27 from the
   host's DAR authoring staging directory and transferred intact. The exact
   source path, content digest calculation, and file-level verification are in
   `specs/repository-split/validation.md`. Its `required_version: 0.2.1` is
   preserved. Do not reconstruct or rewrite the package; runnable acceptance
   remains gated on DAR contract work and compatibility verification.

Read-only source discovery found no matching repositories in the configured
`bob-schumaker` GitHub account. An exact-identity search across the accessible
Personal and Repos/github folders found only DAR test/spec references to the
Fastmail v4 ID/digest, not its four-file package bytes. The user explicitly
authorized local staging checkouts without destination remotes and directed
the split; both staging checkouts were initialized at the paths above. The
2026-11-27 clarification makes remote repository setup a prerequisite for
considering them official sibling repositories. Git setup has no OCI Build
configuration requirement.

T003 is complete. OpenAI-compatible adapter and floorplan source/test/spec
history have been transferred additively to the siblings; DAR copies remain
until T014. The examples full-install gate remains open due to authorization
errors resolving the optional adapter dependency. Fastmail's report parser and
accepted v4 package have transferred; its remaining workflow extraction and
runnable acceptance remain gated on the DAR contracts and runtime compatibility.

### Whole-file pytest node-ID crosswalk

For these whole-file moves, every collected source node ID maps to the same
function name in the same relative test path in the destination. This is the
source-to-destination mapping; focused commands are stated above.

#### `dynamic-agent-adapters`

- `tests/test_openai_compatible_external.py` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py`:
  - `tests/test_openai_compatible_external.py::test_async_adapter_cancellation_uses_separate_sync_health_probe` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_async_adapter_cancellation_uses_separate_sync_health_probe`
  - `tests/test_openai_compatible_external.py::test_config_hides_key_and_rejects_invalid_timeout` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_config_hides_key_and_rejects_invalid_timeout`
  - `tests/test_openai_compatible_external.py::test_default_factory_uses_explicit_transport_controls` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_default_factory_uses_explicit_transport_controls`
  - `tests/test_openai_compatible_external.py::test_external_adapter_tool_call_reenters_executor_once` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_external_adapter_tool_call_reenters_executor_once`
  - `tests/test_openai_compatible_external.py::test_health_requires_exact_service_model_and_generation_uses_service_id` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_health_requires_exact_service_model_and_generation_uses_service_id`
  - `tests/test_openai_compatible_external.py::test_health_timeout_discards_late_blocking_probe` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_health_timeout_discards_late_blocking_probe`
  - `tests/test_openai_compatible_external.py::test_malformed_transport_response_fails_closed` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_malformed_transport_response_fails_closed`
  - `tests/test_openai_compatible_external.py::test_service_wire_request_preserves_order_and_tool_choice` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_service_wire_request_preserves_order_and_tool_choice`
  - `tests/test_openai_compatible_external.py::test_url_policy_accepts_https_and_loopback_http` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_url_policy_accepts_https_and_loopback_http`
  - `tests/test_openai_compatible_external.py::test_url_policy_rejects_unsafe_endpoints` → `dynamic-agent-adapters/tests/test_openai_compatible_external.py::test_url_policy_rejects_unsafe_endpoints`
- `tests/test_native_model_adapter_migration.py` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py`:
  - `tests/test_native_model_adapter_migration.py::test_apple_binding_without_structured_capability_denies_json_schema` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_apple_binding_without_structured_capability_denies_json_schema`
  - `tests/test_native_model_adapter_migration.py::test_apple_capability_profile_changes_canonical_identity` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_apple_capability_profile_changes_canonical_identity`
  - `tests/test_native_model_adapter_migration.py::test_apple_external_adapter_is_async_only_and_omits_callback_tools` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_apple_external_adapter_is_async_only_and_omits_callback_tools`
  - `tests/test_native_model_adapter_migration.py::test_async_deadline_cancels_without_late_response` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_async_deadline_cancels_without_late_response`
  - `tests/test_native_model_adapter_migration.py::test_external_factories_reject_alias_ambiguity_and_invalid_timeout` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_external_factories_reject_alias_ambiguity_and_invalid_timeout`
  - `tests/test_native_model_adapter_migration.py::test_facade_health_timeout_and_worker_saturation_fail_closed` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_facade_health_timeout_and_worker_saturation_fail_closed`
  - `tests/test_native_model_adapter_migration.py::test_llama_and_mlx_binding_changes_change_descriptor_identity` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_llama_and_mlx_binding_changes_change_descriptor_identity`
  - `tests/test_native_model_adapter_migration.py::test_llama_and_mlx_factories_reject_multi_alias_bindings` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_llama_and_mlx_factories_reject_multi_alias_bindings`
  - `tests/test_native_model_adapter_migration.py::test_llama_external_adapter_projects_identity_and_sync_response` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_llama_external_adapter_projects_identity_and_sync_response`
  - `tests/test_native_model_adapter_migration.py::test_mlx_exact_codec_advertises_and_normalizes_tool_calls` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_mlx_exact_codec_advertises_and_normalizes_tool_calls`
  - `tests/test_native_model_adapter_migration.py::test_mlx_external_adapters_match_sync_and_async_modes` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_mlx_external_adapters_match_sync_and_async_modes`
  - `tests/test_native_model_adapter_migration.py::test_mlx_text_only_binding_denies_tools_and_structured_output` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_mlx_text_only_binding_denies_tools_and_structured_output`
  - `tests/test_native_model_adapter_migration.py::test_native_errors_are_redacted_at_the_external_boundary` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_native_errors_are_redacted_at_the_external_boundary`
  - `tests/test_native_model_adapter_migration.py::test_parity_projection_excludes_unstable_response_metadata` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_parity_projection_excludes_unstable_response_metadata`
  - `tests/test_native_model_adapter_migration.py::test_sync_async_offload_does_not_schedule_health_recursively` → `dynamic-agent-adapters/tests/test_native_model_adapter_migration.py::test_sync_async_offload_does_not_schedule_health_recursively`
- `tests/test_jevstyle_decision_adapter.py` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py`:
  - `tests/test_jevstyle_decision_adapter.py::test_adapter_rejects_choice_outside_the_declared_option_set` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_adapter_rejects_choice_outside_the_declared_option_set`
  - `tests/test_jevstyle_decision_adapter.py::test_adapter_rejects_invalid_or_incomplete_probabilities` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_adapter_rejects_invalid_or_incomplete_probabilities`
  - `tests/test_jevstyle_decision_adapter.py::test_adapter_supports_mlx_decide_many_runtime_interface` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_adapter_supports_mlx_decide_many_runtime_interface`
  - `tests/test_jevstyle_decision_adapter.py::test_candidate_rejects_execution_binding_for_another_model` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_candidate_rejects_execution_binding_for_another_model`
  - `tests/test_jevstyle_decision_adapter.py::test_inference_failure_does_not_load_another_backend` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_inference_failure_does_not_load_another_backend`
  - `tests/test_jevstyle_decision_adapter.py::test_jevstyle_binding_rejects_context_retention_use` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_jevstyle_binding_rejects_context_retention_use`
  - `tests/test_jevstyle_decision_adapter.py::test_noul_maps_to_scores_in_request_order` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_noul_maps_to_scores_in_request_order`
  - `tests/test_jevstyle_decision_adapter.py::test_optional_runtime_loader_is_never_called_for_unselected_backend` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_optional_runtime_loader_is_never_called_for_unselected_backend`
  - `tests/test_jevstyle_decision_adapter.py::test_score_probabilities_map_from_ordered_indexes_to_option_ids` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_score_probabilities_map_from_ordered_indexes_to_option_ids`
  - `tests/test_jevstyle_decision_adapter.py::test_selected_adapter_maps_choice_and_has_exact_profile_binding` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_selected_adapter_maps_choice_and_has_exact_profile_binding`
  - `tests/test_jevstyle_decision_adapter.py::test_selected_engine_loader_receives_host_material_execution_binding` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_selected_engine_loader_receives_host_material_execution_binding`
  - `tests/test_jevstyle_decision_adapter.py::test_selected_loader_is_called_once_and_load_failure_never_falls_back` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_selected_loader_is_called_once_and_load_failure_never_falls_back`
  - `tests/test_jevstyle_decision_adapter.py::test_selector_prefers_gguf_for_cpu` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_selector_prefers_gguf_for_cpu`
  - `tests/test_jevstyle_decision_adapter.py::test_selector_prefers_mlx_only_on_eligible_apple_silicon` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_selector_prefers_mlx_only_on_eligible_apple_silicon`
  - `tests/test_jevstyle_decision_adapter.py::test_selector_rejects_invalid_machine_configuration` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_selector_rejects_invalid_machine_configuration`
  - `tests/test_jevstyle_decision_adapter.py::test_selector_skips_unadmitted_profiles_and_fails_before_loading_if_none` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_selector_skips_unadmitted_profiles_and_fails_before_loading_if_none`
  - `tests/test_jevstyle_decision_adapter.py::test_selector_uses_torch_cpu_when_gguf_is_unavailable` → `dynamic-agent-adapters/tests/test_jevstyle_decision_adapter.py::test_selector_uses_torch_cpu_when_gguf_is_unavailable`
- `tests/test_julia1_decision_adapter.py` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py`:
  - `tests/test_julia1_decision_adapter.py::test_choice_maps_named_julia_answer_to_declared_option` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_choice_maps_named_julia_answer_to_declared_option`
  - `tests/test_julia1_decision_adapter.py::test_choice_rejects_answers_outside_the_declared_options` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_choice_rejects_answers_outside_the_declared_options`
  - `tests/test_julia1_decision_adapter.py::test_julia_adapter_is_workflow_decision_only` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_julia_adapter_is_workflow_decision_only`
  - `tests/test_julia1_decision_adapter.py::test_noul_maps_boolean_probability_by_ids_and_order` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_noul_maps_boolean_probability_by_ids_and_order`
  - `tests/test_julia1_decision_adapter.py::test_noul_rejects_malformed_probabilities` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_noul_rejects_malformed_probabilities`
  - `tests/test_julia1_decision_adapter.py::test_noul_requires_exact_yes_no_option_ids` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_noul_requires_exact_yes_no_option_ids`
  - `tests/test_julia1_decision_adapter.py::test_rejects_missing_answers_and_answer_type_mismatch` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_rejects_missing_answers_and_answer_type_mismatch`
  - `tests/test_julia1_decision_adapter.py::test_rejects_unrequested_answer_ids` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_rejects_unrequested_answer_ids`
  - `tests/test_julia1_decision_adapter.py::test_score_maps_probabilities_to_option_ids_in_request_order` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_score_maps_probabilities_to_option_ids_in_request_order`
  - `tests/test_julia1_decision_adapter.py::test_score_rejects_choice_shaped_answer` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_score_rejects_choice_shaped_answer`
  - `tests/test_julia1_decision_adapter.py::test_score_rejects_out_of_range_or_malformed_probabilities` → `dynamic-agent-adapters/tests/test_julia1_decision_adapter.py::test_score_rejects_out_of_range_or_malformed_probabilities`
- `tests/test_kev_decision_adapter.py` → `dynamic-agent-adapters/tests/test_kev_decision_adapter.py`:
  - `tests/test_kev_decision_adapter.py::test_kev_adapter_is_workflow_decision_only` → `dynamic-agent-adapters/tests/test_kev_decision_adapter.py::test_kev_adapter_is_workflow_decision_only`
  - `tests/test_kev_decision_adapter.py::test_kev_choice_maps_named_options_and_uses_pinned_serving_limits` → `dynamic-agent-adapters/tests/test_kev_decision_adapter.py::test_kev_choice_maps_named_options_and_uses_pinned_serving_limits`
  - `tests/test_kev_decision_adapter.py::test_kev_imports_its_optional_api_only_when_decide_is_selected` → `dynamic-agent-adapters/tests/test_kev_decision_adapter.py::test_kev_imports_its_optional_api_only_when_decide_is_selected`
  - `tests/test_kev_decision_adapter.py::test_kev_noul_maps_false_true_probabilities_by_option_id_and_order` → `dynamic-agent-adapters/tests/test_kev_decision_adapter.py::test_kev_noul_maps_false_true_probabilities_by_option_id_and_order`
  - `tests/test_kev_decision_adapter.py::test_kev_rejects_malformed_probabilities` → `dynamic-agent-adapters/tests/test_kev_decision_adapter.py::test_kev_rejects_malformed_probabilities`
  - `tests/test_kev_decision_adapter.py::test_kev_score_returns_probabilities_in_request_order` → `dynamic-agent-adapters/tests/test_kev_decision_adapter.py::test_kev_score_returns_probabilities_in_request_order`
- `tests/test_laya_mlx_decision_adapter.py` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py`:
  - `tests/test_laya_mlx_decision_adapter.py::test_choice_preserves_option_ids_and_validates_result` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py::test_choice_preserves_option_ids_and_validates_result`
  - `tests/test_laya_mlx_decision_adapter.py::test_laya_adapter_is_workflow_decision_only` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py::test_laya_adapter_is_workflow_decision_only`
  - `tests/test_laya_mlx_decision_adapter.py::test_laya_rejects_missing_answers_and_noul_for_other_option_ids` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py::test_laya_rejects_missing_answers_and_noul_for_other_option_ids`
  - `tests/test_laya_mlx_decision_adapter.py::test_laya_rejects_missing_or_unrequested_answer_ids` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py::test_laya_rejects_missing_or_unrequested_answer_ids`
  - `tests/test_laya_mlx_decision_adapter.py::test_laya_rejects_wrong_answer_type_and_declared_choice_mismatch` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py::test_laya_rejects_wrong_answer_type_and_declared_choice_mismatch`
  - `tests/test_laya_mlx_decision_adapter.py::test_noul_maps_probability_to_yes_no_in_request_order` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py::test_noul_maps_probability_to_yes_no_in_request_order`
  - `tests/test_laya_mlx_decision_adapter.py::test_noul_rejects_malformed_probability` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py::test_noul_rejects_malformed_probability`
  - `tests/test_laya_mlx_decision_adapter.py::test_ordered_score_probabilities_map_back_to_declared_option_ids` → `dynamic-agent-adapters/tests/test_laya_mlx_decision_adapter.py::test_ordered_score_probabilities_map_back_to_declared_option_ids`
- `tests/test_litellm_decision_adapter.py` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py`:
  - `tests/test_litellm_decision_adapter.py::test_adapter_rejects_a_route_for_a_different_litellm_version` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_adapter_rejects_a_route_for_a_different_litellm_version`
  - `tests/test_litellm_decision_adapter.py::test_async_route_binds_direct_async_entrypoint` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_async_route_binds_direct_async_entrypoint`
  - `tests/test_litellm_decision_adapter.py::test_async_task_cancellation_propagates_without_retry` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_async_task_cancellation_propagates_without_retry`
  - `tests/test_litellm_decision_adapter.py::test_build_request_enforces_profile_host_and_system_one_maxima` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_build_request_enforces_profile_host_and_system_one_maxima`
  - `tests/test_litellm_decision_adapter.py::test_build_request_enforces_route_minimum_and_stricter_host_maximum` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_build_request_enforces_route_minimum_and_stricter_host_maximum`
  - `tests/test_litellm_decision_adapter.py::test_build_request_preserves_context_ids_order_and_labels` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_build_request_preserves_context_ids_order_and_labels`
  - `tests/test_litellm_decision_adapter.py::test_build_request_rejects_counter_errors_and_outbound_byte_overflow` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_build_request_rejects_counter_errors_and_outbound_byte_overflow`
  - `tests/test_litellm_decision_adapter.py::test_build_request_rejects_invalid_or_over_limit_token_counts` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_build_request_rejects_invalid_or_over_limit_token_counts`
  - `tests/test_litellm_decision_adapter.py::test_build_request_rejects_unsupported_mode_or_answer_type` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_build_request_rejects_unsupported_mode_or_answer_type`
  - `tests/test_litellm_decision_adapter.py::test_build_request_serializes_score_shapes_in_declared_order` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_build_request_serializes_score_shapes_in_declared_order`
  - `tests/test_litellm_decision_adapter.py::test_choice_answer_maps_declared_ids_and_preserves_request_order` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_choice_answer_maps_declared_ids_and_preserves_request_order`
  - `tests/test_litellm_decision_adapter.py::test_expired_deadline_fails_before_dispatch` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_expired_deadline_fails_before_dispatch`
  - `tests/test_litellm_decision_adapter.py::test_invalid_answer_ids_fail_closed` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_invalid_answer_ids_fail_closed`
  - `tests/test_litellm_decision_adapter.py::test_invalid_answer_type_and_undeclared_choice_fail_closed` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_invalid_answer_type_and_undeclared_choice_fail_closed`
  - `tests/test_litellm_decision_adapter.py::test_invalid_score_answer_probabilities_fail_closed` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_invalid_score_answer_probabilities_fail_closed`
  - `tests/test_litellm_decision_adapter.py::test_noul_answer_maps_yes_probability_and_complement_in_request_order` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_noul_answer_maps_yes_probability_and_complement_in_request_order`
  - `tests/test_litellm_decision_adapter.py::test_provider_error_is_redacted_without_cause_or_fallback` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_provider_error_is_redacted_without_cause_or_fallback`
  - `tests/test_litellm_decision_adapter.py::test_remaining_deadline_is_forwarded_as_litellm_timeout` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_remaining_deadline_is_forwarded_as_litellm_timeout`
  - `tests/test_litellm_decision_adapter.py::test_route_profile_rejects_identity_and_protocol_minimum_mismatches` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_route_profile_rejects_identity_and_protocol_minimum_mismatches`
  - `tests/test_litellm_decision_adapter.py::test_route_profile_rejects_invalid_admission_fields` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_route_profile_rejects_invalid_admission_fields`
  - `tests/test_litellm_decision_adapter.py::test_route_profile_rejects_missing_token_counter` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_route_profile_rejects_missing_token_counter`
  - `tests/test_litellm_decision_adapter.py::test_score_answer_maps_indexed_probabilities_to_option_order` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_score_answer_maps_indexed_probabilities_to_option_order`
  - `tests/test_litellm_decision_adapter.py::test_token_counter_receives_exact_model_state_and_question_payload` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_token_counter_receives_exact_model_state_and_question_payload`
  - `tests/test_litellm_decision_adapter.py::test_verified_route_binds_exact_profile_and_direct_sync_entrypoint` → `dynamic-agent-adapters/tests/test_litellm_decision_adapter.py::test_verified_route_binds_exact_profile_and_direct_sync_entrypoint`
- `tests/test_von_decision_adapter.py` → `dynamic-agent-adapters/tests/test_von_decision_adapter.py`:
  - `tests/test_von_decision_adapter.py::test_von_adapter_is_workflow_decision_only` → `dynamic-agent-adapters/tests/test_von_decision_adapter.py::test_von_adapter_is_workflow_decision_only`
  - `tests/test_von_decision_adapter.py::test_von_choice_maps_bounded_request_and_exact_choice` → `dynamic-agent-adapters/tests/test_von_decision_adapter.py::test_von_choice_maps_bounded_request_and_exact_choice`
  - `tests/test_von_decision_adapter.py::test_von_rejects_choice_that_disagrees_with_probabilities` → `dynamic-agent-adapters/tests/test_von_decision_adapter.py::test_von_rejects_choice_that_disagrees_with_probabilities`
  - `tests/test_von_decision_adapter.py::test_von_rejects_incomplete_or_invalid_probability_vectors` → `dynamic-agent-adapters/tests/test_von_decision_adapter.py::test_von_rejects_incomplete_or_invalid_probability_vectors`
  - `tests/test_von_decision_adapter.py::test_von_scores_are_returned_in_option_order_as_probabilities` → `dynamic-agent-adapters/tests/test_von_decision_adapter.py::test_von_scores_are_returned_in_option_order_as_probabilities`
- `tests/test_decision_adapter_imports.py` → `dynamic-agent-adapters/tests/test_decision_adapter_imports.py`:
  - `tests/test_decision_adapter_imports.py::test_importing_adapter_does_not_import_its_optional_runtime` → `dynamic-agent-adapters/tests/test_decision_adapter_imports.py::test_importing_adapter_does_not_import_its_optional_runtime`
- `tests/test_dms16_smoke_runner.py` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py`:
  - `tests/test_dms16_smoke_runner.py::test_cli_error_report_includes_the_underlying_exception` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py::test_cli_error_report_includes_the_underlying_exception`
  - `tests/test_dms16_smoke_runner.py::test_smoke_checks_materials_before_loading_and_invokes_once` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py::test_smoke_checks_materials_before_loading_and_invokes_once`
  - `tests/test_dms16_smoke_runner.py::test_smoke_does_not_load_when_material_verification_fails` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py::test_smoke_does_not_load_when_material_verification_fails`
  - `tests/test_dms16_smoke_runner.py::test_smoke_failure_receipt_keeps_exception_diagnostics` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py::test_smoke_failure_receipt_keeps_exception_diagnostics`
  - `tests/test_dms16_smoke_runner.py::test_smoke_refuses_to_reuse_a_receipt_path` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py::test_smoke_refuses_to_reuse_a_receipt_path`
  - `tests/test_dms16_smoke_runner.py::test_smoke_rejects_missing_or_wrong_approval_before_staging` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py::test_smoke_rejects_missing_or_wrong_approval_before_staging`
  - `tests/test_dms16_smoke_runner.py::test_smoke_scope_and_receipt_are_separate_for_retry_attempt` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py::test_smoke_scope_and_receipt_are_separate_for_retry_attempt`
  - `tests/test_dms16_smoke_runner.py::test_smoke_scope_binds_profile_materials_lock_and_code` → `dynamic-agent-adapters/tests/test_dms16_smoke_runner.py::test_smoke_scope_binds_profile_materials_lock_and_code`
- `tests/test_preflight_dms16.py` → `dynamic-agent-adapters/tests/test_preflight_dms16.py`:
  - `tests/test_preflight_dms16.py::test_file_receipt_blocks_missing_or_changed_material` → `dynamic-agent-adapters/tests/test_preflight_dms16.py::test_file_receipt_blocks_missing_or_changed_material`
  - `tests/test_preflight_dms16.py::test_file_receipt_verifies_sha256_and_git_blob_sha1` → `dynamic-agent-adapters/tests/test_preflight_dms16.py::test_file_receipt_verifies_sha256_and_git_blob_sha1`
  - `tests/test_preflight_dms16.py::test_git_blob_sha1_matches_git_object_format` → `dynamic-agent-adapters/tests/test_preflight_dms16.py::test_git_blob_sha1_matches_git_object_format`
  - `tests/test_preflight_dms16.py::test_profiles_pin_runtime_required_config_and_tokenizer_files` → `dynamic-agent-adapters/tests/test_preflight_dms16.py::test_profiles_pin_runtime_required_config_and_tokenizer_files`
  - `tests/test_preflight_dms16.py::test_von_profile_uses_its_pinned_compatible_runtime_lock` → `dynamic-agent-adapters/tests/test_preflight_dms16.py::test_von_profile_uses_its_pinned_compatible_runtime_lock`
- `tests/test_jevstyle_dms17_smoke_runner.py` → `dynamic-agent-adapters/tests/test_jevstyle_dms17_smoke_runner.py`:
  - `tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_does_not_load_when_exact_material_verification_fails` → `dynamic-agent-adapters/tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_does_not_load_when_exact_material_verification_fails`
  - `tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_rejects_scope_without_approval_receipt` → `dynamic-agent-adapters/tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_rejects_scope_without_approval_receipt`
  - `tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_requires_exact_run_authorization_before_loading` → `dynamic-agent-adapters/tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_requires_exact_run_authorization_before_loading`
  - `tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_scope_binds_exact_profiles_runtimes_and_runner_sources` → `dynamic-agent-adapters/tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_scope_binds_exact_profiles_runtimes_and_runner_sources`
  - `tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_verifies_materials_then_runs_one_adapter_decision` → `dynamic-agent-adapters/tests/test_jevstyle_dms17_smoke_runner.py::test_smoke_verifies_materials_then_runs_one_adapter_decision`

#### `dynamic-agent-examples`

- `tests/test_context_compression_dms13_runner.py` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py`:
  - `tests/test_context_compression_dms13_runner.py::test_dms13_judge_snapshot_must_match_pinned_file_digest` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_dms13_judge_snapshot_must_match_pinned_file_digest`
  - `tests/test_context_compression_dms13_runner.py::test_dms13_judge_uses_local_mlx_in_process` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_dms13_judge_uses_local_mlx_in_process`
  - `tests/test_context_compression_dms13_runner.py::test_manual_run_refuses_missing_approval_before_creating_model_cache` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_manual_run_refuses_missing_approval_before_creating_model_cache`
  - `tests/test_context_compression_dms13_runner.py::test_official_judge_prompt_uses_pinned_type_and_abstention_rules` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_official_judge_prompt_uses_pinned_type_and_abstention_rules`
  - `tests/test_context_compression_dms13_runner.py::test_progress_receipt_tracks_chunk_item_and_model_score_count` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_progress_receipt_tracks_chunk_item_and_model_score_count`
  - `tests/test_context_compression_dms13_runner.py::test_resume_rejects_corrupt_success_and_merge_refuses_partial_checkpoints` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_resume_rejects_corrupt_success_and_merge_refuses_partial_checkpoints`
  - `tests/test_context_compression_dms13_runner.py::test_resume_skips_atomic_successes_and_retries_interrupted_items` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_resume_skips_atomic_successes_and_retries_interrupted_items`
  - `tests/test_context_compression_dms13_runner.py::test_run_approval_must_bind_all_pinned_run_artifacts` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_run_approval_must_bind_all_pinned_run_artifacts`
  - `tests/test_context_compression_dms13_runner.py::test_run_preflight_binds_current_manifest_harness_and_artifacts` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_run_preflight_binds_current_manifest_harness_and_artifacts`
  - `tests/test_context_compression_dms13_runner.py::test_sha256_reads_snapshot_in_bounded_chunks` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_sha256_reads_snapshot_in_bounded_chunks`
  - `tests/test_context_compression_dms13_runner.py::test_von_turn_scorer_checks_the_packed_prompt_length` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_von_turn_scorer_checks_the_packed_prompt_length`
  - `tests/test_context_compression_dms13_runner.py::test_von_turn_scorer_rejects_input_over_candidate_limit_before_inference` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_von_turn_scorer_rejects_input_over_candidate_limit_before_inference`
  - `tests/test_context_compression_dms13_runner.py::test_von_turn_scorer_uses_only_turn_content_and_returns_keep_drop_margin` → `dynamic-agent-examples/tests/test_context_compression_dms13_runner.py::test_von_turn_scorer_uses_only_turn_content_and_returns_keep_drop_margin`
- `tests/test_decision_model_evaluation.py` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py`:
  - `tests/test_decision_model_evaluation.py::test_candidate_input_export_never_receives_or_contains_labels` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_candidate_input_export_never_receives_or_contains_labels`
  - `tests/test_decision_model_evaluation.py::test_evaluation_reports_decision_and_matched_token_retention_metrics` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_evaluation_reports_decision_and_matched_token_retention_metrics`
  - `tests/test_decision_model_evaluation.py::test_fixture_hash_verification_rejects_modified_inputs` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_fixture_hash_verification_rejects_modified_inputs`
  - `tests/test_decision_model_evaluation.py::test_frozen_fixture_digests_match_the_pre_registered_values` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_frozen_fixture_digests_match_the_pre_registered_values`
  - `tests/test_decision_model_evaluation.py::test_invalid_and_missing_predictions_count_as_incorrect` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_invalid_and_missing_predictions_count_as_incorrect`
  - `tests/test_decision_model_evaluation.py::test_preflight_binds_candidate_specific_runner_when_requested` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_preflight_binds_candidate_specific_runner_when_requested`
  - `tests/test_decision_model_evaluation.py::test_preflight_records_exact_runtime_and_blocks_unapproved_or_missing_runtime` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_preflight_records_exact_runtime_and_blocks_unapproved_or_missing_runtime`
  - `tests/test_decision_model_evaluation.py::test_probability_scores_report_brier_ece_and_calibration_gate` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_probability_scores_report_brier_ece_and_calibration_gate`
  - `tests/test_decision_model_evaluation.py::test_receipt_contains_aggregates_but_no_transcript_or_prediction_payload` → `dynamic-agent-examples/tests/test_decision_model_evaluation.py::test_receipt_contains_aggregates_but_no_transcript_or_prediction_payload`
- `tests/test_decision_transfer_evaluation.py` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py`:
  - `tests/test_decision_transfer_evaluation.py::test_calibration_uses_only_common_items_with_matching_probability_semantics` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_calibration_uses_only_common_items_with_matching_probability_semantics`
  - `tests/test_decision_transfer_evaluation.py::test_evaluation_receipt_is_aggregate_only` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_evaluation_receipt_is_aggregate_only`
  - `tests/test_decision_transfer_evaluation.py::test_matrix_scores_macro_accuracy_order_effect_and_paired_intervals` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_matrix_scores_macro_accuracy_order_effect_and_paired_intervals`
  - `tests/test_decision_transfer_evaluation.py::test_normalization_rejects_unknown_or_malformed_task_mappings` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_normalization_rejects_unknown_or_malformed_task_mappings`
  - `tests/test_decision_transfer_evaluation.py::test_normalization_separates_gold_labels_and_maps_all_task_types` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_normalization_separates_gold_labels_and_maps_all_task_types`
  - `tests/test_decision_transfer_evaluation.py::test_prediction_pairing_rejects_duplicate_ids` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_prediction_pairing_rejects_duplicate_ids`
  - `tests/test_decision_transfer_evaluation.py::test_prepare_excludes_manifest_categories_before_normalizing` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_prepare_excludes_manifest_categories_before_normalizing`
  - `tests/test_decision_transfer_evaluation.py::test_prepare_rejects_raw_split_that_differs_from_pinned_digest` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_prepare_rejects_raw_split_that_differs_from_pinned_digest`
  - `tests/test_decision_transfer_evaluation.py::test_prepare_verifies_both_source_hashes_and_writes_separate_labels` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_prepare_verifies_both_source_hashes_and_writes_separate_labels`
  - `tests/test_decision_transfer_evaluation.py::test_probability_result_with_non_argmax_choice_is_invalid` → `dynamic-agent-examples/tests/test_decision_transfer_evaluation.py::test_probability_result_with_non_argmax_choice_is_invalid`
- `tests/test_dms01_additions_runner.py` → `dynamic-agent-examples/tests/test_dms01_additions_runner.py`:
  - `tests/test_dms01_additions_runner.py::test_decision_question_uses_only_candidate_input` → `dynamic-agent-examples/tests/test_dms01_additions_runner.py::test_decision_question_uses_only_candidate_input`
  - `tests/test_dms01_additions_runner.py::test_gguf_rss_includes_scorer_child` → `dynamic-agent-examples/tests/test_dms01_additions_runner.py::test_gguf_rss_includes_scorer_child`
  - `tests/test_dms01_additions_runner.py::test_jevstyle_adapter_uses_upstream_question_and_answer_contract` → `dynamic-agent-examples/tests/test_dms01_additions_runner.py::test_jevstyle_adapter_uses_upstream_question_and_answer_contract`
  - `tests/test_dms01_additions_runner.py::test_prediction_maps_probabilities_without_reordering_ids` → `dynamic-agent-examples/tests/test_dms01_additions_runner.py::test_prediction_maps_probabilities_without_reordering_ids`
  - `tests/test_dms01_additions_runner.py::test_prediction_rejects_missing_probability_options` → `dynamic-agent-examples/tests/test_dms01_additions_runner.py::test_prediction_rejects_missing_probability_options`
  - `tests/test_dms01_additions_runner.py::test_retention_questions_bind_each_message_to_keep_drop` → `dynamic-agent-examples/tests/test_dms01_additions_runner.py::test_retention_questions_bind_each_message_to_keep_drop`
- `tests/test_dms14_transfer_runner.py` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py`:
  - `tests/test_dms14_transfer_runner.py::test_candidate_artifacts_are_checked_against_matrix_digests` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_candidate_artifacts_are_checked_against_matrix_digests`
  - `tests/test_dms14_transfer_runner.py::test_candidate_model_access_is_offline_and_uses_pinned_cache_root` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_candidate_model_access_is_offline_and_uses_pinned_cache_root`
  - `tests/test_dms14_transfer_runner.py::test_full_matrix_refuses_to_start_if_any_row_lacks_preflight` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_full_matrix_refuses_to_start_if_any_row_lacks_preflight`
  - `tests/test_dms14_transfer_runner.py::test_full_matrix_uses_one_approval_and_runs_each_row_without_prompting` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_full_matrix_uses_one_approval_and_runs_each_row_without_prompting`
  - `tests/test_dms14_transfer_runner.py::test_full_matrix_validates_every_row_command_before_starting_any` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_full_matrix_validates_every_row_command_before_starting_any`
  - `tests/test_dms14_transfer_runner.py::test_matrix_approval_covers_exact_matrix_and_corpus` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_matrix_approval_covers_exact_matrix_and_corpus`
  - `tests/test_dms14_transfer_runner.py::test_matrix_run_is_blocked_when_source_terms_are_unresolved` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_matrix_run_is_blocked_when_source_terms_are_unresolved`
  - `tests/test_dms14_transfer_runner.py::test_one_approval_receipt_authorizes_the_whole_matrix` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_one_approval_receipt_authorizes_the_whole_matrix`
  - `tests/test_dms14_transfer_runner.py::test_option_permutation_changes_order_only_and_keeps_item_inputs_intact` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_option_permutation_changes_order_only_and_keeps_item_inputs_intact`
  - `tests/test_dms14_transfer_runner.py::test_runner_records_predictions_for_both_orders_without_input_text` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_runner_records_predictions_for_both_orders_without_input_text`
  - `tests/test_dms14_transfer_runner.py::test_runner_redacts_backend_exceptions_and_keeps_going` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_runner_redacts_backend_exceptions_and_keeps_going`
  - `tests/test_dms14_transfer_runner.py::test_runner_rejects_choices_or_scores_outside_the_supplied_options` → `dynamic-agent-examples/tests/test_dms14_transfer_runner.py::test_runner_rejects_choices_or_scores_outside_the_supplied_options`
- `tests/test_dms20_batch_runner.py` → `dynamic-agent-examples/tests/test_dms20_batch_runner.py`:
  - `tests/test_dms20_batch_runner.py::test_pad_token_ids_keeps_prompts_aligned` → `dynamic-agent-examples/tests/test_dms20_batch_runner.py::test_pad_token_ids_keeps_prompts_aligned`
  - `tests/test_dms20_batch_runner.py::test_pad_token_ids_rejects_empty_batches_or_prompts` → `dynamic-agent-examples/tests/test_dms20_batch_runner.py::test_pad_token_ids_rejects_empty_batches_or_prompts`
- `tests/test_dms20_extension_runner.py` → `dynamic-agent-examples/tests/test_dms20_extension_runner.py`:
  - `tests/test_dms20_extension_runner.py::test_extension_approval_binds_exact_three_candidate_cohort` → `dynamic-agent-examples/tests/test_dms20_extension_runner.py::test_extension_approval_binds_exact_three_candidate_cohort`
  - `tests/test_dms20_extension_runner.py::test_merged_checkpoint_does_not_require_a_pinned_base_revision` → `dynamic-agent-examples/tests/test_dms20_extension_runner.py::test_merged_checkpoint_does_not_require_a_pinned_base_revision`
  - `tests/test_dms20_extension_runner.py::test_nimble_schema_uses_current_order_and_maps_labels` → `dynamic-agent-examples/tests/test_dms20_extension_runner.py::test_nimble_schema_uses_current_order_and_maps_labels`
  - `tests/test_dms20_extension_runner.py::test_predictions_redact_input_and_report_progress` → `dynamic-agent-examples/tests/test_dms20_extension_runner.py::test_predictions_redact_input_and_report_progress`
  - `tests/test_dms20_extension_runner.py::test_tev_prompt_preserves_option_ids_and_non_thinking_contract` → `dynamic-agent-examples/tests/test_dms20_extension_runner.py::test_tev_prompt_preserves_option_ids_and_non_thinking_contract`
  - `tests/test_dms20_extension_runner.py::test_tev_rejects_option_count_outside_published_contract` → `dynamic-agent-examples/tests/test_dms20_extension_runner.py::test_tev_rejects_option_count_outside_published_contract`
  - `tests/test_dms20_extension_runner.py::test_tev_text_only_loader_uses_tokenizer_without_image_processor` → `dynamic-agent-examples/tests/test_dms20_extension_runner.py::test_tev_text_only_loader_uses_tokenizer_without_image_processor`
- `tests/test_dms20_mlx_decision_runner.py` → `dynamic-agent-examples/tests/test_dms20_mlx_decision_runner.py`:
  - `tests/test_dms20_mlx_decision_runner.py::test_answer_requires_exact_finite_probability_distribution` → `dynamic-agent-examples/tests/test_dms20_mlx_decision_runner.py::test_answer_requires_exact_finite_probability_distribution`
  - `tests/test_dms20_mlx_decision_runner.py::test_choice_question_preserves_ids_descriptions_and_prompt` → `dynamic-agent-examples/tests/test_dms20_mlx_decision_runner.py::test_choice_question_preserves_ids_descriptions_and_prompt`
  - `tests/test_dms20_mlx_decision_runner.py::test_runner_marks_truncated_results_as_oversize_without_using_answer` → `dynamic-agent-examples/tests/test_dms20_mlx_decision_runner.py::test_runner_marks_truncated_results_as_oversize_without_using_answer`
- `tests/test_dms20_mlx_runner.py` → `dynamic-agent-examples/tests/test_dms20_mlx_runner.py`:
  - `tests/test_dms20_mlx_runner.py::test_choice_answer_accepts_optiq_probability_map` → `dynamic-agent-examples/tests/test_dms20_mlx_runner.py::test_choice_answer_accepts_optiq_probability_map`
  - `tests/test_dms20_mlx_runner.py::test_choice_answer_preserves_a_backend_selected_top_probability_tie` → `dynamic-agent-examples/tests/test_dms20_mlx_runner.py::test_choice_answer_preserves_a_backend_selected_top_probability_tie`
  - `tests/test_dms20_mlx_runner.py::test_choice_answer_requires_exact_option_probabilities` → `dynamic-agent-examples/tests/test_dms20_mlx_runner.py::test_choice_answer_requires_exact_option_probabilities`
  - `tests/test_dms20_mlx_runner.py::test_choice_answer_uses_highest_probability_when_backend_returns_distribution_only` → `dynamic-agent-examples/tests/test_dms20_mlx_runner.py::test_choice_answer_uses_highest_probability_when_backend_returns_distribution_only`
  - `tests/test_dms20_mlx_runner.py::test_choice_request_preserves_option_ids_order_and_descriptions` → `dynamic-agent-examples/tests/test_dms20_mlx_runner.py::test_choice_request_preserves_option_ids_order_and_descriptions`
  - `tests/test_dms20_mlx_runner.py::test_prediction_serialization_preserves_probability_option_order` → `dynamic-agent-examples/tests/test_dms20_mlx_runner.py::test_prediction_serialization_preserves_probability_option_order`
- `tests/test_dms20_nimble_mps_runner.py` → `dynamic-agent-examples/tests/test_dms20_nimble_mps_runner.py`:
  - `tests/test_dms20_nimble_mps_runner.py::test_optimized_dispatch_fails_closed_without_compiled_metal_kernels` → `dynamic-agent-examples/tests/test_dms20_nimble_mps_runner.py::test_optimized_dispatch_fails_closed_without_compiled_metal_kernels`
  - `tests/test_dms20_nimble_mps_runner.py::test_optimized_dispatch_routes_prefill_to_metal_recurrent_and_counts_calls` → `dynamic-agent-examples/tests/test_dms20_nimble_mps_runner.py::test_optimized_dispatch_routes_prefill_to_metal_recurrent_and_counts_calls`
  - `tests/test_dms20_nimble_mps_runner.py::test_optimized_matrix_requires_approval_for_exact_matrix_and_inputs` → `dynamic-agent-examples/tests/test_dms20_nimble_mps_runner.py::test_optimized_matrix_requires_approval_for_exact_matrix_and_inputs`
- `tests/test_dms20_optimization_runner.py` → `dynamic-agent-examples/tests/test_dms20_optimization_runner.py`:
  - `tests/test_dms20_optimization_runner.py::test_kev_mps_loader_selects_bf16_torch_backend` → `dynamic-agent-examples/tests/test_dms20_optimization_runner.py::test_kev_mps_loader_selects_bf16_torch_backend`
  - `tests/test_dms20_optimization_runner.py::test_smoke_gate_stops_when_any_choice_differs` → `dynamic-agent-examples/tests/test_dms20_optimization_runner.py::test_smoke_gate_stops_when_any_choice_differs`
- `tests/test_dms20_transfer_runner.py` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py`:
  - `tests/test_dms20_transfer_runner.py::test_artifact_verification_reads_selectively_downloaded_snapshot` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py::test_artifact_verification_reads_selectively_downloaded_snapshot`
  - `tests/test_dms20_transfer_runner.py::test_lev_choice_question_uses_the_pinned_source_public_type` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py::test_lev_choice_question_uses_the_pinned_source_public_type`
  - `tests/test_dms20_transfer_runner.py::test_matrix_approval_binds_all_four_dispositions_and_exact_runnable_cohort` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py::test_matrix_approval_binds_all_four_dispositions_and_exact_runnable_cohort`
  - `tests/test_dms20_transfer_runner.py::test_matrix_approval_rejects_deferred_lead_for_all_four_run_scope` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py::test_matrix_approval_rejects_deferred_lead_for_all_four_run_scope`
  - `tests/test_dms20_transfer_runner.py::test_matrix_approval_rejects_incomplete_or_extra_lead_set` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py::test_matrix_approval_rejects_incomplete_or_extra_lead_set`
  - `tests/test_dms20_transfer_runner.py::test_matrix_execution_runs_selected_rows_only_and_requires_full_preflight` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py::test_matrix_execution_runs_selected_rows_only_and_requires_full_preflight`
  - `tests/test_dms20_transfer_runner.py::test_matrix_rejects_changed_harness_digest` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py::test_matrix_rejects_changed_harness_digest`
  - `tests/test_dms20_transfer_runner.py::test_runner_reverses_option_order_and_redacts_inputs` → `dynamic-agent-examples/tests/test_dms20_transfer_runner.py::test_runner_reverses_option_order_and_redacts_inputs`
- `tests/test_dms20_von_rerun_runner.py` → `dynamic-agent-examples/tests/test_dms20_von_rerun_runner.py`:
  - `tests/test_dms20_von_rerun_runner.py::test_run_gate_rejects_unapproved_or_changed_scope` → `dynamic-agent-examples/tests/test_dms20_von_rerun_runner.py::test_run_gate_rejects_unapproved_or_changed_scope`
  - `tests/test_dms20_von_rerun_runner.py::test_run_gate_requires_completed_inference_preflight` → `dynamic-agent-examples/tests/test_dms20_von_rerun_runner.py::test_run_gate_requires_completed_inference_preflight`
  - `tests/test_dms20_von_rerun_runner.py::test_run_rows_covers_both_orders_and_redacts_input_text` → `dynamic-agent-examples/tests/test_dms20_von_rerun_runner.py::test_run_rows_covers_both_orders_and_redacts_input_text`
- `tests/test_jevstyle_dms12_runner.py` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py`:
  - `tests/test_jevstyle_dms12_runner.py::test_active_virtualenv_must_contain_the_running_interpreter` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_active_virtualenv_must_contain_the_running_interpreter`
  - `tests/test_jevstyle_dms12_runner.py::test_decision_request_uses_only_fixture_inputs` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_decision_request_uses_only_fixture_inputs`
  - `tests/test_jevstyle_dms12_runner.py::test_loader_pins_and_verifies_local_runtime_before_model_load` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_loader_pins_and_verifies_local_runtime_before_model_load`
  - `tests/test_jevstyle_dms12_runner.py::test_records_oversize_without_truncation` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_records_oversize_without_truncation`
  - `tests/test_jevstyle_dms12_runner.py::test_refuses_model_revision_mismatch` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_refuses_model_revision_mismatch`
  - `tests/test_jevstyle_dms12_runner.py::test_refuses_unapproved_preflight` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_refuses_unapproved_preflight`
  - `tests/test_jevstyle_dms12_runner.py::test_rejects_invalid_jevstyle_probabilities` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_rejects_invalid_jevstyle_probabilities`
  - `tests/test_jevstyle_dms12_runner.py::test_retention_questions_are_batched_and_keep_labels_out` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_retention_questions_are_batched_and_keep_labels_out`
  - `tests/test_jevstyle_dms12_runner.py::test_scores_batched_results_by_option_id_and_redacts_content` → `dynamic-agent-examples/tests/test_jevstyle_dms12_runner.py::test_scores_batched_results_by_option_id_and_redacts_content`
- `tests/test_julia1_dms01_runner.py` → `dynamic-agent-examples/tests/test_julia1_dms01_runner.py`:
  - `tests/test_julia1_dms01_runner.py::test_decision_request_contains_only_candidate_input` → `dynamic-agent-examples/tests/test_julia1_dms01_runner.py::test_decision_request_contains_only_candidate_input`
  - `tests/test_julia1_dms01_runner.py::test_retention_prediction_uses_julia_keep_probability` → `dynamic-agent-examples/tests/test_julia1_dms01_runner.py::test_retention_prediction_uses_julia_keep_probability`
- `tests/test_kev08_dms01_runner.py` → `dynamic-agent-examples/tests/test_kev08_dms01_runner.py`:
  - `tests/test_kev08_dms01_runner.py::test_decision_request_projects_only_frozen_candidate_input` → `dynamic-agent-examples/tests/test_kev08_dms01_runner.py::test_decision_request_projects_only_frozen_candidate_input`
  - `tests/test_kev08_dms01_runner.py::test_preflight_must_be_allowed_and_match_all_pinned_artifacts` → `dynamic-agent-examples/tests/test_kev08_dms01_runner.py::test_preflight_must_be_allowed_and_match_all_pinned_artifacts`
  - `tests/test_kev08_dms01_runner.py::test_retention_request_contains_stable_candidate_ids_and_no_labels` → `dynamic-agent-examples/tests/test_kev08_dms01_runner.py::test_retention_request_contains_stable_candidate_ids_and_no_labels`
  - `tests/test_kev08_dms01_runner.py::test_runner_is_bound_to_approved_kev08_pairing` → `dynamic-agent-examples/tests/test_kev08_dms01_runner.py::test_runner_is_bound_to_approved_kev08_pairing`
- `tests/test_kev_dms01_runner.py` → `dynamic-agent-examples/tests/test_kev_dms01_runner.py`:
  - `tests/test_kev_dms01_runner.py::test_decision_request_projects_only_frozen_candidate_input` → `dynamic-agent-examples/tests/test_kev_dms01_runner.py::test_decision_request_projects_only_frozen_candidate_input`
  - `tests/test_kev_dms01_runner.py::test_preflight_must_be_allowed_and_match_all_pinned_artifacts` → `dynamic-agent-examples/tests/test_kev_dms01_runner.py::test_preflight_must_be_allowed_and_match_all_pinned_artifacts`
  - `tests/test_kev_dms01_runner.py::test_retention_request_contains_stable_candidate_ids_and_no_labels` → `dynamic-agent-examples/tests/test_kev_dms01_runner.py::test_retention_request_contains_stable_candidate_ids_and_no_labels`
- `tests/test_laya_mlx_dms08_runner.py` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py`:
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_accepts_only_the_exact_clean_runtime_preflight` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_accepts_only_the_exact_clean_runtime_preflight`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_context_check_counts_question_prefix_and_full_state` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_context_check_counts_question_prefix_and_full_state`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_decision_output_uses_option_ids` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_decision_output_uses_option_ids`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_loader_pins_download_then_switches_offline` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_loader_pins_download_then_switches_offline`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_normalizes_only_four_decimal_rounding_drift` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_normalizes_only_four_decimal_rounding_drift`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_refuses_mismatched_model_and_source_pins` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_refuses_mismatched_model_and_source_pins`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_refuses_mismatched_model_revision` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_refuses_mismatched_model_revision`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_refuses_unapproved_or_blocked_preflight` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_refuses_unapproved_or_blocked_preflight`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_rejects_inputs_above_checkpoint_limit` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_rejects_inputs_above_checkpoint_limit`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_request_uses_only_fixture_inputs` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_request_uses_only_fixture_inputs`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_retention_uses_bounded_binary_questions` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_retention_uses_bounded_binary_questions`
  - `tests/test_laya_mlx_dms08_runner.py::test_laya_scores_map_by_option_id_and_redact_content` → `dynamic-agent-examples/tests/test_laya_mlx_dms08_runner.py::test_laya_scores_map_by_option_id_and_redact_content`
- `tests/test_litjev_dms06_runner.py` → `dynamic-agent-examples/tests/test_litjev_dms06_runner.py`:
  - `tests/test_litjev_dms06_runner.py::test_litjev_preflight_refuses_unapproved_candidate` → `dynamic-agent-examples/tests/test_litjev_dms06_runner.py::test_litjev_preflight_refuses_unapproved_candidate`
  - `tests/test_litjev_dms06_runner.py::test_litjev_request_keeps_gold_labels_out` → `dynamic-agent-examples/tests/test_litjev_dms06_runner.py::test_litjev_request_keeps_gold_labels_out`
  - `tests/test_litjev_dms06_runner.py::test_litjev_scoring_returns_redacted_probability_decisions` → `dynamic-agent-examples/tests/test_litjev_dms06_runner.py::test_litjev_scoring_returns_redacted_probability_decisions`
- `tests/test_poorjev_dms06_runner.py` → `dynamic-agent-examples/tests/test_poorjev_dms06_runner.py`:
  - `tests/test_poorjev_dms06_runner.py::test_build_request_uses_only_input_context_and_declared_options` → `dynamic-agent-examples/tests/test_poorjev_dms06_runner.py::test_build_request_uses_only_input_context_and_declared_options`
  - `tests/test_poorjev_dms06_runner.py::test_poorjev_preflight_requires_approval_and_exact_pins` → `dynamic-agent-examples/tests/test_poorjev_dms06_runner.py::test_poorjev_preflight_requires_approval_and_exact_pins`
  - `tests/test_poorjev_dms06_runner.py::test_poorjev_scoring_is_redacted_and_uses_input_only` → `dynamic-agent-examples/tests/test_poorjev_dms06_runner.py::test_poorjev_scoring_is_redacted_and_uses_input_only`
- `tests/test_von_dms06_runner.py` → `dynamic-agent-examples/tests/test_von_dms06_runner.py`:
  - `tests/test_von_dms06_runner.py::test_builds_von_questions_only_from_frozen_decision_input` → `dynamic-agent-examples/tests/test_von_dms06_runner.py::test_builds_von_questions_only_from_frozen_decision_input`
  - `tests/test_von_dms06_runner.py::test_von_preflight_requires_separate_candidate_approval_and_exact_pins` → `dynamic-agent-examples/tests/test_von_dms06_runner.py::test_von_preflight_requires_separate_candidate_approval_and_exact_pins`
  - `tests/test_von_dms06_runner.py::test_von_scoring_counts_failures_without_emitting_input_or_error_text` → `dynamic-agent-examples/tests/test_von_dms06_runner.py::test_von_scoring_counts_failures_without_emitting_input_or_error_text`
  - `tests/test_von_dms06_runner.py::test_von_scoring_emits_probabilities_and_token_counts_without_content` → `dynamic-agent-examples/tests/test_von_dms06_runner.py::test_von_scoring_emits_probabilities_and_token_counts_without_content`

### T007 path-filtered history receipt

- Source commit: `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23`.
- Filter tool: `git-filter-repo` `a40bce548d2c`.
- Command in a disposable clone of the DAR `develop` history:
  `git filter-repo --force --path src/dynamic_agent_runner/openai_compatible_external.py --path tests/test_openai_compatible_external.py --path specs/openai-compatible-external-adapter --path-rename src/dynamic_agent_runner/:src/dynamic_agent_adapters/`.
- Destination branch: `main`; no remote configured.
- Verification: `git log -- src/dynamic_agent_adapters/openai_compatible_external.py`
  retains commit `264ee4db33fb789706ed1c30d60ae62c0f6afef0`, author Bob
  Schumaker, date 2026-09-23, subject “Add OpenAI-compatible external adapter”;
  `git blame` lines 1–25 point to the same original commit. Filtered history for
  `specs/openai-compatible-external-adapter/spec.md` retains commit
  `b151dfd5035b1fda58f169b0ea3207074185ec41` and its original author/date.
- Exception: adapter-specific README usage was authored in the destination
  README/docs from the source's mixed DAR README section; source README history
  was not imported wholesale because it contains unrelated DAR documentation.

### Floorplan transfer provenance

- Filter tool: `git-filter-repo` `a40bce548d2c`; source baseline was the pinned
  DAR `develop` history at `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23`.
- Filter command: `git filter-repo --force --path src/dynamic_agent_runner/workflow_host/floorplan_mps_completion_probe.py --path scripts/run_floorplan_mps_completion_probe.py --path tests/test_floorplan_mps_completion_probe.py --path tests/test_floorplan_mps_completion_probe_script.py --path tests/test_floorplan_svg_fixture.py --path tests/test_qwen25_vl_3b_grpo_converter.py --path tests/fixtures/natural-language-workflow-authoring/floorplan-svg --path-rename src/dynamic_agent_runner/workflow_host/floorplan_mps_completion_probe.py:src/dynamic_agent_examples/floorplan/probe.py --path-rename tests/test_floorplan_mps_completion_probe.py:tests/test_floorplan_probe.py --path-rename tests/test_floorplan_mps_completion_probe_script.py:tests/test_floorplan_probe_script.py --path-rename tests/test_floorplan_svg_fixture.py:tests/test_floorplan_workflow.py --path-rename tests/fixtures/natural-language-workflow-authoring/floorplan-svg:examples/floorplan-svg`.
- Destination branch: `main`; no remote configured.
- Verification: `git log -- src/dynamic_agent_examples/floorplan/probe.py` retains the probe development history, including latest commit `40369fcbbf5f3273ebeaf8f03a29737f9feb1606` (Bob Schumaker, 2026-09-13, “fix(matrix): require floorplan multimodal capability”). `git blame` lines 1–20 attribute original implementation to `7efb42a3` and follow-up edits to `152a21e8`, with original authors/dates. Fixture history remains under `examples/floorplan-svg/`.
- Test-only exception: the private DAR helper uses were replaced with a small test-local composition of public `CapabilityCatalog`, provider, descriptor-validator, budget-validator, and model-runner types/constants. The missing-materials case now asserts the public `PolicyCompilationError` outcome; DAR keeps its separate private validation-order test.

### T008a decision-adapter history receipt

- Filter tool/version: `git-filter-repo` `a40bce548d2c`; source was the pinned
  DAR `develop` history. Destination branch is `main`, with no remote.
- Source paths were the six `workflow_host/{jevstyle,julia1,kev,laya_mlx,litellm,von}_decision_adapter.py` modules and their six matching `tests/test_*_decision_adapter.py` files. Each module was renamed into `src/dynamic_agent_adapters/decision_adapters/`; tests retained their relative test path.
- Filter also retained the previously transferred OpenAI adapter module/test/spec paths. The filtered repository was reconstructed from the same DAR history so both adapter slices share provenance without importing unrelated DAR files.
- The original shell command was not retained. The recorded source-path set,
  pinned tool commit, destination path mapping, and `git log`/`git blame`
  checks are the available reproducibility evidence; do not treat a
  reconstructed command as the exact historical invocation.
- Representative source history: Jev-Style `e36a278` (2026-10-04); Julia, Kev, Laya-MLX, and Von `f8add08` (2026-10-02); LiteLLM `23a143f` (2026-10-25). `git log` and `git blame` verified the destination paths retain original authors and dates.
- No path-history exception was needed for these six modules/tests. Their detailed source-to-destination pytest IDs remain in the T002 crosswalk above.

### T012a Fastmail report/spec/fixture history receipt

- Source commit: `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23`.
- Filter tool/version: `git-filter-repo` `a40bce548d2c`.
- Filtered paths: the Fastmail report module and its test, the
  `specs/fastmail-inbox-triage/` corpus, both deidentified Fastmail fixtures,
  and the synthetic support-matrix fixture. The report module was renamed to
  `src/dynamic_agent_examples/fastmail/report.py`.
- The original shell command was not retained. The source-path set and rename
  mapping above, pinned tool commit, destination ref, and the recorded
  `git log`/`git blame` evidence are available; no reconstructed command is
  claimed as the exact historical invocation.
- Destination ref: `dynamic-agent-examples` `history/fastmail`; no remote was
  configured.
- Verification: `git log` on the ref retains the report/parser test history,
  including original commit `3c0a9324296a8d5b57b410fbaff6cf89df51d471`
  (Bob Schumaker, 2026-09-05, “fix: normalize Fastmail triage projections”).
  `git blame` attributes the report module's initial lines to Bob Schumaker on
  2026-09-05. The filtered ref contains the spec and fixture histories too.

### T012c Fastmail runtime history receipt

- Source baseline: DAR `develop` at
  `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23`.
- Filter tool/version: `git-filter-repo` commit `a40bce548d2c`.
- Destination ref: examples `history/fastmail-runtime`.
- Preserved destination paths (verified with `git ls-tree`): Fastmail binding,
  model, live-probe, and support-probe modules;
  `test_fastmail_live_probe.py`, `test_fastmail_support_probe_script.py`,
  `test_fastmail_triage_model.py`; and `specs/fastmail-inbox-triage/**`.
- The original shell command and all source-side renamed path arguments were
  not retained. The source baseline, pinned tool commit, destination paths,
  ref, and representative `git log`/`git blame` are recorded; this is an
  explicit provenance exception, not an asserted reconstruction.
- Verification: `git log` on
  `src/dynamic_agent_examples/fastmail/binding.py` ends at `5bfe19a`; `git
  blame` attributes its opening lines to `d43784db` (2026-09-05). The mixed
  `test_dar_authoring_runner.py` cases and support-command script have no path
  history on this ref; their function-level destination history is the
  recorded exception. No remote is configured.

## Post-base-split clean-break work map

This work begins only after T013 records M4 base-split acceptance. Until then,
all DAR source copies remain available for rollback. T014–T017 track the
following canonicalization work; T018 verifies the completed clean break.

| Owner | Required post-base-split updates | Task / done condition |
| --- | --- | --- |
| DAR | Remove transferred implementations and task-specific dispatch; reconcile root exports, CLI commands, package/lock dependencies, CI, tests, authored/generated docs, fixture references, and inbound imports against the inventory. Keep generic runtime contracts, policy, and conformance tests. | T014; no sibling imports/dependencies or duplicate moved implementation remains in DAR, and each old public entry point follows its recorded versioned disposition. |
| `dynamic-agent-adapters` | Canonicalize exports and import paths; update supported DAR version range, dependency metadata and lockfile, wheel tests, CI matrix, README/Sphinx docs, adapter-owned specs, and release/migration notes. Remove checkout-specific assumptions and stale directions to DAR-owned paths. | T015; clean installed-wheel tests pass against supported released DAR versions using only public DAR imports. |
| `dynamic-agent-examples` | Canonicalize package imports and scripts; update declared DAR/optional-adapter ranges and lockfile, tests/fixtures, CI, README/Sphinx docs, workflow-owned specs, and links. Remove relative/sibling-source installation assumptions and stale directions to DAR-owned task code. | T016; clean declared-package install and offline workflow tests pass, with no examples implementation or dependency left in DAR. |
| All three | Reconcile package names, API and CLI migration policy, supported version ranges, changelogs/release notes, compatibility matrix, repository/spec indexes, canonical links, generated docs, and inventory status. | T017; searches find no stale imports, commands, source paths, dependency edges, or links; version and ownership statements agree. |
| All three | Run isolated lifecycle, compatibility, acceptance, dependency-direction, ownership, and provenance checks; update evidence. | T018; every FR-001–FR-006 acceptance criterion has a recorded command/result and no unresolved duplicate or broken entry point remains. |

Remote creation is required before the siblings count as official repositories
and before M4 base-split acceptance. Package publication remains a separate
authorization gate and is not required for local wheel-based staging checks.
