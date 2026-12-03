<!-- rumdl-disable MD013 -->

# Sibling Repository Split Decision Log

## Decisions

- 2026-11-30 — Set the runner source release to 0.3.0 and require
  `dynamic-agent-runner>=0.3.0,<0.4.0` from both sibling packages. The latest
  runner package metadata in the checked release history is 0.2.1; the host
  contracts required by the adapter and examples siblings were added later,
  and T014 removes adapter-owned public imports from DAR. A 0.3.0 minor
  boundary therefore carries the clean-break API move and the complete current
  contract surface. Keep adapter and examples package versions at 0.1.0 until
  their first release; examples' optional adapter extra remains
  `>=0.1.0,<0.2.0`. The immutable v4 package remains pinned to 0.2.1, which is
  below and compatible with 0.3.0. The previously selected adapter minimum of
  0.1.29 is superseded because checked tags through 0.1.29 lack the complete
  contract surface. A temporary 0.3.0 wheel built from current source passed
  the full adapter and examples suites; publication and declared-index lock
  verification remain deferred to T005b-index. No package was published.
  Source: T017 tag/API audit, the accepted 0.2.1 v4 package descriptor, current
  runner API history, and installed local-wheel test results in `validation.md`.
- 2026-11-30 — Keep the Agent Engineering plugin's released DAR selector at
  0.1.21 while the runner 0.3.0 source candidate remains unpublished. The
  plugin is separately versioned (0.1.5); its current release payload and
  generated tree must continue to validate against the released 0.1.21 wheel.
  Updating that plugin payload is a separate plugin release action. The
  release-contract unit tests now use explicit 0.1.21 project metadata instead
  of assuming the unreleased runner source version is already the plugin's
  release. Source: current runtime release descriptor, plugin manifest, and
  T018 release-contract checks.
- 2026-11-29 — Approve a construction request consisting of a DAR-owned
  pattern and ordered typed sources (`local_path` or Hugging Face repository
  ID). Patterns define source positions and roles. DAR enumerates only
  explicitly supplied local files/directories in deterministic relative-path
  order and rejects symlinks, special files, missing paths, and unreadable
  entries. The user selected a host-bound immutable content store for local
  material; package locks contain no source paths. Hub references remain
  portable and are pinned at construction — source: user approval of the
  composition contract.
- 2026-11-23 — User approved the revised repository split spec and authorized
  proceeding to planning — prompted by the explicit approval gate for the
  revised guided-mode spec — source: user message, “approve and proceed”.
- 2026-11-23 — Pin the current source baseline to
  `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23`; do not include the pre-existing
  working-tree `poetry.lock` edits — required for reproducible migration
  comparison — source: `git rev-parse HEAD` and current `git status`.
- 2026-11-23 — Select `OpenAICompatibleExternalAdapter` as the first candidate
  for adapter extraction through the released `DARExternalAdapterProtocol`
  BYOM seam — it is a reusable provider adapter with deterministic fake
  transports and no dependency on the future model-execution plugin ABI —
  source: `specs/openai-compatible-external-adapter/` and public exports in
  `src/dynamic_agent_runner/__init__.py`.
- 2026-11-23 — Propose versioned moves for adapter-owned DAR root
  exports rather than a DAR shim importing the adapter sibling — a shim would
  violate the required dependency direction — pending T003 owner confirmation
  of the exact repository release policy.
- 2026-11-26 — Require every approved `ADAPTERS` inventory row to move before
  the adapter migration is complete; rows needing new DAR contracts wait in
  DAR until those contracts are approved and released. Require each adapter's
  fake-backed installed-wheel check to fail before transfer and pass before
  source removal — this makes the accepted ownership split and staged-removal
  gate explicit — source: reviewed plan and task list in this directory.
- 2026-11-26 — User approved `plan.md`; task-list approval was recorded
  separately — source: user message, “plan approved”.
- 2026-11-26 — User approved `tasks.md`, authorizing work to begin at T001 —
  source: user message, “tasks approved”, in response to the explicit task
  approval gate.
- 2026-11-26 — T001 baseline rerun after the user updated the Poetry
  environment: the two focused suites passed (162 and 97 cases); the full suite
  had 3164 passed, one stale Agent Engineering classification-manifest
  failure, one skipped, and seven deselected; Ruff passed. T002 ownership,
  test, and API inventory is recorded in `migration-inventory.md` — source:
  exact refreshed command output and repository inventory.
- 2026-11-26 — User directed the split and authorized local staging checkouts
  without remotes. T003 records the accepted baseline/inventory, local paths,
  and versioned API moves; both staging checkouts were initialized on `main`
  without remotes. On 2026-11-27, the user clarified that these do not count as
  the official sibling repositories until remote repositories are established.
  The user later clarified Git builds have no OCI Build guidance. Publication remains separate — source: user
  messages and local Git state.
- 2026-11-27 — User specified that final packaging follows development. Local
  wheels remain permitted for intermediate installed-wheel checks; T019/M7 now
  builds final distributions after T018/M6 acceptance and after development
  changes stop. Publication remains separate — source: user message.
- 2026-11-27 — User directed using local sibling wheels for all work until
  feature completion. T005b-local records full installed-wheel suites for both
  siblings; T005b-index is a post-feature/final-package check and does not block
  development or local acceptance — source: user message and test output.
- 2026-11-26 — Split M1 scaffold execution into T005a (adapters) and T005b
  (examples) after the adapter package was not yet available from configured
  indexes (both lookups returned authorization errors). Adapter extraction may
  proceed additively after T005a; DAR source removal still waits for both
  destinations' acceptance gates — source: observed Poetry resolution failure
  in examples and staged-removal invariant.
- 2026-11-26 — T004 passed 10 focused checker tests. T005a passed install,
  build, 11 tests, Ruff, docs, and scaffold checks. T006 RED failed before
  transfer with two missing-module errors; T007 transferred the OpenAI-compatible
  adapter and its spec with filtered history. The built adapter wheel was
  installed beside DAR 0.1.28; 15 focused and 26 total adapter tests passed,
  and Ruff, docs, scaffold, metadata, log, and blame checks passed — source:
  exact local command output recorded in `validation.md`.
- 2026-11-26 — T008a moved the Jev-Style, Julia 1, Kev, Laya-MLX, LiteLLM,
  and Von decision adapters additively. Six RED import failures preceded the
  source transfer; 110 focused tests passed after transfer, and the adapter
  wheel/full suite now pass 136 tests. The DAR 0.1.28 public decision contracts
  were sufficient; no new DAR contract was added for these adapters — source:
  installed-wheel tests and filtered history checks in `validation.md`.
- 2026-11-26 — T010a observed RED before floorplan implementation transfer,
  then the examples-owned probe, workflow assets, and tests passed 23 focused
  cases with one host sandbox skip using the DAR environment. `git log` and
  `git blame` show path-filtered floorplan provenance in the examples repo.
  Examples Poetry installation remains blocked by authorization errors on the
  optional adapters package lookup; T011's isolated lifecycle acceptance stays
  open — source: focused pytest, Ruff, Sphinx, and provenance commands.
- 2026-11-26 — T003 contract analysis found Fastmail needs a host semantic MCP
  binding and host model-adapter composition seam; floorplan only needs its
  tests moved off private helpers. Draft feature specs are recorded under
  `specs/host-semantic-mcp-bindings/` and
  `specs/host-model-adapter-composition/`. Fastmail source removal waits for
  those contracts to be approved and released. The accepted v4 package bytes
  remain unavailable and must not be reconstructed from its digest — source:
  migration inventory and contract review.

## Rejected Options

- Make DAR import the adapters package to preserve old root imports — violates
  the spec's no-reverse-dependency invariant.
- Require the future model-execution plugin ABI for the direct BYOM candidate —
  the selected released external-adapter contract already provides the proposed
  integration seam; the installed-wheel invocation test remains a hard gate.

## Drift Events

- None.

## Gate History

- Discovery gate: approved — `discovery.md` records the user-confirmed two-repo
  manifest and shared repository-structure/build-support decision.
- Spec gate: approved — user said “approve and proceed” on 2026-11-23.
- Plan gate: approved — user approval recorded 2026-11-26.
- Task gate: approved — user approval recorded 2026-11-26; T001–T004 are
  complete; T005 scaffold acceptance is in progress.
- Validation gate: partial — T004/T005a/T006/T007 verified; T005b and the
  remaining migration gates are open.
- 2026-11-26 — T008b1 extracted the Apple Foundation Models and llama.cpp
  external wrappers into `dynamic_agent_adapters.native_external`. Four
  fake-only destination tests pass from the built and installed adapter wheel
  beside the released DAR dependency. MLX wrapper extraction is deferred to a
  new draft contract because platform, health, and codec compatibility checks
  currently depend on DAR-private helpers; source wrappers remain until T014.
  Mixed-file provenance is retained through function-level `git log -L`, not a
  false claim of dedicated path history — source: `validation.md` and
  `mlx-external-adapter-inspection/spec.md`.
- 2026-11-27 — User directed that an official split include a tracked clean
  break after the base split, covering DAR updates and both sibling-repository
  rewrites. FR-006 defines the stage boundary and acceptance criteria; M4 is
  now the non-destructive base-split gate, M5 tracks DAR/adapters/examples
  canonicalization, and M6 performs final verification. T013 is the M4 gate;
  T014–T017 are post-gate changes; T018 is final verification. No clean-break
  implementation is authorized to begin before T013 passes. On 2026-11-27, the
  user clarified local sibling directories are staging only until remotes and
  OCI Build configuration are established; T005d is therefore a prerequisite
  for M4. Package publication remains separate — source: user direction, “all
  work necessary to make it a clean break should be tracked in the spec for
  after the base split,” and subsequent staging clarification.
- 2026-11-27 — T009 compatibility work narrowed the adapter package's DAR
  floor from `>=0.1.21` to `>=0.1.28`: the DAR `0.1.21` source tag does not
  contain `external_adapter.py`, while the released DAR 0.1.28 wheel used by
  the installed-wheel tests does. The adapter CI now names DAR 0.1.28 in its
  Python matrix and asserts the resolved distribution version. The lower
  compatibility bound must not claim an unverified contract — source: tag
  inspection, the locked adapter distribution, and the T006/T008 installed-wheel
  receipts.
- 2026-11-27 — T008c moved the Qwen3 MLX codec/backend and manual compatibility
  runner using the released DAR 0.1.28 public MLX adapter contract; no new DAR
  contract was required. Fake-only installed-wheel coverage passes on Python
  3.13/3.14, while live MLX qualification remains opt-in. Filtered module and
  spec history is preserved on the adapters sibling's `history/qwen3` ref.
  The native MLX external wrapper remains gated by
  `specs/mlx-external-adapter-inspection/spec.md` — source: `validation.md` and
  the adapter feature `history.md`.
- 2026-11-27 — T009 added an adapter migration guide for the versioned imports
  and DAR release boundary. The declared Python 3.13/3.14 × DAR 0.1.28 matrix
  and full adapter lifecycle checks pass; T009 remains sequenced behind the
  still-open T008b2 contract/extraction — source: `validation.md` and adapter
  `MIGRATION.md`.
- 2026-11-27 — Source tracing made the three draft DAR contract specs concrete
  without implementing public API changes. MLX's existing extracted wrapper
  reads private adapter state, so its proposal is immutable description plus
  redacted native health. `LocalModelRunnerCatalog` already accepts host
  factories, while profile create/load still fixes adapter IDs, so the model
  proposal treats registration metadata as DAR-internal and lets the client
  name a general model composition pattern (such as base plus LoRA) and supply
  local paths or Hugging Face repository IDs. DAR chooses the loader/runner and
  resolves source revisions and integrity digests internally; it does not use
  them as a global model allowlist or require a separate registration/approval
  step for each recognized model. The client must identify every Hub
  repository; metadata may infer component roles and validate listed sources,
  but cannot authorize fetching an unlisted repository. At the time of this
  entry, the source-resolution boundary remained open; it was subsequently
  resolved by the user below. Generic MCP bindings already enforce reviewed
  read-only dispatch, while Fastmail semantics are selected by profile adapter
  ID, so the MCP proposal keys bounded transforms to the reviewed binding/tool
  identity. All three specs remain draft pending API design review — source:
  each feature spec's updated trace notes, `mlx_models.py`,
  `workflow_host/profiles.py`, `workflow_host/local_model_runners.py`,
  `workflow_host/mcp_tools.py`, and `workflow_host/runner.py`.
  Generic MCP bindings already enforce reviewed read-only dispatch, while
  Fastmail semantics are selected by profile adapter ID, so the MCP proposal
  keys bounded transforms to the reviewed binding/tool identity. All three
  specs remain draft pending API design review — source: each feature spec's
  updated trace notes, `mlx_models.py`, `workflow_host/profiles.py`,
  `workflow_host/local_model_runners.py`, `workflow_host/mcp_tools.py`, and
  `workflow_host/runner.py`.
- 2026-11-28 — Expanded the host semantic MCP proposal into an immutable host
  registration shape, schema-validation and bounded-JSON responsibilities, and
  a test-first implementation plan. The proposed JSON bounds are 1 MiB, depth
  32, and 100,000 nodes; public API and limit approval remain open. Fastmail
  extraction remains gated on contract approval and local-wheel acceptance —
  source: `specs/host-semantic-mcp-bindings/{spec,plan,tasks}.md` and the
  existing MCP source trace.
- 2026-11-28 — User approved implementation of the semantic MCP host
  registration, callback schemas, and bounded JSON values. A registration
  applies only to a matching declared workflow tool ID and exact reviewed
  remote name; unrelated registrations are dormant and ordinary tools preserve
  pass-through. The exact receiver policy and read-only surface remain runtime
  gates. This approves the semantic MCP slice only; local-model source
  portability remains open — source: user approval and the approved feature
  spec.
- 2026-11-28 — Implemented the approved semantic MCP host API in DAR. Host
  callbacks now bind to declared tool IDs and reviewed read-only remote names;
  DAR validates schemas, bounded JSON, current surface/binding identity, and
  shared invocation counts. Registered semantic behavior follows the generic
  host-binding path under non-Fastmail model profiles; the legacy Fastmail
  adapter-ID fallback remains until M2.4b/T012c acceptance. Focused
  MCP/runner/host tests pass; Fastmail acceptance remains under T010b3 after
  model contract completion. The full suite has one
  unrelated stale Agent Engineering classification-manifest failure — source:
  `specs/host-semantic-mcp-bindings/tasks.md` and the full pytest output.
- 2026-11-27 — Recovered the accepted Fastmail v4 package from the host DAR
  authoring staging directory and copied its five files byte-for-byte to the
  examples checkout. The manifest, four payload hashes and byte counts, and
  recomputed DAR content digest match the accepted receipt. The package was
  generated by the authoring host and has no repository path history to filter;
  retain manifest/receipt provenance instead of inventing Git history. Its
  `required_version: 0.2.1` remains unchanged pending local runtime
  compatibility verification. Package transfer is complete; workflow
  extraction and acceptance remain gated on the approved DAR contracts —
  source: `validation.md` and
  `../../dynamic-agent-examples/specs/fastmail-inbox-triage/validation.md`.
- 2026-11-27 — The user approved resolving model-pattern sources at workflow
  construction, before package identity is committed. DAR resolves the
  client's pattern and explicitly listed sources into the existing immutable
  model-material lock; changing the selected model creates a new package
  revision, while new model identities within a supported pattern do not need
  DAR source changes. Per-run resolution is rejected. The source-request
  schema, pattern/runtime/task matrix, and local-path portability remain open;
  no public API has been implemented. The `workflow-model-materials` and
  `local-model-runner-interface` specs now have proposed test-first extension
  slices — source: `host-model-adapter-composition/spec.md`,
  `workflow-model-materials/tasks.md`, and
  `local-model-runner-interface/tasks.md`.
- 2026-11-29 — The user selected host-bound storage for explicit local model
  material: DAR resolves and hashes caller-supplied files at construction,
  stores their immutable closure in a DAR-owned content-addressed store, and
  requires that host store at execution. A workflow with local material is not
  portable to another host; missing stored material fails without scanning,
  fetching, or substitution. The proposed client request remains `pattern`
  plus ordered typed sources, with deterministic directory enumeration and
  symlink/special-file rejection. The user approved that request and
  enumeration proposal on 2026-11-29; the model-composition contract is
  approved for implementation — source: user decision and
  `host-model-adapter-composition/spec.md`.
- 2026-11-28 — User approved the MLX metadata and health helper proposal.
  DAR now exports immutable `MLXExternalAdapterMetadata` plus
  `describe_mlx_external_adapter` and `probe_mlx_external_adapter`; the adapter
  sibling's sync/async wrappers consume those helpers without private state.
  Local DAR/adapter validation wheels passed the full adapter suite (191 tests),
  and the focused semantic MCP/runner/host suite passed from the local DAR wheel
  (124 tests). The local DAR wheel is source version 0.1.21 and does not prove
  compatibility with released 0.1.28. The user selected `>=0.1.29,<0.2.0`
  for the adapter minimum. T009 remains open for a clean matrix install once a
  versioned 0.1.29 artifact and updated lock are available; final package builds remain T019 —
  source: MLX contract spec, adapter test output, and `validation.md`.
