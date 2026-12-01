<!-- rumdl-disable MD013 -->

# Sibling Repository Split Tasks

Status: Approved; post-base-split clean-break scope added by user direction on
2026-11-27; local sibling wheels are the dependency source until feature work
is complete, with final packaging afterward.

## Prerequisites

- Spec: `spec.md` — approved by the user on 2026-11-23.
- Plan: `plan.md` — approved by the user on 2026-11-26; task-list approval is
  separately approved by the user on 2026-11-26.
- Data model: none.
- Contracts: use released DAR contracts where available. The MLX inspection and
  Fastmail workflow-host contracts must be approved and implemented in DAR,
  then verified through local DAR wheels before base-split acceptance. Their
  final DAR package build follows feature completion under T019.
- Implementation discipline: write/update focused tests first, observe the
  expected failure, then implement and rerun tests.

## Cited Inputs

- `specs/repository-split/discovery.md` — confirmed two-repository manifest.
- `specs/openai-compatible-external-adapter/` — candidate adapter behavior,
  accepted fake-transport coverage, and current public export inventory.
- `specs/external-model-adapter-protocol/` — DAR public adapter boundary.
- `specs/model-execution-plugin-interface/` — future runner plugin boundary to
  reconcile against each inventoried candidate.
- `specs/fastmail-inbox-triage/validation.md` — accepted redacted v4 receipt and
  offline test evidence; live checks require separate authorization.
- `specs/multimodal-model-runner-protocol/validation.md` — accepted floorplan
  baseline command and 160-test result.
- `pyproject.toml`, `docs/Makefile`, `.mise.toml`, CI workflows — repository
  scaffold and build-support source of truth; inspect at bootstrap.
- `HEAD` commit `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23` — pinned starting
  source; current working-tree `poetry.lock` edits are not included.

## Task List

### M0 — Freeze baseline and inventory

- [x] T001 [tests, baseline] Run and record the pinned-source offline comparison
  commands before changing ownership.
  - Owner: migration owner.
  - Spec: FR-002, FR-005.
  - Plan: M0; Verification Strategy.
  - Files/components: pinned DAR worktree at
    `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23`; create/update
    `specs/repository-split/migration-inventory.md`.
  - Depends on: none.
  - Validation:
    `poetry run pytest tests/test_transformers_peft_model.py tests/test_qwen25_vl_3b_grpo_converter.py tests/test_dar_authoring_runner.py tests/test_local_model_runners.py -q`;
    `poetry run pytest tests/test_fastmail_triage_model.py tests/test_fastmail_triage_report.py tests/test_fastmail_live_probe.py tests/test_fastmail_support_probe_script.py tests/test_dar_authoring_runner.py tests/test_dar_authoring_mcp_tools.py -q`;
    `poetry run pytest -q`; `poetry run ruff check src tests`.
  - Evidence: exact output, environment/tool versions, test counts, and
    accepted evidence references recorded before extraction. Do not run live
    Fastmail or model checks.

- [x] T002 [discovery] Classify every affected file and public entry point.
  - Owner: migration owner.
  - Spec: FR-002, FR-005.
  - Plan: M0; Affected Areas.
  - Files/components: all model/provider-specific files under
    `src/dynamic_agent_runner/` and `workflow_host/`; floorplan fixture,
    probes, scripts, tests, docs, and related specs; Fastmail modules, probes,
    fixtures, tests, docs, and related specs; `src/dynamic_agent_runner/__init__.py`,
    CLI entry points, CI, scripts, and inbound references.
  - Depends on: T001.
  - Validation: compare each `rg --files` inventory with the ownership table;
    `rg` references for every moved module, CLI command, fixture, and script;
    record source test ID, owning repo, retained/migrated destination test ID,
    and exact destination command for every baseline behavior.
  - Evidence: `migration-inventory.md` contains one `DAR`, `ADAPTERS`,
    `EXAMPLES`, or `retire` disposition and rationale per path and affected
    test case, including exact retained DAR and migrated examples checks. For a
    mixed source file, record the retained file owner plus each extracted
    symbol, new destination path, and provenance exception. Record a public API
    disposition (retain, bridge, versioned move, or retire) for each known
    import/command/script entry point.

- [x] T003 [gate] Approve the M0 baseline and inventory, confirm local checkout
  paths and versioned API move policy, before repository bootstrap.
  - Owner: repository owner and migration owner.
  - Spec: FR-003, FR-005; migration invariants.
  - Plan: M0/M1; Contracts and Compatibility; Risks.
  - Files/components: `migration-inventory.md`, plan decision record, target
    repository metadata.
  - Depends on: T001 and T002.
  - Validation: user accepts the recorded baseline and inventory and directs
    the split into local sibling repositories. Initialize both local
    repositories without remotes. Use versioned moves for adapter-owned public
    classes/factories; do not add DAR shims that import siblings. Gate public
    removal on destination acceptance and a documented release boundary.
    Defer remote creation/publication until explicitly requested.
  - Evidence: baseline exception and ownership inventory are recorded; paths
    are `../dynamic-agent-adapters` and `../dynamic-agent-examples`; both are
    local staging checkouts initialized on `main` with no remotes. Per the
    user's correction, these checkouts do not count as the official sibling
    repositories until their GitHub remotes are set up.

### M1 — Bootstrap sibling repositories

- [x] T004 [tests, RED] Add CI/scaffold checks for each repo's shared lifecycle
  commands and dependency direction before adding implementation content.
  - Owner: destination repository maintainers.
  - Spec: FR-001, FR-004.
  - Plan: M1; Verification Strategy.
  - Files/components: the empty destination checkouts confirmed in T003; add
    `scripts/check_repo_scaffold.py` and CI wiring before package content.
  - Depends on: T003.
  - Validation: run `python scripts/check_repo_scaffold.py` and observe the
    expected failure for missing package/build/docs configuration; use a
    temporary fixture to verify the CI check rejects an
    `dynamic-agent-adapters` dependency/import on `dynamic-agent-examples`.
  - Evidence: checks name missing required scaffold paths and lifecycle
    commands, and reject the forbidden adapter-to-examples edge without
    installing dependencies, importing the fixture, or making network calls.
    Completed TDD-first in DAR: 10 focused tests pass; the same checker/test
    pair and CI invocation are present in both sibling scaffolds.

- [ ] T005 [implementation] Create both repositories with identical Poetry
  package scaffolding and explicit build-tool provisioning.
  - [x] T005a — adapter scaffold passes its clean lifecycle; package version
    0.1.0 targets DAR `>=0.1.28,<0.2.0`, the lowest released DAR wheel in
    which the external-adapter contract has been verified.
  - [x] T005b-local — installed local DAR 0.1.28, adapter 0.1.0, and examples
    0.1.0 wheels into a temporary target and ran both sibling suites: adapters
    passed 189 tests; examples passed 43 with one operator-gated skip. This is
    the dependency source for feature-development checks until feature work is
    complete.
  - [ ] T005b-index — deferred until final packaging: resolve sibling package
    versions from configured indexes, generate/verify the portable lockfile,
    and run a clean declared-index install. This does not block feature work;
    final package artifacts must be available before this check can pass. The
    post-T019 retry on 2026-11-30 still cannot resolve DAR `>=0.3.0,<0.4.0`;
    the examples resolver also received Artifactory authorization errors for
    the adapter package on both configured indexes. Neither lockfile changed,
    and no clean install was attempted because dependency resolution failed.
    Package publication remains a separate authorization gate.
  - [x] T005c — added identical package-build helpers and package-specific build setup
    to both staging checkouts. The
    helpers use the root build's version convention, pin `build==1.6.1`, and
    produce PEP 517 distributions. TDD and scaffold tests passed; this
    OCI-specific scaffolding was later removed by user direction. The
    identical scaffold checkers also accept
    `--staging` to allow the intentionally deferred missing examples lockfile;
    their default and CI checks still require `poetry.lock`.
  - [x] T005d — establish the official GitHub remote for each sibling. Both
    repositories now have `origin` configured and `main` pushed (adapters
    `a0d500c`, examples `ae5bc1b`). Git builds have no OCI Build guidance or
    configuration requirement; package publication remains separate.
  - Owner: destination repository maintainers.
  - Spec: FR-004.
  - Plan: M1; Migration and Rollback.
  - Files/components: each repo's `pyproject.toml`, lockfile, `.mise.toml`,
    `README.md`, `src/`, `tests/`, `scripts/`, `docs/files/`, generated
    `docs/source/`, CI, and version/release metadata.
  - Depends on: T004.
  - Validation in each repository: build packages; run sibling tests against
    locally installed wheels; run Ruff and Sphinx. Defer Poetry index resolution
    and portable-lock verification to T005b-index after final packaging.
  - Evidence: development validation builds and sibling-wheel test suites pass
    without undeclared PATH tools; Python compatibility and dependency ranges
    are documented.
    Current status: T005a passed all five lifecycle commands. Local wheels now
    pass the full sibling suites for development. For T005b-index, an outside-
    sandbox Poetry 2.5.2 install reached both configured Artifactory sources,
    but both returned authorization errors for the unpublished adapter package.
    No lockfile was generated. The examples environment has no pytest, Sphinx,
    or lockfile; Ruff, `poetry build`, and `poetry check` pass. Its scaffold
    checker reports only the missing lockfile. No sibling path dependency or
    package publication was used. T005 remains open for the post-feature
    declared-index/lockfile gate; the index gate does
    not block local feature work.

### M2 — Extract reusable adapters

- [x] T006 [tests, RED] Add adapter-distribution contract tests for public DAR
  imports, wheel installation, fake-transport invocation, and API compatibility.
  - Owner: adapter repository maintainer.
  - Spec: FR-001, FR-003, FR-004.
  - Plan: M2; Architecture and Data Flow; Verification Strategy.
  - Files/components: adapter repo tests for
    `OpenAICompatibleExternalAdapter`, its async variant, and public factories;
    DAR `DARExternalAdapterProtocol`/facade execution path.
  - Depends on: T001, T003, and T005a; adapter extraction may proceed while the
    examples scaffold resolves its unpublished optional adapter dependency,
    because DAR source removal remains gated on all destination acceptance.
  - Validation: build the adapter wheel, install it beside a released DAR
    distribution, and run fake-transport tests; observe RED for the absent
    adapter implementation before moving it. The same installed-wheel
    invocation check must pass before source removal. T009 extends coverage to
    the full declared compatibility matrix.
  - Evidence: the sync/async installed-wheel checks failed before transfer
    (`ModuleNotFoundError`) and pass after transfer through DAR 0.1.28's public
    facade; no live endpoint calls ran. `tests/test_openai_compatible_external.py`
    supplies the broader fake-only regression coverage.

- [x] T007 [implementation] Move the OpenAI-compatible adapter module into the
  adapter package using path-filtered Git history.
  - Owner: adapter repository maintainer.
  - Spec: FR-002, FR-003, FR-005.
  - Plan: M2; Affected Areas; Migration and Rollback.
  - Files/components: source
    `src/dynamic_agent_runner/openai_compatible_external.py` and
    `tests/test_openai_compatible_external.py`; destination adapter module and
    tests; the relevant adapter spec/README section. Filter history for both
    source code and tests.
  - Depends on: T001, T005a, and T006.
  - Validation: destination focused adapter tests and wheel build; pass the
    installed-wheel invocation check from T006; compare exported imports
    against `migration-inventory.md`; inspect `git log` and `git blame` on the
    migrated module.
  - Evidence: adapter module, regression tests, and its four-file feature spec
    are present in the sibling. Filtered history retains the implementation
    commit and spec history (`git log`/`git blame` verified); installed wheel
    invokes through the DAR 0.1.28 public facade and all 26 destination tests
    pass. DAR source remains until T014.

- [x] T008 [tests, implementation] Transfer the native provider wrappers and
  every other adapter-owned row in the approved inventory.
  - [x] T008a — move the six standalone decision adapters and their focused
    fake-only tests. RED produced six missing-package import errors; GREEN
    passed 110 decision tests through the installed adapter wheel. Full adapter
    suite now passes 136 tests.
  - [x] T008b1 — extract Apple Foundation Models and llama.cpp external
    wrappers into `dynamic_agent_adapters.native_external`; RED was observed
    for missing destination modules, and four destination tests pass from the
    installed wheel beside the released DAR dependency.
  - [x] T008b2a — after approval of
    `specs/mlx-external-adapter-inspection/spec.md`, add the public MLX
    inspection/health contract in DAR. Focused tests observed RED for the
    missing helpers and pass against the source tree; Ruff and docs build pass.
    The local DAR validation wheel also passes the adapter installed-wheel
    invocation gate below; this is development validation, not final packaging.
  - [x] T008b2 — complete the MLX external wrapper transfer. The sync and
    async wrappers, public exports, focused facade test, and migration docs now
    consume `describe_mlx_external_adapter` and
    `probe_mlx_external_adapter` without private state. The installed local
    validation wheels passed the full adapter suite (191 tests), including the
    MLX sync/async facade invocation. Final release packaging remains T019.
  - [x] T008c — moved the Qwen3 MLX codec/backend and manual compatibility
    runner. Fake-only installed-wheel coverage passes on DAR 0.1.28; optional
    `mlx` metadata is present. Filtered history is preserved at
    `history/qwen3` in the adapters repo, including original module/spec
    commits and author blame. No live MLX qualification ran.
  - Owner: adapter repository maintainer, with DAR maintainer for mixed modules.
  - Spec: FR-002, FR-003, FR-005.
  - Plan: M2; Affected Areas; Migration and Rollback.
  - Files/components: the external-adapter wrapper factories in
    `src/dynamic_agent_runner/apple_foundation_models.py`, `local_models.py`,
    and `mlx_models.py`, including the Apple/llama.cpp wrappers transferred in
    T008b1 and MLX wrappers transferred in T008b2; their tests in
    `tests/test_native_model_adapter_migration.py`; `mlx_local_embedding.py`
    and its tests if T002 assigns that contract to ADAPTERS; and every remaining
    `ADAPTERS` row in `migration-inventory.md`. Keep generic native loading,
    model material handling, runner catalogs, and host lifecycle in DAR.
  - Depends on: T002, T003, T005a, and T007. T008a, T008b1, T008b2, and T008c
    are complete; the MLX sub-slice passed its installed local-wheel gate.
    Additive transfer does not
    remove DAR source; final cleanup still depends on both sibling gates.
  - Validation: for each inventory row, add or port fake-only tests before
    moving its implementation; observe the installed-wheel invocation test fail
    before transfer and pass before source removal; install the resulting
    package beside the supported released DAR wheel or local DAR wheel for a
    new contract, and invoke through the public seam; then check filtered
    history with `git log`/`git blame`. If a source
    file mixes adapter and DAR-owned code, extract a focused module first and
    record any path-history exception.
  - Evidence: every `ADAPTERS` row is moved with passing destination coverage;
    if a row needs a new DAR contract, T008 remains open until that contract is
    separately approved, implemented, and locally wheel-tested before the
    adapter moves. Never treat a deferred
    row as a completed extraction or infer a new contract from model metadata.

- [x] T009 [implementation] Complete adapter version metadata, supported DAR
  range, migration guide, and compatibility CI matrix.
  - Owner: adapter repository maintainer.
  - Spec: FR-001, FR-003, FR-004.
  - Plan: M2; Contracts and Compatibility; M5.
  - Files/components: adapter `pyproject.toml`, README, `MIGRATION.md`, docs,
    CI, and release notes.
  - Depends on: T008.
  - Validation: install locally built DAR and adapter wheels into isolated
    targets for the declared DAR/Python matrix and run the full adapter suite;
    package build and `poetry run ruff check src tests`. Defer index resolution
    and portable-lock verification to T005b-index.
  - Evidence: versions and imports are reproducible; incompatible DAR
    combinations fail clearly before release. Adapter metadata, README/docs,
    migration guide, and CI now target `>=0.1.29,<0.2.0` and the Python
    3.13/3.14 × DAR 0.1.29 matrix. The adapter wheel metadata now requires
    `>=0.1.29,<0.2.0`; its full suite passed 191 tests beside a local DAR source
    wheel installed with `--no-deps`, plus Ruff and warning-clean Sphinx. The
    released DAR 0.1.28 wheel passed the other 190 installed-wheel tests. T008
    is complete. GitHub run
    [46233382577](https://github.com/bob-schumaker/dynamic-agent-adapters/actions/runs/46233382577)
    passed adapter CI on Python 3.13 and 3.14 against DAR's remote `develop`
    branch; its release job was skipped because the event was not a version
    tag. This is development-branch CI evidence, not a released-version matrix.
    On 2026-11-29, a temporary DAR 0.1.29 wheel was built from a
    temporary copy of the current source (only the wheel metadata version was
    set to 0.1.29), then installed with the existing adapter wheel into a
    temporary target. Both imports resolved from that target; the adapter suite
    passed 182 tests on Python 3.13 and 182 on Python 3.14. This validates the
    approved minimum against current DAR APIs on both supported Python versions
    without changing source version metadata. The local wheel was not published.
    An offline install attempt using the adapter wheel with installed DAR 0.1.28
    failed specifically because the required DAR range starts at 0.1.29. T009's
    local-wheel compatibility gate is complete; the checked-in lock still
    resolves DAR 0.1.28 and declared-index/portable-lock resolution remains
    deferred to T005b-index and T019.

### M3 — Extract task workflows

- [x] T010 [tests, RED] Add examples-repo offline acceptance tests for floorplan
  and Fastmail before moving workflow implementations.
  - [x] T010a — floorplan tests now target the examples package; expected RED
    was observed before the probe moved. The full examples suite passes against
    compatible installed local wheels (latest: 52 passed, 1 skipped); the
    index-dependent Poetry environment remains a separate T005b-index gate.
  - [x] T010b — implement the required DAR workflow-host contracts and
    Fastmail acceptance tests with local wheels. The examples-owned floorplan
    and Fastmail offline acceptance set passed (37 tests); the authorized v5
    installed-host runtime acceptance is recorded in
    `specs/fastmail-inbox-triage/validation.md`.
    - [x] T010b1 [DAR contract] Implement host semantic MCP bindings from
      `specs/host-semantic-mcp-bindings/spec.md`, `plan.md`, and `tasks.md`.
      The user approved the host registration shape, callback schemas, and
      bounded JSON limits on 2026-11-28. Focused Fake-MCP, runner, and host
      registration tests observed RED before implementation and now pass;
      current source uses host registrations and retains generic pass-through
      for unmatched tools. The full DAR suite passed (3,196 tests), Ruff and
      docs build pass. The focused MCP, runner, and host suite also passed
      (124 tests) against the installed local DAR validation wheel. Fastmail
      host-runtime acceptance is recorded under T010b4.
    - [x] T010b1b [design] Reuse DAR's existing package-declared
      `terminal_output_processors` contract for Fastmail report normalization.
      `runner.py` already runs exact package assets through the bounded local
      tool sandbox; no new DAR output-schema API is needed. Keep the report
      semantics in examples and remove the adapter-ID branch only after the
      migrated workflow declares its processor.
    - [x] T010b2a [design] User selected workflow-construction-time source
      resolution on 2026-11-27. The draft now resolves pattern/source requests
      before package identity is committed; changing model material creates a
      new package revision. Exact material digests remain integrity data, not
      model admission keys.
    - [x] T010b2 [DAR contract] Implement host model adapter composition from
      the approved `specs/host-model-adapter-composition/spec.md` and
      `plan.md`. Reconcile
      `workflow-model-materials` and `local-model-runner-interface` so DAR
      resolves the model pattern and authorized sources into the existing
      sealed lock at construction, while receiver execution remains exact and
      fail-closed. On 2026-11-29 the user approved a pattern plus ordered typed
      sources and deterministic enumeration of explicitly supplied regular
      files/directories, rejecting symlinks, special files, missing paths, and
      unreadable entries. Local files are stored immutably in a DAR-owned
      host-bound content-addressed store; Hub sources remain portable and are
      pinned at construction. Pattern-specific loaders and source resolution
      remain DAR-owned. Tests must observe RED before implementation, then
      verify construction, host binding, and runtime using local DAR wheels.
      Current progress: DAR-owned pattern resolution, selected-file local CAS
      and Hub materialization, four initial closure selectors, bounded shard
      index validation, public request/binding API, and pre-finalization lock
      sealing are implemented. Focused composition and binding tests pass.
      A shared DAR-owned host store root is now used by construction and
      prepared-material runtime code; local preparation tests prove matching
      store success and foreign-store refusal without Hub fallback. Pattern-
      derived runner/profile selection passes for all three Transformers
      contracts with varying model/repository identities and no per-model
      allowlist. Standard causal-LM and causal-LM-plus-PEFT loaders now select
      AutoTokenizer/AutoModelForCausalLM and optional PeftModel from DAR-owned
      patterns, always local-only and with remote code disabled. Fake-loader
      generation and configured-host tests pass. The single-GGUF pattern now
      derives a generic preparation recipe and reloadable host profile without
      model-specific IDs and runs end-to-end from its matching content store;
      an invocation on another host fails with `material_unavailable` without
      loading the backend. The GGUF source request also supports an optional
      exact Hub filename for repositories with multiple quantizations; the
      DAR pattern validates it, with ambiguity still rejected when omitted.
      Core composition and installed-wheel verification are complete; see T3/T4
      in `specs/host-model-adapter-composition/tasks.md`. The generic GGUF
      installed-wheel invocation passed. The legacy Fastmail terminal
      normalization branch was removed after the successor declared its
      processor (runner commit `1f12ed94`). The generic v6 host-runtime
      acceptance and model identity-branch removal are complete under T3.3.
    - [x] T010b3 [examples acceptance] Run Fastmail's offline acceptance cases
      against the approved local DAR contracts and locally built examples wheel.
      The accepted v4 package bytes are recovered and verified; its descriptor
      requires DAR 0.2.1, while the published project metadata remains DAR
      0.1.21 and the examples dependency range ends before 0.2.0. On
      2026-11-29, a temporary wheel built from current DAR source with version
      0.2.1 and the local examples 0.1.0 wheel passed the full Fastmail test
      set (27 tests) from installed wheel imports. The wheels were installed
      with `--no-deps`; this verifies code compatibility, not the declared
      dependency-resolution gate or accepted-package runtime. The offline test
      suite is complete.
    - [x] T010b4 [examples acceptance] Author and run a distinct Fastmail
      successor package through the authorized DAR authoring and host-runtime
      paths, then pass installation with compatible declared dependency
      metadata. The report normalizer must be included as a DAR terminal
      processor. Keep accepted v4 immutable. On 2026-11-29, the owner approved
      the four-file host-issued authoring manifest and exact pinned Qwen GGUF.
      DAR issued the manifest and authored and finalized the successor package
      `fastmail-inbox-triage-qwen-v5` through its host commands, then previewed
      its five-file digest.
      The package is committed in examples as `bff3368`; its descriptor pins
      DAR 0.1.21, stays within the examples dependency range, and declares the
      executable report normalizer as its terminal processor. The group Poetry
      environment resolves the local runner/examples projects, and the focused
      package tests pass. The exact GGUF is now cached at the approved revision
      with SHA-256 `626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d`.
      Accepted v4 remains unchanged. At this stage host-runtime acceptance was
      still open because DAR tool discovery reported that the configured MCP
      connection was unavailable. The group Poetry project now includes the
      runner's `llamacpp` extra for the host profile.
      Evidence (2026-11-29): a fresh same-profile connection with the same
      read-only scope was created, and discovered OAuth was started without
      reusing the prior client registration. The authorization process remains
      ended without its loopback callback and returned `authorization_required`;
      the browser-control service could not inspect the open browser. No new
      credential or MCP surface has been verified. Local state confirms that
      the fresh connection matches the active profile and read-only scope, has
      exactly one bound client registration with Fastmail's documented loopback
      redirect shape, and still requires authentication. Discovered metadata
      advertises the expected authorization-code, public-client, and S256 PKCE
      capabilities; the installed runner wheel matches the current checkout.
      A system-trusted TLS handshake succeeds, but its current peer identity
      differs from the saved local pin. No local pin, host attachment, package
      binding, workflow registration, or mailbox state was changed.
      Evidence (2026-11-30): retrying discovered OAuth on the fresh connection
      reached Fastmail's consent screen. Only the read access covering email,
      contacts, and calendars was selected; draft, organize, delete, and send
      access remained off. Consent completed; the owner-local host now uses the
      fresh same-profile connection and its system-trusted peer pin. Authenticated
      initialization and normal `inspect-mcp-tools` discovery passed; the server
      advertised 11 read-only tools including `search_email`. DAR reviewed only
      `search_email` for read-only use.
      Evidence (2026-11-30 final): the host selected the committed v5 package,
      bound and refreshed registration against the active reviewed snapshot,
      and completed one bounded read-only run. The accepted package digest is
      `6e354a21a3feb385fdcc8ae91a1b6604c0075fd94adbd4235e2c71dadd53491e`,
      registration digest is
      `dc382f662afe2f6b445f9db998db903ea9a878da09329d299b6d8abab38b2542`,
      run id is `c380e0ba-249f-44a7-8f6e-1bfc3563cf1c`, and the pinned model
      configuration fingerprint is
      `8f5619a7dd6215ced444ecc4966b849f453e7ba89376e046c4a08c4f0de34bcb`.
      The normalized report was `complete` for the previous 24-hour window,
      with five matched items, five `needs_reply` classifications, no
      truncation, and no warnings. The package exposes only `search_email` and
      caps the run at one tool call. The two retry diagnostics were physically
      purged from the owner-local store. New terminal diagnostics persist only
      hashes, byte counts, and processor categories. `poetry check --lock`
      passed in the group workspace.
      On 2026-11-30, a generic v6 successor was also authored and finalized
      through DAR host commands in examples commit `59c6637`; its package and
      focused offline acceptance checks pass, and it pins the compatible DAR
      0.1.21 runtime. The v6 package then completed one bounded host-runtime
      invocation through the examples-owned semantic binding. T3.3 records the
      redacted acceptance and removal of DAR's Fastmail model-ID/adapter-ID
      selection branch; accepted v4/v5 package bytes are unchanged.
  - Owner: examples repository maintainer.
  - Spec: FR-002, FR-004, FR-005.
  - Plan: M3; Verification Strategy.
  - Files/components: add `tests/test_floorplan_workflow.py`,
    `tests/test_floorplan_probe.py`, and Fastmail tests in
    `tests/test_fastmail_triage_model.py`,
    `tests/test_fastmail_triage_report.py`,
    `tests/test_fastmail_live_probe.py`, and
    `tests/test_fastmail_support_probe_script.py`; derive cases from the pinned
    baseline and accepted v4 behavior; fakes only.
  - Depends on: T001, T002, and the relevant M1 scaffold subtask. T010a is
    independent of Fastmail. T010b2 requires approval of its source-material
    boundary; T010b3 requires the local semantic MCP and model-composition
    contract wheels and a runtime compatible with the accepted package.
    Do not wait for a public release.
  - Validation: for each DAR contract, run focused fake-only tests and observe
    RED before implementation; then run the Fastmail acceptance suite using
    local wheels. No live Fastmail or MCP calls.
  - Evidence: test cases cover floorplan composition/output validation and
    Fastmail bounded read-only report behavior without live calls or retained
    mailbox content.

- [x] T011 [implementation] Transfer floorplan workflow assets and related
  tests/docs/history to `dynamic-agent-examples`.
  - Transfer and filtered history are complete. The full examples suite passes
    against local wheels: 43 tests passed and one operator-gated test skipped.
    T005b-index remains a post-feature package gate.
  - Owner: examples repository maintainer.
  - Spec: FR-002, FR-005.
  - Plan: M3; Affected Areas.
  - Files/components: `tests/fixtures/natural-language-workflow-authoring/floorplan-svg/`;
    `src/dynamic_agent_runner/workflow_host/floorplan_mps_completion_probe.py`;
    floorplan-focused tests/scripts/docs/specs as classified by T002.
  - Depends on: T002 and T010a; T002 includes the T001 baseline before this
    transfer. Use local wheels for installed-package validation while T005b-index
    remains open.
  - Validation: run the examples-owned floorplan cases identified in T002
    against installed local wheels; run the validation package build, Ruff,
    docs build, and representative `git log`/`git blame` checks. The clean
    Poetry/index lifecycle remains tracked separately under T005b-index.
  - Evidence: floorplan behavior from the 160-test source baseline passes in
    examples; the full installed-wheel suite passed 43 tests with one
    operator-gated skip, all three imports resolved from the temporary wheel
    target, Ruff and warning-clean Sphinx passed, and `git log`/`git blame`
    preserve the probe's source history. Keep the DAR source copy through
    T013's M4 base-split acceptance; T014 removes it only in M5.

- [x] T012 [implementation] Transfer Fastmail workflow package, probes, fixtures,
  tests/docs/evidence, and history to `dynamic-agent-examples`.
  - [x] T012a — moved the pure bounded-report parser and its seven offline
    tests into `dynamic_agent_examples.fastmail.report`, along with the six-file
    Fastmail spec corpus and three deidentified fixtures. RED was observed
    before the module moved; a local examples wheel was installed into a
    temporary target and all seven tests passed with imports verified from that
    wheel. The complete examples wheel suite now passes 52 tests with one
    operator-gated skip. The `history/fastmail` ref preserves filtered
    source/test/spec/fixture history. This slice uses no new DAR host-contract
    APIs.
  - [x] T012b — recover and transfer the exact accepted v4 package from the
    host's DAR authoring staging directory. All four payload hashes, byte
    counts, the manifest, and recomputed content digest match the accepted
    identity. `tests/test_fastmail_package.py` observed RED before transfer and
    passes against the copied package. The descriptor requires DAR 0.2.1;
    retain that accepted metadata and gate runnable acceptance on a compatible
    local DAR wheel.
  - [x] T012c — transfer the remaining Fastmail binding/model/probe/script
    implementation and contract tests after semantic MCP and model composition
    are consumed. The examples-owned binding, model, live probe, support
    command, report normalizer, and fake-only tests are present. The examples
    workspace records
    63 tests passing from installed DAR 0.1.21/examples 0.1.0 wheels; the
    runner's temporary DAR 0.2.1/examples 0.1.0 wheels passed the 27-test
    Fastmail set with `--no-deps`. Ruff and Sphinx pass in the examples
    workspace. These results complete source transfer and offline code
    validation, but do not establish accepted-package runtime or declared
    dependency compatibility. Accepted-package execution remains under T010b4.
    Filtered module and dedicated-test history is preserved on the examples
    ref `history/fastmail-runtime`; mixed-file test provenance remains a
    function-history exception.
    The report normalizer is an examples-owned executable asset that emits the
    existing DAR terminal-processor envelope. The pinned Qwen GGUF was checked
    by exact repository, filename, and revision in DAR's configured Hugging
    Face cache; the exact pinned file was downloaded and its SHA-256 verified
    on 2026-11-29. The Hub source now accepts an optional
    filename and the generic GGUF pattern verifies it against repository
    metadata; ambiguity still fails closed when omitted. This resolves the
    source-choice contract for successor authoring. The successor package is
    host-authored and committed; v5 host-runtime acceptance is recorded under
    T010b4. The generic v6 successor is authored, passes offline acceptance,
    and completed host-runtime acceptance. T3.3 records identity-branch
    removal; M2.4b records removal of the obsolete semantic constructor.
  - Owner: examples repository maintainer.
  - Spec: FR-002, FR-005; Fastmail v4 remains read-only and bounded.
  - Plan: M3; Affected Areas; Migration and Rollback.
  - Files/components: `examples/fastmail-inbox-triage-qwen-v4/`;
    task-specific `src/dynamic_agent_runner/workflow_host/fastmail_*.py`;
    `scripts/run_fastmail_support_probe.py`; `tests/test_fastmail*` and related
    `tests/test_dar_authoring_runner.py` cases; `tests/fixtures/fastmail-triage/`;
    `specs/fastmail-inbox-triage/` and related docs, classified by T002.
  - Depends on: T002 and T010; T002 includes the T001 baseline before this
    transfer. Package transfer and integrity verification can proceed now;
    executable acceptance remains gated on T010b's DAR contract wheels and
    runtime compatibility.
  - Validation: run the examples-owned Fastmail cases identified in T002 using
    local sibling wheels, with `poetry run pytest tests/test_fastmail_triage_model.py tests/test_fastmail_triage_report.py tests/test_fastmail_live_probe.py tests/test_fastmail_support_probe_script.py -q`,
    plus validation builds, Ruff, and docs. The existing redacted v4 receipt
    remains the canonical accepted live evidence; make no live calls.
  - Evidence: bounded one-call/read-only behavior and strict report validation
    pass using fakes; receipt/evidence links resolve in the destination; useful
    path history is retained where source Git history exists. The accepted
    package was generated in DAR authoring staging and has no Git path history;
    its manifest/receipt provide provenance. T012a proves the standalone report
    validator; T012b proves exact package transfer and integrity, not runtime
    compatibility or workflow acceptance. T012c and compatibility remain open.

### M4 — Base split acceptance

- [x] T013 [gate] Accept the additive base split before any clean-break edits.
  - Owner: DAR maintainer.
  - Spec: FR-001 through FR-005.
  - Plan: M4; Verification Strategy; base-split checkpoint.
  - Files/components: DAR CI and focused tests for package independence,
    dependency direction, `DARExternalAdapterProtocol`, generic runner/host
    boundaries; all three repositories' lifecycle and migration evidence.
  - Depends on: T009, T011, and T012. M2 compatibility and both M3
    destination acceptance gates must pass; all required DAR contracts must be
    approved, implemented, and
    locally wheel-tested; T005d must establish both official remotes. Use local wheels for destination checks; T005b-index is
    deferred. This is a review gate only; no moved source is removed here.
  - Validation: run focused checks and observe failure for a deliberately
    detected reverse dependency in a local temporary test fixture, without
    executing arbitrary package code; run each repository's local-wheel
    development lifecycle and compare every inventory row to its destination
    and acceptance receipt.
  - Evidence: every moved row has an accepted destination, dependencies point
    only in the approved direction, and the base split is explicitly recorded
    as accepted before any T014–T017 work begins. The DAR boundary checker,
    its six focused tests (including a synthetic cycle and non-executed import
    fixture) are implemented and pass. The OCI package-build invocation was
    later removed by user direction.
    On 2026-11-30, T005d remotes were rechecked, T009 adapter wheel coverage,
    T011 floorplan destination acceptance, T012 Fastmail destination and v6
    host-runtime acceptance were reconciled with their receipts, and M2.4b/T3.3
    were closed after the authorized generic successor run. T005b-index remains
    deferred as specified. The boundary checker and six tests pass against the
    three current workspaces. Inventory ownership and compatibility receipts
    are aligned. The additive base split is accepted; T014–T017 may begin.

### M5 — Post-base-split clean break

- [x] T014 [implementation] Remove transferred implementations and reconcile
  DAR public APIs and consumers according to the approved migration inventory.
  - Owner: DAR maintainer.
  - Spec: FR-001, FR-002, FR-005, FR-006.
  - Plan: M5; Contracts and Compatibility; Migration and Rollback.
  - Files/components: DAR paths classified as moved; `src/dynamic_agent_runner/__init__.py`;
    pyproject/lock metadata; CLI, docs, CI, tests, and inbound references.
  - Depends on: T013 base-split acceptance and the inventory's approved,
    versioned disposition for each affected entry point; preserve destination
    copies and provenance throughout cleanup.
  - Validation: DAR clean install/build/test/Ruff and affected docs checks;
    public API compatibility checks for every inventory disposition; reverse
    import/cycle checks.
  - [x] T014a Remove the transferred Fastmail live-probe module and support
    command from DAR after verifying examples-owned tests. The examples probe
    and command suites pass; source copies, dedicated tests, and script are
    removed. Other Fastmail report/support-matrix copies remain for the next
    T014 slices.
  - [x] T014b Remove the remaining Fastmail report/support-matrix behavior,
    specs, fixtures, and inbound documentation references. The report parser,
    probe modules/commands, synthetic matrix cases, duplicate fixtures, and
    DAR-owned Fastmail spec corpus are removed. Examples now own the current
    v5/v6 acceptance receipts, generic GGUF model pattern, and probe command.
    The generic DAR support classifier remains. Focused examples Fastmail tests
    pass (28); DAR matrix/MCP tests pass (26); docs build, Ruff, pre-commit, and
    diff checks pass.
  - [x] T014c Remove transferred floorplan probe, script, fixtures, tests, and
    implementation-specific documentation from DAR. The duplicate probe,
    command, task fixture, and dedicated tests are removed; the floorplan
    terminal-output case moved out of the mixed runner suite, while generic
    preparation and saved-invocation tests now use synthetic materials.
    Examples floorplan acceptance passes (24), affected DAR suites pass (166),
    and Ruff, Sphinx, pre-commit, and diff checks pass. Remaining Qwen and
    floorplan identifiers in generic model/authoring coverage are tracked with
    the adapter and API cleanup in T014d.
  - [x] T014d Remove the remaining transferred adapter implementations and
    reconcile package exports, dependencies, docs, and versioned entry points.
    First slice: the OpenAI-compatible adapter module, its DAR-only tests, and
    eight DAR root exports were removed after 15 destination distribution and
    fake-transport tests passed; 177 affected DAR external-adapter and
    local-model tests pass, and README examples now import the sibling package.
    Second slice: native Apple, llama.cpp, and MLX external-wrapper factories
    and their focused DAR test file were removed after 18 destination tests
    passed; 380 affected DAR tests pass.
    Third slice: Qwen3 MLX adapter module, direct script copy, root exports,
    and mapped mixed-suite tests were removed after 17 destination tests
    passed; generic MLX tests remain in DAR. Its Qwen3 README/API example now
    imports the sibling package. The two affected DAR suites pass (313 tests).
    Fourth slice: all six transferred decision adapters, their focused and
    smoke/preflight tests, manual commands, runtime locks, and qualification
    receipts were removed after 147 adapter tests passed. Two concrete
    adapter-model cases and three Jevstyle executor cases were preserved in
    adapter-owned tests; the affected DAR decision/executor suites pass (259).
    The inventory records each moved artifact and test mapping; historical
    decision-model specs retain their original source-path provenance.
  - Evidence: DAR runs without siblings, has no duplicate moved implementation,
    no moved floorplan/Fastmail task behavior remains in DAR, and every affected
    public entry point follows the approved retain/bridge/versioned-move/retire
    decision.

- [x] T015 [implementation] Rewrite `dynamic-agent-adapters` for canonical
  ownership after base-split acceptance.
  - Owner: adapter repository maintainer.
  - Spec: FR-001, FR-003, FR-004, FR-006.
  - Plan: M5; Contracts and Compatibility.
  - Files/components: adapter `src/`, exports, tests, `pyproject.toml`,
    `poetry.lock`, CI, README, `docs/files/`, adapter-owned specs, release and
    migration notes, and any compatibility scripts.
  - Depends on: T013 and the approved contract APIs in the local DAR wheel;
    coordinate imports and public API disposition with T014. Verify final
    published DAR compatibility after feature completion.
  - Validation: remove source-checkout assumptions and stale DAR-root import
    guidance; install the built wheel beside each supported DAR version; run
    adapter tests, Ruff, docs, and compatibility CI from a clean environment.
  - Evidence (2026-11-30): adapter modules consume DAR's documented contract
    modules; migration guidance now reflects T014 removal. The migrated
    Jevstyle smoke test imports its profile from ADAPTERS. The adapter 0.1.0
    wheel was force-installed, imports resolved from `site-packages`, and the
    full 237-test suite passed beside a wheel built from current DAR source.
    Adapter Ruff, package build, scaffold checks, generated docs, and
    warning-clean Sphinx pass. CI builds and installs a DAR validation wheel
    from `develop`, then tests the adapter wheel beside it; this remains
    development-source evidence, not a published-release claim. The earlier
    T009 temporary DAR 0.1.29 wheel passed the adapter suite on Python 3.13 and
    3.14. That minimum was superseded under T017 after the tag audit found
    later host APIs absent from the tagged source; the current-source DAR 0.3.0
    wheel and adapter wheel pass the full suite together (237 tests). The
    standalone adapter lock still resolves DAR 0.1.28 below its updated
    `>=0.3.0` range; portable lock/index resolution is deferred to T005b-index
    and final package compatibility to T018/T019.

- [x] T016 [implementation] Rewrite `dynamic-agent-examples` for canonical
  ownership after base-split acceptance.
  - Owner: examples repository maintainer.
  - Spec: FR-001, FR-002, FR-004, FR-006.
  - Plan: M5; Contracts and Compatibility; Affected Areas.
  - Files/components: examples `src/`, package and script entry points, tests,
    fixtures, `pyproject.toml`, `poetry.lock`, CI, README, `docs/files/`,
    workflow-owned specs, and links to DAR/adapter contracts.
  - Depends on: T013; Fastmail's approved and locally wheel-tested DAR
    contracts, recovered accepted package, and verified runtime compatibility;
    coordinate DAR reference removal with T014.
  - Validation: install local sibling wheels with no sibling `PYTHONPATH` or
    relative dependency; run examples tests, Ruff, docs, scripts' offline
    checks, and the shared scaffold checker. Defer declared-index/lock
    verification to T005b-index.
  - Evidence (2026-11-30): examples package, offline workflow checks, and
    support-probe entry point resolve from the examples wheel; no sibling
    `PYTHONPATH` or relative dependency is required. CI builds and installs
    DAR and adapter validation wheels beside the examples wheel. The installed
    examples wheel passed 63 tests with one operator-gated skip, Ruff, staging
    scaffold validation, and warning-clean Sphinx. Historical support docs
    now point to v6 acceptance and T3.3 closure. The tag audit found that DAR
    tags 0.1.21, 0.1.28, and 0.1.29 lack multiple imported host modules, so no
    checked release tag establishes a compatible floor. T017 sets the next
    clean-break runner release to 0.3.0 and updates examples metadata to
    `>=0.3.0,<0.4.0`; the current-source 0.3.0 wheel passes the examples suite.
    Publication and declared-index resolution remain deferred to T005b-index.

- [x] T017 [implementation] Reconcile cross-repository public names, versions,
  links, and release/migration records.
  - Owner: migration owner with all three maintainers.
  - Spec: FR-001, FR-003, FR-004, FR-005, FR-006.
  - Plan: M5; Contracts and Compatibility; Risks.
  - Files/components: all three `pyproject.toml`/lockfiles, compatibility
    matrix, package/API exports, README and Sphinx sources, CI workflows,
    `specs/README.md`, `migration-inventory.md`, and release/migration notes.
  - Depends on: T014, T015, and T016.
  - Validation: search all three trees for moved module names, retired imports,
    old CLI commands, sibling source paths, and stale links; verify every
    public entry point against the inventory and versioned migration policy.
  - Evidence (2026-11-30): runner version is 0.3.0; adapters and examples
    0.1.0 require DAR `>=0.3.0,<0.4.0`; the optional examples adapter extra is
    `>=0.1.0,<0.2.0`. This is the next minor boundary after package version
    0.2.1 and carries T014's public import removals. The current-source DAR
    0.3.0 wheel, adapter wheel, and examples wheel were installed from
    `site-packages`; 237 adapter and 64 examples tests pass. Both sibling Ruff
    checks and warning-clean docs builds pass. The group Poetry project now
    installs all three local packages, its lock resolves runner 0.3.0, and
    `poetry check --lock` plus `poetry install` pass. Canonical GitHub links
    match each repository's `origin`; the stale checkout paths in the runner
    handoff are repo-relative. Adapter and examples docs describe the same
    support range. The adapter standalone lock still resolves DAR 0.1.28 and
    cannot be refreshed from the unavailable package index; examples has no
    portable lock. Both remain under T005b-index. No remote CI or package
    publication was performed.

### M6 — Final release-readiness verification

- [x] T018 [validation] Run the final three-repository lifecycle, compatibility,
  ownership, and provenance matrix.
  - Owner: migration owner, with each repository maintainer for its checks.
  - Spec: FR-001 through FR-006.
  - Plan: M6; Verification Strategy; Milestones.
  - Files/components: all three repositories; `migration-inventory.md`,
    `validation.md`, READMEs/release notes, compatibility matrix.
  - Depends on: T014 through T017.
  - Validation: validation builds and local-wheel installed tests in both
    sibling repositories; Ruff, docs, and shared scaffold checks; DAR
    build/test/Ruff and affected documentation checks;
    focused floorplan/Fastmail and adapter installed-wheel checks; dependency
    graph; `git log`/`git blame`; `git diff --check`.
  - Evidence: every acceptance criterion maps to command/result and owning repo;
    each history receipt records its source commit, filtered paths, filter
    command where preserved, pinned tool version, resulting destination refs,
    representative `git log`/`git blame` results, and any exception with its
    rationale. No
    unowned or duplicate implementation, stale links, live-call requirement,
    or unexplained history exception remains. On 2026-11-30, all 2,981 DAR
    tests passed (3 skipped, 7 deselected); adapter and examples suites passed
    237 and 64 tests. Runner/adapters/examples Ruff and docs, runner dependency
    boundary check, examples and adapter staging scaffold checks, and group
    `poetry check --lock` passed. Local wheel metadata and installed sibling
    suites establish compatibility with DAR 0.3.0. The adapter standalone
    lock remains stale at DAR 0.1.28 and stays deferred to T005b-index. Active
    source/docs search found no stale checkout paths, removed imports, old CLI
    commands, or undeclared reverse dependencies. Representative provenance
    was rechecked with `git log`/`git blame` for floorplan, Fastmail report and
    runtime, decision adapters, and Qwen3; the T012c receipt records its
    source baseline, destination paths, ref, and verified provenance. Exact
    historical filter invocations/source-side path arguments for T008a/T012a/
    T012c and mixed-file test history were not retained; the inventory records
    these explicit exceptions without inventing historical values. No remote
    CI, publish, or live model/mailbox call was performed.

### M7 — Final package build

- [x] T019 [release] Build final distributions after development and
  acceptance work is complete.
  - Owner: each sibling repository maintainer.
  - Spec: FR-004, FR-006.
  - Plan: M7; final package build.
  - Files/components: accepted DAR, adapter, and examples revisions.
  - Depends on: T018 and no remaining development changes.
  - Validation: run `poetry build` against each accepted source revision and
    verify wheel and source-distribution metadata for all three repositories.
  - Evidence: final artifacts identify their accepted source revisions and pass
    package metadata checks. Do not publish or release them as part of T019.
    On 2026-11-30, `poetry build` produced wheels and sdists from DAR commit
    `10e178d7`, adapter commit `456aa543`, and examples commit `38cfb7a`. All
    six artifact metadata records match the source package versions and
    declared sibling dependency ranges; SHA-256 receipts are in `validation.md`.
    No package was published.

## Checkpoints

- M0 checkpoint: approved exact file/public API inventory and baseline receipt;
  no file has moved.
- M1 checkpoint: both clean destination repositories pass the shared lifecycle
  commands.
- M2 checkpoint: adapter wheel installs and runs through the released public
  DAR seam with fake transports.
- M3 checkpoint: floorplan and Fastmail pass offline destination acceptance.
- M4 base-split checkpoint: all content has an accepted destination and all
  destination gates pass; source copies remain available for rollback.
- M5 clean-break checkpoint: DAR, adapters, and examples each have canonical
  ownership and updated metadata, imports, tests, docs, and links.
- M6 checkpoint: all acceptance evidence, compatibility ranges, and provenance
  receipts are recorded; then T019 builds final distributable packages.
- M7 checkpoint: final artifacts match the accepted source revisions;
  publication remains a separate release action.

## Validation

- Per sibling destination: `poetry install --with dev --with docs`; `poetry build`;
  `poetry run pytest -q`; `poetry run ruff check src tests`;
  `make -C docs html`.
- Pinned DAR source baseline: focused floorplan and Fastmail commands plus full
  `poetry run pytest -q` and `poetry run ruff check src tests` from T001. Their
  case-level outcomes are mapped to DAR/examples destination checks in T002.
- Adapter: isolated wheel install/invocation test against declared DAR versions
  with fake transports; exact CI command is finalized in T006 after confirming
  tool availability and wheelhouse mechanics.
- No live model/Hugging Face/Marimo/Fastmail or external-tool calls in ordinary
  CI; accepted redacted v4 evidence is retained, and any new live check needs
  separate authorization.

## Domain and Boundary Notes

- Domain assumptions verified: Fastmail remains a read-only bounded triage
  workflow; floorplan rendering and SVG validation remain task-owned.
- Bounded-context checks: adapter code translates provider/model interfaces;
  workflow policy and tools remain in examples; host execution policy remains
  exclusively DAR-owned.
