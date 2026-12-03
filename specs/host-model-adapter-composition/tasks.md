# Host Model Adapter Composition Tasks

Status: Core composition implemented and validated through T4. The generic
Fastmail successor passed host-runtime acceptance; T3.3 removed the legacy
Fastmail identity profile and adapter selection path. The prior v5 acceptance
is recorded under T010b4.

Implementation is test-first. Add focused fake-only tests, observe RED, then
implement and rerun them before continuing to the next task.

## T1 — Local-source lock format

- [x] T1.1 Add v3 parser vectors for local content-store sources, safe relative
  filenames, canonical bytes, and rejection of missing/extra fields and invalid
  store IDs. Confirm v1/v2 vectors remain unchanged.
- [x] T1.2 Add model-content-store and admission tests for verified content,
  store-ID mismatch, missing content, tampered content, and no transport
  fallback for local sources.
- [x] T1.3 Implement v3 source values and strict parsing in
  workflow_host/model_materials.py.
- [x] T1.4 Implement the host-owned content-addressed store and v3 local-source
  admission; keep physical paths out of lock values and exceptions.
  Construction and execution now share the DAR-owned
  `<host_state_root>/model-content-store` location through
  `host_model_content_store(...)`.

## T2 — Pattern request and resolver

- [x] T2.1 Add typed request tests for local paths and Hugging Face IDs,
  required source count/order, unknown patterns, malformed IDs, and bounded
  compatibility failures.
- [x] T2.2 Add fake source-resolution tests for the four initial patterns,
  source closure roles, immutable Hub revisions, newer model identities under
  the same pattern, and refusal to resolve an unlisted repository.
- [x] T2.3 Implement the DAR-owned pattern registry and request validation.
  Patterns, not callers, define source slots, roles, runner contracts, and
  execution descriptors.
- [x] T2.4 Implement deterministic local path enumeration and copy only
  pattern-selected verified files into the host content store.
- [x] T2.5 Implement Hub metadata resolution behind injected fakes, pin the
  resolved repository commit, and download/hash only pattern-selected files.
- [x] T2.6 Add optional filename selection for patterns that support choosing
  one Hub file from several repository alternatives. Test selected GGUF
  download, invalid/missing filenames, and unchanged ambiguous behavior when
  no selection is provided. The source reference now accepts a safe optional
  Hub filename, while each pattern must explicitly opt into selecting it. The
  llama.cpp GGUF pattern opts in and validates extension and repository
  membership; other patterns reject it. Fake-only composition tests pass and
  prove the resolver selects only the named file.

## T3 — Generic runtime selection

- [x] T3.1 Add failing tests for pattern-derived runner/profile selection with
  no model-ID, adapter-ID, or repository-ID allowlist.
  The new test first failed with ``runner_unavailable`` for a sealed generic
  causal pattern. The DAR Transformers runner registration now supports the
  three approved Transformers profile contracts, and one registration resolves
  all three with different logical model and repository identities.
- [x] T3.2 Add the standard causal-LM and causal-LM-plus-PEFT loader behavior
  using local-only loading and trust_remote_code=False; retain the existing
  bounded image-text and llama.cpp contracts. The generic Transformers worker
  selects AutoTokenizer/AutoModelForCausalLM and optional PeftModel from
  DAR-owned loader profiles, with local_files_only=True and
  trust_remote_code=False. Fake-loader and generation tests cover standalone
  and PEFT recipes; the image path remains covered. The focused runtime/host
  suite and full DAR suite pass; end-to-end package invocation is recorded in
  T4.2 below.
- [x] T3.3 Remove the Fastmail model-ID/adapter-ID selection branch only after
  its generic llama.cpp pattern passes installed-wheel invocation tests.
  Generic DAR recipe/profile derivation, host adapter construction, and
  matching/foreign-store package invocation pass source-tree integration tests
  with a fake llama.cpp backend. The same generic GGUF workflow package now
  passes `test_host_runs_generic_gguf_pattern_from_its_bound_content_store`
  against the installed DAR 0.1.21 validation wheel. The examples repository
  now contains the DAR-authoring-finalized v6 successor, which pins DAR 0.1.21
  and binds the generic llama.cpp capability; its package and offline
  acceptance tests pass. On 2026-11-30, the finalized v6 package completed a
  bounded read-only host-runtime invocation through an explicitly registered
  examples-owned semantic MCP binding; the redacted receipt was completed with
  only the `message` output field. After acceptance, removed DAR's Fastmail
  profile constructor, adapter-ID selection, dedicated model module, and
  `configure-fastmail-triage-llama-cpp` command. Accepted v4/v5 package bytes
  were unchanged. Focused source and installed-wheel checks are recorded in
  repository-split validation.
- [x] T3.4 Preserve exact receiver execution binding, fail-closed registry
  selection, generation limits, lifecycle, tracing, and normalized results.
  The installed DAR wheel passes focused execution-binding, runner, local-model
  runner, and profile tests (113 passed); the full source suite also passed
  3,256 tests.

## T4 — Integration and validation

- [x] T4.1 Bind requests to canonical model-material lock v3 at workflow
  construction; include the exact lock in the package before package identity
  is committed. The public ``write_model_composition_lock`` API resolves and
  writes the lock only before ``package-manifest.json`` exists. Tests verify
  its path-free canonical bytes, refusal after finalization and on symlinked
  lock targets, public exports, and inclusion of both lock file and digest in
  the finalized package identity. Python API docs describe the order.
- [x] T4.2 Prove local-source package execution succeeds only with the matching
  host store and fails as material_unavailable on another store, with no
  scanning, download, or source substitution. The preparation service now
  resolves local lock entries by exact store ID and digest, refuses fallback
  to Hub cache/download, and has matching/foreign-store tests. Missing
  host-bound material now raises the bounded `material_unavailable` reason,
  and the workflow runner preserves that classification. Configured
  Transformers preparation from the host root also passes with the matching
  local store. A full llama.cpp single-GGUF workflow package now registers and
  runs on its owning host using that exact stored path; the same package on a
  second host fails at invocation with `material_unavailable`. The foreign
  store remains empty and the backend is not invoked. Covered by
  `test_host_runs_generic_gguf_pattern_from_its_bound_content_store`.
- [x] T4.3 Run focused model/material/host tests, the full pytest suite, Ruff,
  affected docs checks, and the local DAR wheel matrix. On 2026-11-29 the
  focused composition/binding tests passed (32); the full source suite passed
  (3,260 passed, 4 skipped, 7 deselected); Ruff passed; and the Sphinx HTML
  build succeeded. Temporary DAR 0.2.1 and examples 0.1.0 wheels were installed
  into an isolated target and the complete Fastmail test set passed (27) from
  those wheel imports. This used `--no-deps` because examples metadata still
  caps DAR below 0.2.0; do not treat it as the declared-dependency install
  gate. No live Hub, model, Fastmail, or MCP calls ran.
- [x] T4.4 Update specs/repository-split/tasks.md and its validation receipt.
  The v6 successor is finalized and passes package and offline acceptance
  checks. Generic v6 host-runtime acceptance and legacy identity-branch removal
  are complete under T3.3; v5 host-runtime acceptance is recorded under
  T010b4. See specs/repository-split/validation.md.
