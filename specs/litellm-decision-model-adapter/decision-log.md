# LiteLLM Decision Model Adapter Decision Log

## 2026-10-24: Approved System One translation and enforcement

The user approved using the current feature spec and bundled SDD mechanics as
the governing control, and approved these spec decisions:

- Use the direct `litellm.systemone` / `litellm.asystemone` SDK entrypoints with
  receiver-owned exact model identity and credentials.
- Preserve arbitrary JSON context by placing it under System One `state` key
  `context`; key questions by their stable DAR IDs.
- Map choice from the exact declared `choice` ID. Map non-yes/no score
  probabilities by ordered string indices. Use `noul` only for score requests
  with exact IDs `yes` and `no`, then map its true probability and complement
  back in declared option order.
- Enforce outbound byte and exact-profile token limits before dispatch, fail
  closed when the receiver-bound tokenizer is unavailable or fails, and apply
  System One maximum question/choice/score counts plus receiver-bound,
  route-specific shape limits, including minimum option counts not represented
  in `DecisionModelProfile`.
- Pass remaining monotonic deadline as LiteLLM `timeout`; retain executor
  cancellation checks and propagate asynchronous cancellation.
- Validate the LiteLLM `answers` mapping by exact question IDs and cardinality.
  Duplicate raw JSON object-member detection is not promised because the SDK
  exposes a parsed mapping rather than the original member stream.
- Validate probabilities at the typed SDK boundary. LiteLLM `1.106.3` coerces
  wire booleans to floats, so raw JSON type validation and distinguishing a
  coerced boolean from a numeric float are outside this adapter's contract.

This approval advanced the spec gate only. On 2026-10-25, the user authorized
drafting the implementation plan and tasks, then approved the plan after
Council and Ponytail reviewed the task list on 2026-10-25 and found it ready for
the guided Task Gate. The user approved the tasks at that gate on 2026-10-25;
they are ready to execute under the stated dependencies and TDD checkpoints.
Live provider compatibility remains separate credentialed work.
