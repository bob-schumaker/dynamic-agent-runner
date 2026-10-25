# LiteLLM Decision Adapter Validation

## Commands

- Focused adapter and executor tests:

  ```sh
  PYTHONPATH=/tmp/litellm-1.106.3-validation poetry run pytest \
    tests/test_litellm_decision_adapter.py tests/test_executor.py -q
  ```

  Result: **288 passed**.
- Focused tests plus the unit-test network policy:

  ```sh
  PYTHONPATH=/tmp/litellm-1.106.3-validation poetry run pytest \
    tests/test_litellm_decision_adapter.py tests/test_executor.py \
    tests/test_unit_test_network_policy.py -q
  ```

  Result: **292 passed**.
- Full suite:

  ```sh
  PYTHONPATH=/tmp/litellm-1.106.3-validation poetry run pytest -q
  ```

  Result: **3150 passed, 6 failed, 4 skipped, 7 deselected**. The six
  failures are Transformers generation cases that import `torch`; PyTorch is
  not installed in this environment. The adapter and network-policy tests
  pass in this run.
- `poetry check --lock` — **passed**; the lock resolves LiteLLM `1.106.3`.
- `poetry run ruff check src tests` — **passed**.
- `git diff --check` — **passed**.
- `pre-commit run --files ...` on changed files — **Ruff, Ruff format,
  rumdl, and applicable hooks passed**.

The Poetry environment has LiteLLM `1.106.4`;
`/tmp/litellm-1.106.3-validation` supplied locked `1.106.3` for pytest.
`poetry check --lock` confirms the declared dependency state. Fake-callable
tests make no network calls.

## Acceptance Trace

### Request and Response Mapping

- Sync and async entrypoint binding, exact model, context, IDs, labels, and
  order: `test_verified_route_binds_exact_profile_and_direct_sync_entrypoint`,
  `test_async_route_binds_direct_async_entrypoint`, and
  `test_build_request_preserves_context_ids_order_and_labels`.
- Tokenizer binding and request limits:
  `test_token_counter_receives_exact_model_state_and_question_payload`,
  score-shape tests, and outbound limit tests.
- Choice, indexed score probabilities, and `noul` complement mapping:
  `test_choice_answer_maps_declared_ids_and_preserves_request_order`,
  `test_score_answer_maps_indexed_probabilities_to_option_order`, and
  `test_noul_answer_maps_yes_probability_and_complement_in_request_order`.
- Exact response IDs/types and malformed probabilities:
  `test_invalid_answer_ids_fail_closed`,
  `test_invalid_answer_type_and_undeclared_choice_fail_closed`, and
  `test_invalid_score_answer_probabilities_fail_closed`.

### Lifecycle and Compatibility

- Deadline forwarding and pre-dispatch expiry, async cancellation, and sync
  post-call checks: adapter lifecycle tests plus executor tests
  `test_decision_model_discards_sync_result_if_cancelled_during_call` and
  `test_decision_model_discards_sync_result_if_deadline_expires_during_call`.
- Redacted provider errors and no fallback:
  `test_provider_error_is_redacted_without_cause_or_fallback` asserts a fixed
  DAR error, no exposed cause/context, and one dispatch.
- Existing result validation and permitted uses: decision executor tests,
  including host result limits and binding/use checks.
- `poetry check --lock` passed. `compatibility.md` records D3-Lite and PPLX as
  candidates that remain unverified and unadmitted. No live provider call was
  run.

## Full-Suite Environment Failures

The six full-suite failures are:

- `test_mps_loader_targets_wrapped_model_device_for_generation`
- `test_loaded_backend_uses_deterministic_template_and_decodes_only_suffix`
- `test_loaded_backend_adds_json_prefix_filter_only_for_json_mode`
- `test_loaded_backend_generates_from_private_packed_inputs`
- `test_loaded_backend_reports_when_generation_reaches_its_token_ceiling`
- `test_loaded_backend_rejects_empty_generated_output`

Each fails at the Transformers test path because `torch` is unavailable. The
adapter-focused and network-policy suites passed independently.
