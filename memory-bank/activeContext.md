<!-- markdownlint-disable MD013 -->
# Active Context

## Current Focus

- The approved `host-model-adapter-composition` feature is in progress. Its
  client contract is to select a supported composition pattern and provide
  local paths or Hugging Face repository IDs. DAR resolves sources and chooses
  its pattern-specific loader; model IDs and revisions are material identity,
  not global registration gates. Workflow construction resolves and seals the
  selected material lock. Explicit local files are stored in a DAR-owned,
  host-bound content-addressed store; execution requires that same host.
- The initial catalog covers standard Transformers causal LM, Transformers
  causal LM with PEFT, single-image PEFT, and one-GGUF llama.cpp patterns. The
  catalog does not promise universal architecture, quantization, task, or
  custom-code support. See
  [`host-model-adapter-composition/spec.md`](../specs/host-model-adapter-composition/spec.md)
  and its plan/tasks for the authoritative contract and implementation state.
- Fastmail successor package `fastmail-inbox-triage-qwen-v5` has passed the
  installed-wheel host-runtime acceptance: one bounded, read-only
  `search_email` call classified five matched messages as `needs_reply`, with
  no truncation or warnings. The accepted v4 package remains unchanged. T3.3
  remains open to remove the Fastmail model-ID/adapter-ID selection branch now
  that this acceptance gate has passed; see the spec task records for evidence.
- The official repository split is staged locally. The DAR clean break and
  final release are not complete. The current gates and exact acceptance
  evidence are in [`repository-split/tasks.md`](../specs/repository-split/tasks.md);
  do not infer completion from the sibling checkouts or their local wheels.
- For session-specific branch, validation, and commit-boundary details, use
  the repository task artifacts and Git history rather than copying them into
  this durable context summary.

## Stable Constraints

- DAR owns generic workflow execution, material resolution and integrity,
  capability admission, lifecycle, limits, tracing, and normalized results.
- Model-specific adapters and task-specific workflows belong in the sibling
  repositories after their split gates are accepted.
- Unit tests use fakes; do not make live model, Hub, Fastmail, Marimo, or
  external-tool calls from ordinary tests.
- The project-local `AGENTS.local.md` routes memory-bank requests here; use
  Obsidian only when explicitly requested.
