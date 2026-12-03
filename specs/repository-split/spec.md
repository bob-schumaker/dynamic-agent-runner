<!-- rumdl-disable MD013 -->

# Sibling Repository Split Specification

## Metadata

- Feature slug: `repository-split`
- Mode: `guided`
- Artifact type: feature specification
- Status: approved
- Date: 2026-11-21
- Owner: dynamic-agent-runner maintainers
- Discovery and confirmed component manifest: [`discovery.md`](discovery.md)
- Related: [`model-execution-plugin-interface`](../model-execution-plugin-interface/spec.md)
- Related: [`local-model-runner-interface`](../local-model-runner-interface/spec.md)
- Related: [`fastmail-inbox-triage`](../fastmail-inbox-triage/spec.md)
- Related: [`multimodal-model-runner-protocol`](../multimodal-model-runner-protocol/spec.md)

## Objective

Split reusable model/provider integrations and task-specific workflow experiments
out of `dynamic-agent-runner` into two sibling repositories:

- `dynamic-agent-adapters` for adapter implementations that use DAR's reusable
  base structures and public extension contracts.
- `dynamic-agent-examples` for runnable, task-specific workflows and experiments,
  including the floorplan and Fastmail work.

Keep `dynamic-agent-runner` focused on the generic agent runtime, stable public
contracts, host policy, and reusable execution infrastructure. The split must
let model and workflow content evolve without requiring DAR source changes for
each new model revision or task experiment.

## Users and outcomes

- DAR users install only the runtime capabilities they need.
- Adapter authors can publish model/provider integrations against versioned DAR
  interfaces without adding model-specific branches to DAR.
- Example users can install and run complete task workflows without importing
  task-specific code from DAR's core package.
- DAR maintainers can change generic runtime behavior without carrying workflow
  prompts, model-specific glue, or experiment-only probes in the core repository.

## Repository ownership

### `dynamic-agent-runner`

DAR remains authoritative for generic runtime behavior and the public contracts
used by integrations. This includes the workflow runner, stable adapter
protocols, capability and execution-contract admission, verified model-material
handling, host-issued resource/lifecycle controls, sealed input boundaries,
tracing, and normalized results.

DAR retains generic backends and contract/conformance tests that prove those
public boundaries. It must not depend on or import either sibling repository.
Generic interfaces and runner infrastructure do not move merely because an
example currently uses them.

### `dynamic-agent-adapters`

This repository owns reusable implementations specific to a model family,
checkpoint/runtime combination, or external model provider, provided they
conform to DAR's public structures. An adapter may translate between a model's
native request/response shape and a DAR protocol. It must not own task-specific
workflow prompts, business rules, tools, or output validation.

Model weights are not adapter source artifacts. A model/workflow declaration
owns its immutable material references and hashes. A new compatible model or
LoRA revision must be registerable through material data without requiring a
DAR source release. A new execution behavior may require a new adapter release
or a new DAR-owned public contract, depending on which boundary changes.

The repository must declare the DAR API versions it supports. Adapter
registration and execution remain host-controlled; installing an adapter must
not grant workflow packages permission to load arbitrary code, access host
paths/secrets/network, or bypass DAR resource and lifecycle policy.

### `dynamic-agent-examples`

This repository owns task-specific workflow packages and experiments, including
their designs, graphs, runtime manifests, task-local tools, scripts, probes,
fixtures, tests, and authored documentation. The floorplan and Fastmail
experiments move here with the evidence needed to reproduce their current
acceptance results.

Examples may depend on DAR and, when needed, `dynamic-agent-adapters`. Neither
DAR nor the adapters repository may depend on examples. An example must not
require a workflow-specific branch or model catalog entry in DAR when the
existing public interfaces express its needs.

## Functional requirements

### FR-001: Directional repository dependencies

The split must establish these dependency directions:

```text
dynamic-agent-examples ──> dynamic-agent-adapters ──> dynamic-agent-runner
             └──────────────────────> dynamic-agent-runner
```

Acceptance criteria:

- DAR builds and runs without installing either sibling repository.
- Adapters install against a declared supported DAR version range and do not
  import DAR private modules.
- Examples declare their DAR and optional adapter dependencies and install
  without copying implementation code into DAR.
- CI rejects dependency cycles and imports in the reverse direction: DAR must
  not import adapters/examples, and adapters must not import examples.

### FR-002: Explicit ownership inventory

Before moving code, the migration plan must classify every relevant source,
fixture, test, script, and authored document as `DAR`, `ADAPTERS`, `EXAMPLES`,
or `retire`, with a brief reason. The inventory must include at least:

- model/provider-specific integrations currently under
  `src/dynamic_agent_runner/` and `src/dynamic_agent_runner/workflow_host/`;
- floorplan assets under
  `tests/fixtures/natural-language-workflow-authoring/floorplan-svg/`, the
  floorplan probe module/script, and associated tests;
- Fastmail-specific modules, probes/scripts, fixture data, workflow docs, and
  tests; and
- generic protocols, runners, host controls, and conformance tests that remain
  in DAR.

Acceptance criteria:

- Every migrated implementation has one owner after the split.
- Every path or symbol classified as `ADAPTERS` in the approved migration
  inventory is transferred to `dynamic-agent-adapters` before the split is
  declared complete. If an adapter needs a new DAR contract, keep its source in
  DAR until that contract is approved, implemented, and verified through local
  wheels; package release follows feature completion.
- DAR retains tests for its public contracts without retaining copied
  task-specific workflow implementations.
- Task-specific specifications and acceptance evidence travel with the example
  they govern or link to their new canonical location.
- The floorplan and Fastmail acceptance behaviors remain reproducible from the
  examples repository using documented setup.
- Before extraction, the migration plan pins the source commit and records the
  exact offline test commands and canonical evidence used as the comparison
  baseline. Use the Fastmail v4 receipt in
  [`fastmail-inbox-triage/validation.md`](../fastmail-inbox-triage/validation.md)
  and the floorplan baseline in
  [`multimodal-model-runner-protocol/validation.md`](../multimodal-model-runner-protocol/validation.md)
  unless newer accepted evidence supersedes them. Any new live Fastmail check
  requires separate explicit authorization; ordinary migration validation must
  use offline tests and already accepted redacted evidence.

### FR-003: Public adapter compatibility

Adapters must use public DAR interfaces, not private imports or copied DAR
internals. DAR must provide enough stable protocol and registration surface for
an external adapter package to be selected by a host without a model-specific
branch in DAR. During feature development, verify new DAR contracts through
local wheels; finalize published compatibility after feature completion.

Acceptance criteria:

- Each moved adapter is installed and invoked through a documented public DAR
  seam using fake model/provider dependencies in automated tests. The
  installed-wheel check fails before the adapter implementation is transferred
  and passes before its source implementation is removed from DAR.
- A DAR contract change is made in DAR first, versioned, and then consumed by
  adapters through local wheels during development and an explicit published
  compatibility range after final packaging.
- An adapter package cannot define or override DAR's material verification,
  generation limits, approval, isolation, tracing, or result-shaping policy.
- A new weight or PEFT revision conforming to an existing supported execution
  contract changes its material declaration/lock, not DAR source code.
- A genuinely new execution behavior is handled by the approved DAR extension
  contract or a host-installed adapter integration; it is not activated by
  model metadata alone.
- Before adapter extraction, the migration plan names at least one candidate,
  its released public DAR contract and host selection path, and a fake-backed
  installation/invocation check. If no candidate fits an existing released
  seam, that adapter slice waits for the required DAR contract and must not
  satisfy this criterion by moving generic runner infrastructure.

### FR-004: Independent repository release and validation

Each repository must be independently buildable, testable, lintable, and
releasable, with a documented compatibility relationship to its dependencies.
Both sibling repositories must follow the same baseline structure and build
support modeled on DAR's current Python/Poetry conventions.

Acceptance criteria:

- Both repositories have the same standard top-level project scaffolding:
  `pyproject.toml`, lock file, `.mise.toml`, `README.md`, `src/` (for
  importable Python packages), `tests/`, `scripts/`, `docs/files/`, generated
  `docs/source/`, and CI configuration. Domain
  content may live in repo-specific directories such as `examples/` without
  changing the shared scaffolding. Both repositories are Python packages;
  reusable Python modules live in `src/`, while task workflow assets may live
  under `examples/`.
- Both use Poetry and expose the same standard lifecycle commands for install,
  build/package, pytest, Ruff, and Sphinx documentation generation. They follow
  DAR's current Python compatibility range unless a dependency requires a
  narrower range, which must be documented and covered by the compatibility
  matrix.
- The documented baseline commands are:

  ```text
  poetry install --with dev --with docs
  poetry build
  poetry run pytest -q
  poetry run ruff check src tests
  make -C docs html
  ```

- Every executable needed by those commands is installed from declared project
  dependencies or an explicit, versioned CI/toolchain setup. A clean install
  must not depend on an undeclared command already present on a developer's
  `PATH`; if a Sphinx source transformer such as `vaguely-literate` is used, its
  provisioning is explicit.
- GitHub remotes establish official repository status; Git setup has no OCI
  Build configuration requirement. Use locally built sibling wheels for all
  sibling-to-sibling development and acceptance checks; do not add sibling path dependencies.
  Build final distributable packages only after development and acceptance
  gates are complete. Declared-index/portable-lock verification follows final
  packaging; package publication remains a separate release action.
- Each sibling is considered an official repository once its GitHub remote is
  set up. Local staging work may proceed before this gate.
- Each repository has its own package metadata and release/version policy.
- The compatibility matrix covers supported DAR versions and adapter versions
  used by examples.
- Unit tests use fake model and service boundaries; no live model, Hugging Face,
  Fastmail, Marimo, or external tool call is required for ordinary CI.
- Migration tests verify both import/install behavior and the preserved
  Fastmail/floorplan workflow contracts.

### FR-005: Staged behavior-preserving migration

The implementation plan must stage the split so code is not removed from DAR
before its destination is usable.

Acceptance criteria:

- The destination repositories and their public dependency metadata are
  established before source removal.
- Each destination receives path-filtered Git history for its moved files,
  preserving commit authors, dates, and messages while excluding unrelated DAR
  changes. Rewritten commit hashes are acceptable; the original DAR history
  remains intact.
- If a file's history cannot be separated safely, the migration records the
  affected paths, why filtering was not viable, and the provenance alternative.
- Known imports, scripts, fixtures, CI jobs, docs links, and test references are
  updated to their new owners.
- The inventory identifies public Python imports, CLI commands, and documented
  script entry points affected by relocation. For each, it records whether the
  entry point remains in DAR, gains a compatibility bridge, moves with a
  versioned migration, or is retired with an explicit breaking-change policy.
- Removal from DAR occurs only after destination tests and example acceptance
  checks pass.
- The final inventory has no unowned or duplicate implementation files.
- Representative `git log` and `git blame` queries in each destination confirm
  that migrated paths retain useful provenance; documented exceptions match
  the migration record.

### FR-006: Post-base-split clean break

The split has two explicit stages. The **base split** additively transfers the
approved ownership inventory, establishes independently buildable sibling
repositories, and proves destination acceptance while the source copies remain
available for rollback. The **clean break** starts only after the base-split
acceptance gate passes. It removes duplicate ownership and updates all three
repositories so each presents and consumes the new ownership boundaries as
canonical.

Acceptance criteria:

- No source removal or breaking import/CLI change begins before the base-split
  acceptance gate records that every inventory row has a destination, every
  required DAR contract is approved, implemented, and locally wheel-tested,
  and each destination passes local-wheel development and focused acceptance
  checks.
- DAR removes transferred implementation, task-specific code, duplicate tests
  and fixtures, stale exports, CLI paths, dependencies, CI references, and
  authored documentation only where the inventory assigns those items to a
  sibling. Generic contracts, host policy, and conformance tests remain in DAR.
- `dynamic-agent-adapters` updates package exports/imports, package metadata,
  supported DAR ranges, lockfile, CI compatibility matrix, user documentation,
  and release/migration notes to use DAR's released public API and its own
  canonical package paths. It contains no copied DAR-owned implementation or
  stale instructions for importing moved APIs from DAR.
- `dynamic-agent-examples` updates package imports, metadata, lockfile, optional
  adapter dependency, scripts/entry points, CI, tests, fixtures, docs, and
  workflow/spec links to use the canonical examples and adapter packages. It
  contains no copied DAR-owned implementation or stale instructions for using
  task-specific features from DAR.
- The cross-repository compatibility matrix, repository indexes, canonical
  links, release notes, and migration inventory agree on package names,
  supported version ranges, ownership, and old-entry-point disposition.
- Each repository builds and tests without undeclared sibling source paths;
  DAR installs without either sibling, adapters install beside a supported
  released DAR, and examples install from declared package versions.
- The final audit finds no stale imports, dependency edges, duplicate
  implementation, task-specific DAR dispatch, broken documentation links, or
  unrecorded API/CLI break.

The official split requires both sibling GitHub remotes to be established.
Local staging checkouts and wheel-based integration checks may precede that
setup. Git setup has no OCI Build configuration requirement. Package
publication and release remain separate explicitly authorized work.

## Migration invariants

- Move task semantics out of DAR; keep generic execution and policy controls in
  DAR.
- Do not make DAR install or discover sibling repositories implicitly.
- Keep model artifact identity and integrity verification in the locked
  material declaration. Remove source-level model catalogs only where the
  supported public contract makes that possible.
- Do not broaden adapter loading to arbitrary code from workflow packages or
  model repositories.
- Preserve existing user-facing package IDs and behavior unless a separate
  migration decision explicitly versions them.
- Follow the repository rule that implementation slices write/update focused
  tests first, observe expected failures, then implement and rerun tests.

## Out of scope

- Publishing sibling packages or deploying OCI Build jobs without explicit
  release authorization.
- Implementing the model-execution plugin ABI itself; that remains governed by
  [`model-execution-plugin-interface`](../model-execution-plugin-interface/spec.md)
  and must be reconciled with this split before adapter execution depends on it.
- Moving generic Transformers/PEFT, llama.cpp, MLX, OpenAI, MCP, OAuth, or
  workflow-host infrastructure solely because an example uses it.
- Adding new model families or task workflows beyond proving the repository
  boundaries and migrating the existing floorplan/Fastmail examples.
- Rewriting the adapters or examples as one monorepo or introducing a shared
  fourth repository.

## Inline validation checklist

- [ ] Every moved file is covered by the approved ownership inventory.
- [ ] Import/dependency graph has only the declared direction.
- [ ] Each repo builds and its focused tests pass in isolation.
- [ ] DAR tests validate public adapter contracts without depending on sibling
  repositories.
- [ ] Adapter integration tests exercise registration and normalized results
  with fakes.
- [ ] Floorplan and Fastmail examples reproduce their current offline and
  authorized acceptance behavior from the examples repo.
- [ ] Model/material revision changes within a supported contract do not require
  a DAR source change.
- [ ] Docs and specs point to the canonical owning repository; generated docs
  are regenerated from authored sources.
- [ ] Base-split acceptance is recorded before any clean-break removal begins.
- [ ] DAR, adapters, and examples each pass their post-base-split rewrite and
  ownership audit; compatibility and old-entry-point policies are documented.

## Implementation handoff

This spec establishes the outcome and ownership boundaries. The plan and task
list are approved; T003 records the user-confirmed local sibling paths and
versioned API move direction. The local checkouts are staging only until each
remote is established. Git setup has no OCI Build configuration
requirement. Package publication is separate. The approved task list now distinguishes additive base-split
acceptance from post-base-split clean-break work across all three repositories.
The remaining migration follows the pinned inventory, history strategy,
package/API ranges, adapter candidate seam, and staged validation gates.
Fastmail extraction waits for the separately approved and released DAR
host semantic MCP binding and model-adapter composition contracts. Implementation
remains TDD-first under the repository rules.
