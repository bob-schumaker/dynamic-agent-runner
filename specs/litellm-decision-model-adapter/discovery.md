# LiteLLM Decision Model Adapter Discovery

## Request

Specify generic DAR decision-model support on top of LiteLLM, following the
discussion of D3-Lite and Perplexity's PPLX decision model.

## Repository Evidence

- `src/dynamic_agent_runner/decision_models.py` owns the request, profile,
  result, adapter, and validation contracts used by DAR decision workflows.
- Existing local model decision adapters implement that contract.
- `src/dynamic_agent_runner/litellm_client.py` adapts LiteLLM Chat Completions
  to DAR's ordinary text-generation path; it does not implement typed decisions.
- `specs/workflow-locked-inference-callback/spec.md` owns a separate sealed
  `model.generate.v1` inference callback and does not own workflow decision
  adapters.
- `pyproject.toml` constrains LiteLLM to `>=1.106.3,<1.107.0`; `poetry.lock`
  resolves `1.106.3`.
- The locked LiteLLM `1.106.3` SDK exposes synchronous `systemone` and
  asynchronous `asystemone`; both accept a configured model, `state`, named
  `questions`, and `timeout`.
- Its typed response uses an `answers` mapping keyed by question name.
  `noul` answers expose a `noul` float; choice answers expose `choice`,
  `confidence`, and label probabilities; score answers expose scalar `score`,
  `confidence`, `legend`, and per-level probabilities.
- The SDK's System One question types allow 1–255 choice labels and 1–10 score
  levels. `noul` accepts optional `true`/`false` criteria and instructions.
- LiteLLM `1.106.3`'s typed `ChoiceAnswer` and `ScoreAnswer` models coerce
  boolean probability values to floats during validation, so the adapter cannot
  recover the original JSON token type from `DecisionsResponse`.
- DAR's workflow executor validates the profile's token limit only when
  `request.input_tokens` is set, but workflow decision requests currently do
  not set it. The LiteLLM methods accept a `timeout`; DAR supplies a monotonic
  deadline and cancellation context and checks lifecycle before and after the
  adapter call.

## Boundary Decision

Treat this as one coherent provider integration at DAR's existing
`DecisionModelAdapter` boundary. Choice, score, and yes/no normalization,
provider selection, and model-specific compatibility remain within that
integration's configuration and validation. D3-Lite and PPLX are candidate
compatibility targets, not separate DAR adapter architectures.

## Assumptions and Open Items

- Use LiteLLM's direct Python decision API, with receiver-owned exact model and
  credential configuration; do not require a LiteLLM proxy.
- The existing `decision-model-support` specification remains authoritative for
  decision semantics. This addition does not amend the generic request/result
  contract.
- Compatibility with D3-Lite and PPLX requires provider/model route evidence.
  Live calls and credential setup are not authorized by this spec request.
- The exact System One answer mapping, receiver-bound token-counting method,
  profile-specific request limits, and deadline-to-timeout behavior were
  approved at the spec gate and are recorded in
  [`decision-log.md`](decision-log.md).
- LiteLLM's current provider matrix lists Perplexity's
  `perplexity/pplx-decider-v1-27b`; no D3-Lite route is listed. This does not
  establish compatibility with the locked SDK version or either configured
  route. Exact route evidence remains a separate profile-admission gate.
- The user requested a spec only. Implementation planning, task slicing, and
  live compatibility checks remain separate follow-up work.
