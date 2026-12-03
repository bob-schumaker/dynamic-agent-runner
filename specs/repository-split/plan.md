<!-- rumdl-disable MD013 -->

# Sibling Repository Split Implementation Plan

Status: Approved

## Spec Trace

- Spec: `specs/repository-split/spec.md` (user approved 2026-11-23)
- Confirmed component manifest: `specs/repository-split/discovery.md`
- Repository guardrails: `AGENTS.md` and `AGENTS.local.md`
- Related public seam: `specs/external-model-adapter-protocol/spec.md`
- Existing adapter evidence: `specs/openai-compatible-external-adapter/`
- Existing example evidence: `specs/fastmail-inbox-triage/` and
  `specs/multimodal-model-runner-protocol/`

## Objective

Establish `dynamic-agent-adapters` and `dynamic-agent-examples` as independently
buildable Python/Poetry repositories, move reusable provider adapters and the
floorplan/Fastmail workflow experiments with useful Git history, and leave DAR
independent of both siblings while preserving the accepted offline behavior.

## Current State

- The reviewed source baseline is commit
  `d4fbc35471bdc8c3ddba78886bdbc41cf4a28b23`.
- The working tree has an unrelated modified `poetry.lock`; it is not part of
  that baseline. Baseline commands must use the committed lockfile and a clean
  worktree or isolated worktree. Do not include or overwrite the existing local
  lockfile change.
- DAR already exports `DARExternalAdapterProtocol`, descriptor/request/result
  types, and the OpenAI-compatible adapter. The direct BYOM adapter accepts
  explicit configuration and fake transports; its current contract does not
  require the future zero-argument installed-plugin ABI.
- `src/dynamic_agent_runner/openai_compatible_external.py` and
  `tests/test_openai_compatible_external.py` provide the first adapter
  extraction candidate. The package wheel must import it as a normal dependency
  and invoke it through the released DAR external-adapter contract. Tests must
  use fake transports and no live endpoint.
- Floorplan's accepted offline baseline is 160 tests from
  `specs/multimodal-model-runner-protocol/validation.md`. Fastmail's accepted
  behavior is the redacted v4 read-only receipt and offline checks in
  `specs/fastmail-inbox-triage/validation.md`; no new live Fastmail call is part
  of this migration.
- `docs/Makefile` invokes `vaguely-literate`, which is not declared in DAR's
  project dependencies. Both new repositories must provision every lifecycle
  command through declared dependencies or an explicit versioned CI/toolchain.

## In Scope

- Freeze the source baseline, test commands, accepted evidence, and exact path
  ownership inventory before extraction.
- Create the two destination repositories with the shared scaffold and
  lifecycle commands required by FR-004.
- Move every reusable adapter assigned to `ADAPTERS` in the approved inventory
  and the task workflow assets, with path-filtered history where viable; remove
  moved implementations from DAR only after destination checks pass.
- Migrate documentation, public imports, test references, CI, and compatibility
  metadata; retain generic DAR contracts and host controls.
- Prove dependency direction, package installation/invocation, provenance, and
  offline Fastmail/floorplan acceptance.

## Out of Scope

- Adding new model families, workflows, provider SDKs, or generic DAR runtime
  behavior solely to simplify the split.
- Implementing the future model-execution plugin ABI as part of this migration.
- Live model qualification, live Fastmail access, or publication of workflow
  output to external services.
- Changing user-visible workflow behavior or the accepted Fastmail/floorplan
  contracts.

## Architecture and Data Flow

```text
host installs DAR + selected adapter package
                         |
workflow package --------+----> DAR public runtime and policy
      |                  |
      +----> optional adapter package

DAR has no dependency or import from either sibling.
Adapters depend on DAR's released public contracts.
Examples depend on DAR and optionally adapters.
```

The first adapter extraction candidate is
`OpenAICompatibleExternalAdapter` and its async variant/factories. The next
known candidates are the already protocol-backed Apple Foundation Models,
llama.cpp, and MLX wrapper factories documented by
`native-model-adapter-migration`, plus any additional row T002 assigns to
`ADAPTERS`. M2 covers every such row, not only the first candidate; generic
native loading and DAR host/runtime policy remain in DAR. They
implement the already released `DARExternalAdapterProtocol` using explicit
caller configuration and injected transport boundaries. The public seam is the
caller-owned BYOM integration path; it is not the future receiver-installed
plugin ABI. Before extraction, write and run a fake-backed test that installs
the adapter wheel alongside the supported DAR wheel, imports its public
factory, constructs the adapter, and invokes it through DAR's external-adapter
execution path; observe the expected failure while the adapter implementation
is absent. After destination implementation, require the same test to pass
before removing the source implementation from DAR. If the path uses a
non-public DAR import, stop and make the smallest public DAR contract change in
its own approved release slice before extraction.

Task prompts, Fastmail model binding, floorplan workflow composition, probes,
fixtures, and workflow-local tools move to examples. DAR retains the generic
external adapter protocol, generic runner/host infrastructure, material
verification, lifecycle/resource policy, normalized result behavior, and
conformance tests.

## Affected Areas

| Area | Intended disposition | Evidence / destination |
| --- | --- | --- |
| `src/dynamic_agent_runner/openai_compatible_external.py` | First adapters candidate | New adapter package module; verify public import dependencies before move |
| Provider adapter wrappers in `src/dynamic_agent_runner/apple_foundation_models.py`, `local_models.py`, and `mlx_models.py`, plus `mlx_local_embedding.py` | Adapters only for reusable wrappers on released DAR contracts; generic native loading/runtime stays DAR | T002 classifies symbols/files individually; tests include `tests/test_native_model_adapter_migration.py` and the MLX embedding suite; split mixed modules and record history exceptions when path filtering cannot isolate a symbol |
| `tests/test_openai_compatible_external.py` | Adapters tests | Port/extend fake-transport and installed-wheel invocation tests |
| OpenAI-compatible and native wrapper root exports/usage docs | Versioned move, subject to approval | Inventory all moved class/factory exports and inbound imports; no reverse dependency shim; preserve generic DAR APIs |
| `src/dynamic_agent_runner/workflow_host/fastmail_*.py` | Examples when task-specific | Classify each module; retain generic host/runtime helpers in DAR |
| `src/dynamic_agent_runner/workflow_host/floorplan_mps_completion_probe.py` | Examples | Move task probe and script/test references |
| `tests/fixtures/natural-language-workflow-authoring/floorplan-svg/` | Examples | Move complete workflow fixture and related tests/evidence |
| `tests/test_fastmail*`, floorplan-focused tests, scripts and fixtures | Examples or split by ownership | Record each path and rationale in migration inventory; split mixed test modules by case owner |
| Generic protocols, local runners, host controls, material admission and conformance tests | DAR | Keep package self-contained and public contracts independently tested |
| `specs/fastmail-inbox-triage/`, floorplan-related specs | Examples or canonical links | Move or replace with stable cross-repository links; no stale duplicate authority |

The exact file-by-file classification is a prerequisite deliverable in
`specs/repository-split/migration-inventory.md`, created by T001/T002. For a
mixed source file, keep the original path with the owner of the retained code
and record each extracted symbol, its new destination path, and any history
exception separately. T002 also maps each baseline test ID to its retained or
migrated destination. The table above establishes known anchors, not permission
to move unclassified files.

## Domain and Integration Boundaries

- Owner: DAR owns execution policy and stable contracts; adapters own reusable
  provider/model translations; examples own task meaning, prompts, task tools,
  and output validation.
- Context relationship: customer/supplier; siblings consume DAR's released
  APIs, and examples consume adapters only when needed.
- Model translation: adapter packages translate native model/provider shapes to
  DAR contracts; examples do not implement generic model translation.
- Assumptions: the direct BYOM external adapter path is sufficient for the first
  adapter extraction; this must be proven by the installed-wheel invocation
  check before the migration proceeds.

## Contracts and Compatibility

- DAR API: adapters declare a supported DAR version range and import only
  released public modules/symbols. Any required new DAR contract ships first.
- Adapter install/use: adapter distribution is installed independently and
  selected by caller/host configuration through the existing public protocol;
  package/model material cannot load adapter code or change host policy.
- Example dependencies: examples declare DAR and optional adapter version
  ranges in package metadata; lockfiles pin reproducible tested combinations.
- Public API disposition: record current DAR root exports for every adapter
  moved. Because a compatibility shim that depends on the sibling would reverse
  the dependency, the proposed disposition is a versioned move with migration
  guidance. The release/version boundary and old-import behavior for each moved
  class/factory require plan approval before source removal.
- Version support: match DAR's Python range unless a dependency requires a
  narrower documented range; maintain a CI matrix for supported Python, DAR,
  and adapter combinations.
- No new live provider dependency is needed for the fake-backed adapter checks.

## Migration and Rollback

1. Freeze source and evidence before edits.
2. Establish local staging checkouts, scaffolds, dependency metadata, and CI
   before transferring code. Official status requires a remote for each sibling
   GitHub remotes. Use local wheels for integration
   checks before setup; package publication remains separate.
3. Use a pinned `git-filter-repo` toolchain (or a documented equivalent) to
   create path-filtered history for each ownership set. Record source commit,
   paths, command/tool version, resulting refs, and exceptions. Keep original
   DAR history untouched.
4. Build/test each destination and verify representative `git log`/`git blame`
   results before removing source copies.
5. Update DAR/example dependency boundaries and compatibility docs, then run
   all acceptance gates.
6. If destination validation fails, retain or restore the source path from the
   frozen commit; do not remove its only working copy.

No irreversible history rewrite is applied to the original DAR repository.

## Milestones

### M0 — Freeze baseline and inventory

- Dependencies: none.
- Deliverables: pinned commit and offline comparison receipts; complete file,
  public import, CLI, docs/script, test-case, and CI ownership inventory.
- Exit: every relevant path has one owner or an explicit retirement decision;
  baseline commands and outputs are recorded.
- Gate: inventory and proposed public API versioning reviewed before any
  destination source transfer.

### M1 — Bootstrap sibling repositories

- Dependencies: M0; T003 records the user-confirmed local paths and API move
  direction. Local staging checkouts can be bootstrapped without remotes, but
  they are not the official sibling repositories until each GitHub remote is
  set up. Git setup has no OCI Build configuration requirement.
- Deliverables: identical Python/Poetry scaffolds, package metadata, lockfiles,
  `.mise.toml`, scripts, docs source layout, CI, and
  lifecycle commands. Use locally built sibling wheels for feature-development
  integration checks; do not introduce sibling path dependencies. Defer
  declared-index/portable-lock verification until after final packaging.
- Exit: both official GitHub remotes are established and clean staging
  checkouts pass build/test/Ruff/Sphinx checks with sibling dependencies
  installed from local wheels. Tool provisioning is explicit and compatibility
  ranges are documented. Declared-index/portable-lock verification remains a
  post-feature package gate.

### M2 — Extract adapter package

- Dependencies: adapter side of M1 passes T005a; examples uses T005b-local for
  installed-wheel acceptance. T005b-index is deferred until after feature
  completion and does not block additive transfers or clean-break development.
  Public API disposition is recorded in T003.
- Deliverables: every `ADAPTERS` row from the approved inventory moved with
  path-filtered history where viable, installed wheel, version metadata, public
  usage docs, and fake-backed DAR invocation coverage. If a row needs a new DAR
  contract, approve and implement that contract in DAR, then verify it through
  a local DAR wheel before completing extraction; final package release follows
  feature completion under M7. Partial extraction does not complete M2.
- Exit: every adapter-owned inventory row has moved with destination tests and
  passes against its supported DAR range without private imports, live endpoint
  calls, or reverse dependency. If a row needs a new DAR contract, M2 stays open
  until that contract is separately approved, implemented, and locally
  wheel-tested before the adapter moves.

### M3 — Extract task workflows

- Dependencies: M0 baseline and T010a for additive floorplan transfer. Fastmail
  acceptance waits for its two approved and locally implemented DAR contracts
  and package
  source reconciliation. Use local sibling wheels for M3 acceptance; declared-
  index/portable-lock verification is deferred until after feature completion.
- Deliverables: path-filtered floorplan and Fastmail packages with task docs,
  tools, scripts, fixtures, focused tests, and accepted redacted evidence.
- Exit: both workflows reproduce their accepted offline behavior from the
  examples repository; no live Fastmail call is required.

### M4 — Base split acceptance

- Dependencies: T005d establishes both official remotes; M2 and M3 destination
  gates pass, including each required DAR
  contract being approved, implemented, and tested through local wheels.
- Deliverables: additive destination copies, isolated lifecycle and focused
  acceptance evidence, complete path/API ownership inventory, and dependency
  direction checks. Retain source copies in DAR for rollback through this gate.
- Exit: both official repositories have GitHub remotes; every
  `ADAPTERS` and `EXAMPLES` row has a usable canonical destination;
  each destination passes local-wheel build/test/lint/docs and focused checks;
  compatibility and provenance evidence is recorded. The declared-index check
  is deferred. No clean-break source deletion has begun.

### M5 — Clean break across all three repositories

- Dependencies: M4 base-split acceptance is recorded.
- Deliverables: DAR removes transferred implementations and stale entry points;
  adapters and examples rewrite their package imports, metadata, lockfiles,
  CI, tests, docs, scripts, and canonical links; shared compatibility and
  release/migration records agree across all repositories.
- Exit: each repository has one canonical owner for every migrated item; DAR
  has no sibling dependency, adapters use only released public DAR APIs, and
  examples use only the declared DAR/adapter distributions. Old import and CLI
  behavior follows the approved versioned migration policy.

### M6 — Final release-readiness verification

- Dependencies: M5.
- Deliverables: final three-repository validation-build/test/docs matrix,
  compatibility evidence, ownership/link audit, and complete provenance
  receipts.
- Exit: every FR-001 through FR-006 criterion is verified and spec, plan, task,
  inventory, and validation artifacts agree. T005d must have established both
  official sibling GitHub remotes;
  final distributable packaging follows this gate; package publication and
  release remain separate authorization gates.

### M7 — Final package build

- Dependencies: M6 acceptance is recorded and no development changes remain.
- Deliverables: final wheel and source distribution for DAR and both siblings,
  built from their accepted repository states after feature development.
- Exit: final package artifacts are recorded against the accepted source
  revisions. Publishing them remains a separate release authorization.

## Verification Strategy

| Requirement | Test/check | Command |
| --- | --- | --- |
| FR-001 dependency direction | Import/dependency graph checks in CI | `poetry run pytest -q` plus explicit reverse-import checks |
| FR-002 ownership and baseline | Inventory audit; source commit, focused offline receipts | See baseline commands below and T001 evidence |
| FR-003 adapter compatibility | Build adapter wheel, install beside DAR wheel in isolated environment, invoke with fake transport | Destination CI install/integration job; command recorded in T006 |
| FR-004 independent build support | Local-wheel installed tests, validation build, pytest, Ruff, docs in each repo; final distributable build after M6; declared-index/lock verification afterward | local sibling wheels; `poetry build`; `poetry run pytest -q`; `poetry run ruff check src tests`; `make -C docs html`; T005b-index |
| FR-005 behavior/history | Destination acceptance tests and representative provenance queries | Focused commands below; `git log`/`git blame` per migrated path family |
| FR-006 clean break | Post-M4 three-repository source/import/metadata/link audit and isolated lifecycle matrix | T014–T018; standard lifecycle commands plus inventory-driven searches |

Pinned-source comparison commands:

```text
poetry run pytest tests/test_transformers_peft_model.py tests/test_qwen25_vl_3b_grpo_converter.py tests/test_dar_authoring_runner.py tests/test_local_model_runners.py -q
poetry run pytest tests/test_fastmail_triage_model.py tests/test_fastmail_triage_report.py tests/test_fastmail_live_probe.py tests/test_fastmail_support_probe_script.py tests/test_dar_authoring_runner.py tests/test_dar_authoring_mcp_tools.py -q
poetry run pytest -q
poetry run ruff check src tests
```

The first command is the already accepted floorplan **source baseline** (160
tests), not a requirement that all 160 tests move into examples. The second
command establishes the Fastmail offline source baseline; the accepted v4
redacted receipt remains its canonical live-behavior evidence. T002 maps each
baseline test case to its owner and defines destination commands. Split mixed
test modules by case ownership: examples receives workflow behavior tests,
while DAR retains generic runner/host contract tests. Record exact source and
destination commands and results in `migration-inventory.md` before any
source transfer. T008 extracts all remaining rows classified `ADAPTERS`; no
model/provider-specific row may be left in DAR solely because it was omitted
from the initial OpenAI-compatible candidate task. New live Fastmail checks remain separately authorized. The
standard clean build/docs commands are run in each new repository after
bootstrap.

## Risks and Mitigations

| Risk | Impact | Trigger | Owner | Mitigation / fallback |
| --- | --- | --- | --- | --- |
| Existing public root imports break | Downstream callers fail after source removal | Adapter names exported from DAR disappear | DAR maintainer | Freeze import/CLI inventory; approve a versioned move and migration guide; defer removal until release boundary is explicit |
| Candidate depends on DAR private symbols | Adapter cannot run against released DAR contract | Isolated wheel test imports private modules | DAR + adapters maintainers | Stop extraction; add/version the smallest DAR public contract in a separate approved slice |
| History filter loses provenance | Authors or useful path history disappear | Filtered repo fails log/blame checks | Migration owner | Pin tool/version and paths; retain original repo; record exceptions and provenance alternative |
| New repo build is not reproducible | Users/CI rely on global tools | Clean install command missing `vaguely-literate` or another executable | Repo maintainer | Declare dependency or pin a versioned CI/toolchain; validate in clean environment |
| Workflow acceptance regresses | Floorplan or Fastmail no longer reproduces | Focused offline tests/evidence differ | Examples maintainer | Gate deletion on accepted baseline parity; restore from pinned source if destination fails |
| Repository locations are wrong | Files land outside sibling destinations | Local staging paths or official remote ownership are wrong | Migration owner | Use the user-confirmed local paths; confirm official GitHub remote ownership before treating either sibling as established |

## Rejected Alternatives

- Keep both adapters and workflows in DAR: rejected because it preserves the
  model/task-specific coupling the approved split is meant to remove.
- Move generic runners or protocol enforcement into adapters: rejected because
  it would make host policy adapter-owned and reverse the dependency boundary.
- Copy files without history: rejected because useful implementation
  provenance is an explicit requirement.
- Add a DAR shim importing the adapter package: rejected because it makes DAR
  depend on a sibling and violates FR-001.
- Require a new plugin ABI before extracting any adapter: rejected for the
  selected direct BYOM candidate; the public protocol path is already released.
  Any candidate that cannot pass the public-wheel invocation gate remains in
  DAR until its required contract is approved, implemented, and verified using
  a local DAR wheel. Final DAR package release follows feature completion.

## Plan Approval

- Status: approved
- Notes: the user approved this plan on 2026-11-26 and approved the task list
  separately. The user later directed local sibling creation without remotes and
  authorized the split; T003 records versioned API moves, with public removal
  gated on destination acceptance and an explicit release boundary. On
  2026-11-27, the user directed that the post-base-split clean break be tracked
  across DAR, adapters, and examples; M4 now gates base-split acceptance, M5
  tracks the three-repository clean break, and M6 verifies release readiness.
