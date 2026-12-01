<!-- rumdl-disable MD013 -->

# Repository Split Readiness Review

## Scope

Reviewed `spec.md` for readiness to create implementation planning artifacts.
The spec is guided-mode and was approved by the user on 2026-11-23.

## Council

The architecture triad (Aristotle, Ada, Feynman) reviewed the spec independently,
then challenged one another's findings. They agreed the split is suitable for
migration planning, but not ready for implementation approval. The migration
plan must name a specific adapter candidate and released DAR seam, identify
how a fake-backed install and invocation will prove it, and pin offline
comparison commands and accepted evidence for Fastmail and floorplan.

Aristotle and Ada questioned whether current extension seams support an
adapter migration; Feynman pointed to the receiver-installed runner extension
in `local-model-runner-interface`. The evidence does not settle whether that
seam fits a concrete candidate, so the spec now requires the plan to decide and
demonstrate it. Council also called for a public import and entry-point
inventory. No reviewer supported moving code before these planning gates.

The deliberation used separate subagent conversations and a challenge round.
Host instruction-context independence was not verified. No external Council
backend was used.

## Ponytail review

**What this change does:** The spec now defines the two-repository ownership
split and shared Python/Poetry build baseline. The plan and tasks turn that
outcome into staged migration gates, including adapter extraction, workflow
transfers, history preservation, and compatibility validation.

**Should fix — resolved:** The first plan/task draft only scheduled the
OpenAI-compatible adapter, leaving other reusable provider adapters uncovered.
The plan now requires every approved `ADAPTERS` inventory row to move; a row
that needs a new DAR contract stays in DAR until that contract is separately
approved and released, and the adapter milestone stays open until the row
moves. T008 names the current Apple, llama.cpp, and MLX wrapper candidates and
keeps generic runner behavior in DAR. Partial extraction cannot be reported
complete.

Council's plan/task review used an independent first pass and challenge round
with Aristotle, Ada, and Feynman. They found and agreed on three defects: source
transfer could bypass the baseline gate, DAR cleanup could bypass the adapter
compatibility matrix, and the floorplan task required all 160 mixed source tests
to run in examples. The plan now distinguishes source baseline from destination
checks, maps test cases by owner, makes transfer tasks depend on the approved
baseline/inventory, and gates DAR cleanup on T009 plus both examples acceptance
gates. After the corrections and M2 expansion, all three reviewers reported no
remaining concrete approval blocker and recommended the user plan/task gate.

No code or tests were run. This is an SDD artifact review; migration commands,
wheel installation, and workflow acceptance remain execution gates.

Verdict: Ship.

## Changes made

- Promoted the spec to guided mode because plan and task approval gates are
  required before implementation.
- Added pinned offline migration baselines, an adapter seam and candidate gate,
  public-entry-point disposition, and explicit build-tool provisioning.
- Clarified that both sibling repositories use Python package scaffolding.
- Recorded the user approval and created draft plan, tasks, and decision log.
- Council (Aristotle, Ada, Feynman) reviewed the plan/tasks independently and
  in a challenge round; all three found the corrected drafts ready for the user
  approval gate.
- Ponytail found the missing coverage for remaining provider adapters; T008 now
  covers every adapter-owned inventory row and names the current candidates.

## Prior readiness decision

At the time of this review, the spec was approved and the draft plan and task
list were ready for user approval, not implementation-ready. The plan proposed
versioned moves for adapter-owned public exports and required the owner to
confirm exact release policy, remotes, and checkout paths in T003. No source was
moved and no tests were run in that review turn.

## Plan readiness review (2026-11-26)

### Council

Aristotle, Ada, and Feynman reviewed the draft plan against the approved spec
and task list independently, then challenged the findings. The initial wording
made the installed-wheel invocation sound like a pre-implementation success
gate, while T006 requires the check to fail before extraction and pass before
source removal. Ada and Feynman flagged the circular reading; Aristotle
initially considered the task sequence sufficient, then agreed the plan should
state the RED-before-extraction and GREEN-before-removal sequence explicitly.
The plan now says so.

The Council also identified an M2 deliverable/exit mismatch: the deliverable
allowed an adapter row to remain behind a future DAR contract while the exit
required every row to move. The deliverable now matches the strict exit rule: a
row requiring a new DAR contract must wait for its separate approval and
release, and partial extraction does not complete M2. No other concrete
approval blocker remained.

### Ponytail review

**What this change does:** The plan stages the split into baseline and
inventory, repository bootstrap, adapter and workflow transfers, DAR cleanup,
and release verification. It defines build, compatibility, offline behavior,
and provenance gates.

**Should fix — resolved:** The adapter invocation gate had ambiguous timing,
and M2's deliverables could be read as allowing a deferred row despite its
all-rows exit criterion. The plan now requires an expected failure before
extraction, a passing installed-wheel check before source removal, and
completion of every adapter-owned inventory row before M2 closes.

Verdict: Ship.

Not checked: No source migration, wheel build, repository bootstrap, or tests
were run; these remain implementation gates.

### Readiness decision

At that point, the reviewed plan and derived task list were ready for user
approval. They remained drafts and were not implementation-ready until the
user approved the plan/task gate. No source was moved and no tests were run in
that review turn.

## Corpus synchronization (2026-11-26)

Updated the approved spec's FR-002/FR-003 criteria to make explicit that every
inventory row classified `ADAPTERS` must move before the split is complete, and
that each adapter's fake-backed installed-wheel check must fail before transfer
and pass before DAR source removal. Synchronized T006–T008, the decision log,
and the `specs/README.md` summary with those criteria. An adapter needing a new
DAR contract remains in DAR until that contract is approved and released; the
adapter migration remains incomplete until it moves. These edits clarify the
approved ownership and staging requirements; they do not change repository
scope or grant approval for the then-draft plan and task list.

## Task-list readiness review (2026-11-26)

### Council

The architecture triad (Aristotle, Ada, Feynman) reviewed the task list against
the approved spec and plan in separate first-pass briefs, then challenged the
findings. All three found a sequencing contradiction: T011 required floorplan
behavior to be absent from DAR even though T014 owns removal and cannot start
until T011 and T013 pass. T011 now proves destination acceptance while keeping
the source copy; T014 owns the DAR-absence check after the M4 gate.

The task prerequisites also called the approved plan draft; that status now
matches the user's 2026-11-26 approval. Ada questioned whether T004 explicitly
proved that adapter CI rejects an adapters-to-examples dependency/import.
Aristotle and Feynman read T004's “each repo's dependency direction” as already
assigning that check, while agreeing its evidence could be clearer. T004 now
includes a temporary negative fixture for that forbidden edge. The Council
found no remaining task-graph blocker after these corrections.

The three councillors ran as fresh subagents with conversation-history-isolated
briefs. They read repository instructions; host-level instruction-context
independence was not verified. No external backend was used.

### Ponytail review

**What this change does:** The task list turns the approved split plan into
ordered work for baseline capture, repository setup, adapter and workflow
transfers, DAR cleanup, and final provenance checks. Each task names its owner,
inputs, dependencies, and verification evidence.

**Should fix — resolved:** T011's completion condition required source removal
before the T013/T014 cleanup gate; it now verifies the destination and retains
the DAR copy until T014. T004 now tests rejection of the forbidden
adapters-to-examples edge, the stale plan approval state is corrected, and the
then-numbered final-validation task (now T018 after the 2026-11-27 amendment)
records the required history-filter provenance fields.

Verdict: Ship.

Not checked: No tests, wheel builds, repository creation, or source migration
were run; these remain execution tasks.

### Readiness decision

At the 2026-11-26 readiness-review cutoff, the user had approved the task list
and plan; T003 was complete based on user-directed local destinations, accepted
baseline/inventory, and versioned API move direction. No source transfer had
occurred at that historical cutoff.

## Execution update (2026-11-26)

The user updated the Poetry environment after the first clean-snapshot baseline
could not collect tests. At the pinned source commit, the refreshed focused
DAR/model suite passed with 162 tests; the Fastmail-focused suite passed with
97 tests; Ruff passed. The full suite completed with 3164 passed, one skipped,
seven deselected, and one failure in the unrelated
`test_classification_manifest_covers_every_source_input_and_mapped_output`
Agent Engineering plugin test because its classification manifest is stale.
The exact commands and outputs are in `migration-inventory.md`.

T002 records path, symbol, test-ID, public-import, command, documentation,
manual experiment, and DMS evidence dispositions. T003 found two DAR contract
gaps for Fastmail and one test-only floorplan issue. The two Fastmail feature
specs are now drafted; floorplan tests will use existing public host APIs.
The accepted Fastmail v4 package bytes remain unavailable.

## Local bootstrap update (2026-11-26)

T003 is complete. The user directed local sibling repositories at
`../dynamic-agent-adapters` and `../dynamic-agent-examples`, without remotes, and
accepted versioned API moves. Both local staging checkouts are initialized on
`main`; they do not count as official sibling repositories until their remotes
and OCI Build connections are established.

T004 scaffold checker and negative dependency-direction tests were implemented
TDD-first in DAR. `poetry run pytest tests/test_repo_scaffold.py -q` passed (10);
Ruff and `git diff --check` passed. The adapter repository now has matching
Poetry/package/docs/CI scaffolding and passed install, build, pytest (11), Ruff,
scaffold check, Sphinx, Poetry metadata, and whitespace checks on Python 3.13.18.

The examples scaffold has matching files, source package, workflow directory,
README, docs, and CI. `poetry build`, Ruff, and the scaffold checker pass. Its
`poetry install --with dev --with docs` is blocked because the declared optional
`dynamic-agent-adapters >=0.1.0,<0.2.0` package has not been published to either
configured index. Consequently pytest and Sphinx are not yet installed in its
venv; the lockfile and full clean-install gate remain open until an adapter
artifact is available. No remote or publication was attempted. No adapter or
workflow source has moved yet.

## Adapter extraction update (2026-11-26)

T004 is complete. The shared checker rejects missing scaffold files/commands and
adapters-to-examples dependency/imports using static metadata/AST checks. Its
10 focused DAR tests passed; both siblings include the checker and CI invocation.

T005a passed in `dynamic-agent-adapters` on Python 3.13.18:
`poetry install --with dev --with docs`, `poetry build`, `poetry run pytest -q`
(11 at scaffold stage), `poetry run ruff check src tests`, `make -C docs html`,
`poetry run python scripts/check_repo_scaffold.py`, `poetry check`, and
`git diff --check` all passed.

T005b is partial in `dynamic-agent-examples`: `poetry build`, Ruff, and the
scaffold checker passed. `poetry install --with dev --with docs` failed because
`dynamic-agent-adapters >=0.1.0,<0.2.0` cannot be resolved: both configured
index lookups returned authorization errors. This also prevents pytest/Sphinx
from being installed and leaves the lockfile/full install gate open. No sibling path dependency or publication was used.

On 2026-11-27, `poetry install --with dev --with docs` was retried from the
examples checkout. It again failed while resolving
`dynamic-agent-adapters>=0.1.0,<0.2.0`: both configured Artifactory indexes
returned authorization errors. No lockfile was generated and no local path
dependency was substituted.

For T006, `poetry run pytest tests/test_openai_compatible_distribution.py -q`
failed before transfer with two `ModuleNotFoundError` results for the absent
adapter module. After T007, the adapter wheel was built and installed with
`pip install --no-deps` into the Poetry environment containing released DAR
0.1.28. The import resolved to
`.venv/lib/python3.13/site-packages/dynamic_agent_adapters/openai_compatible_external.py`.
The sync/async fake-transport façade tests and existing adapter regression tests
passed (15 focused); the full destination suite passed (26). Ruff, Poetry build,
`poetry check`, scaffold validation, warning-clean Sphinx, `git diff --check`,
`git log`, and `git blame` passed. The transferred history retains
`Add OpenAI-compatible external adapter` and its original author/date. No live
endpoint calls ran. The DAR implementation remains pending T014's removal gate.

## Floorplan transfer update (2026-11-26)

T010a observed RED before code transfer: the examples test import failed with
`ModuleNotFoundError: dynamic_agent_examples.floorplan`. The floorplan probe,
operator-only script, fixture assets, and focused tests were then transferred to
`dynamic-agent-examples`. The examples tests no longer import DAR's private
`_dar_owned_transformers_generation_bindings` or patch the private input
converter validator; they compose public DAR types/constants and assert the
public rejection behavior.

Focused examples tests ran against the DAR 3.14 environment with `PYTHONPATH`
pointed at the sibling `src/` and `tests/`: an earlier run passed 23 and skipped
the sandbox-platform-specific case. A fresh run on 2026-11-27 passed all 24
tests against the examples sources using DAR's Poetry environment. The
examples' own `poetry run pytest ...` still reports `Command not found: pytest`
because its environment cannot be installed. Ruff passed. Sphinx built
warning-free using the adapters repo's installed Sphinx, and `git diff --check`
passed. This does not satisfy the examples Poetry lifecycle gate: dependency
lookup still returns authorization errors, so its isolated test environment and
lockfile remain unavailable.

To verify the distribution boundary despite that index failure, DAR's Python
3.14 test process installed the locally built examples 0.1.0 and adapters 0.1.0
wheels alongside the released DAR 0.1.28 wheel in a temporary target directory.
All three package imports resolved from that target; the four floorplan test
files passed 24/24. This proves installed-wheel behavior against the released
DAR contract, but does not replace the examples Poetry lifecycle gate.

The path-filtered examples history preserves the probe and fixture commits. The
source copy remains in DAR until T014; Fastmail transfer remains pending its two
DAR contracts and accepted package source/reconciliation.

## Examples install and Fastmail source recheck (2026-11-27)

Retrying `poetry install --with dev --with docs` in `dynamic-agent-examples`
still fails dependency resolution because both configured Artifactory indexes
return authorization errors for `dynamic-agent-adapters`. The checkout has no
`poetry.lock`; `poetry run pytest` therefore reports `Command not found: pytest`.
The package itself still builds and `poetry check` passes. The examples scaffold
checker correctly reports the missing lockfile.

A read-only search of the available Personal/Repos workspaces, temporary files,
and all paths reachable from the DAR Git refs found no source package matching
the accepted Fastmail v4 name/digest; only specs, probes, and redacted/synthetic
fixtures are present. Do not recreate the accepted bytes from the digest.
Fastmail acceptance remains gated on recovering the owner-held package or
authoring an explicitly new package identity after the DAR contract work.

The active-goal retry on 2026-11-27 ran with Poetry 2.5.2 from the examples
checkout. `poetry install --with dev --with docs` still stops during dependency
resolution; this attempt reported that all configured connections to
`artifactory.oci.oraclecorp.com` failed. No lockfile was generated. This
confirms the M1 gate is still blocked by unavailable configured package
indexes, even though this retry surfaced a connection failure rather than the
earlier authorization response. The optional adapter extra remains declared;
no local path dependency or publication was substituted.

The same examples environment then ran the remaining available M1 checks:
`poetry run pytest -q` failed because `pytest` is not installed;
`poetry run ruff check src tests` passed; `make -C docs html` failed because
`sphinx-build` is not installed; and
`poetry run python scripts/check_repo_scaffold.py` correctly failed because
`poetry.lock` is absent. These are consequences of the unresolved clean install,
not independent test failures. The M1 lifecycle gate remains open.

After the goal was reactivated, `poetry install --with dev --with docs` was
retried in `dynamic-agent-examples` with Poetry 2.5.2. Both configured sources,
`global-release-pypi` and `global-dev-pypi`, now returned authorization errors
for `dynamic-agent-adapters>=0.1.0,<0.2.0`. Resolution stopped before writing a
lockfile. This supersedes the immediately preceding connection-failure result:
the index endpoint is reachable, but the current credentials do not authorize
this package lookup. No path dependency or publication was used.

## DAR contract source traces (2026-11-27)

Read-only source tracing updated the three draft contract specs. The MLX
wrapper reaches private adapter fields and private platform/codec helpers; the
proposed seam is immutable external metadata plus bounded, redacted health,
while invocation-time checks stay in DAR. `LocalModelRunnerCatalog` already
admits host-supplied factories, but profile creation/loading still uses a fixed
adapter allowlist, and the legacy preparation catalog keys recipes by exact
model/adapter/runner IDs. The updated proposal makes runner registration
metadata DAR-internal and lets clients name a model composition pattern such
as base plus LoRA, along with local paths or Hugging Face repository IDs. DAR
chooses a compatible loader/runner and derives source closure/revisions/digests
internally.
The ordinary path has no separate per-model registration or approval gate;
deployment-level restrictions remain optional policy. The user selected a
host-bound content-addressed store for local material, with no remote
materialization or substitution. The client request shape and directory
enumeration policy were approved on 2026-11-29. Model-composition
implementation and focused local-wheel validation remain open.
Generic MCP bindings already
revalidate the reviewed tool and dispatch read-only calls; Fastmail's semantic
mapping is a separate profile-ID branch. Its proposed seam registers bounded
argument/result callbacks against reviewed binding/tool identity and keeps the
MCP client and dispatcher private. These are source-based proposals, not
approved APIs; no implementation or live model/MCP call was made. The feature
specs list the specific tests and behavior needed before release.

## Decision adapter transfer update (2026-11-26)

T008a first added destination tests with imports redirected to
`dynamic_agent_adapters.decision_adapters`; before moving implementation, the
focused pytest command produced six collection errors for the missing package
modules. After transferring the six modules, the focused fake-only suites passed
110 tests. The adapter wheel was rebuilt and installed beside DAR 0.1.28; full
`poetry run pytest -q` passed 136 tests. `poetry run ruff check src tests scripts`,
`poetry build`, warning-clean Sphinx, scaffold checker, `poetry check`, and
`git diff --check` all passed. The import resolved under
`.venv/lib/python3.13/site-packages/dynamic_agent_adapters/decision_adapters/`.

Filtered history retains original module commits, including Jev-Style
`e36a278`, Julia/Kev/Laya/Von `f8add08`, and LiteLLM `23a143f`; `git blame` on
Jev-Style lines 1–20 maps to its original author/date. No live model/provider
call ran. The mixed native wrapper factories and MLX external wrapper remain
open under T008b2.

The MLX inspection proposal was approved on 2026-11-28 and implemented in DAR
source. The adapter sibling now contains sync/async MLX external wrappers that
build their descriptors from DAR's public metadata record and delegate health
to DAR's public probe. It has fake-backend facade coverage, public exports, and
updated migration/docs text. The current released DAR 0.1.28 wheel lacks the
new helpers, so destination tests remain unrun until T013/T019's local-wheel
stage; no package build has been started.

Adapter sibling evidence: its source imports the metadata/probe functions only
when an MLX external wrapper is constructed, so importing the package continues
to work against DAR 0.1.28. `poetry run pytest tests/test_package.py -q` passed;
`PYTHONPATH=src poetry run pytest -q -k 'not
mlx_wrappers_use_public_dar_metadata_and_health_helpers'` passed 190 tests with
the one new MLX wrapper test deselected; Ruff, Sphinx, and `git diff --check`
passed. This initial source-only result was superseded by the installed local
validation-wheel run recorded below.

## T008b1 native wrapper extraction (2026-11-26)

The DAR regression test import was redirected to the destination module before
implementation transfer; the expected RED was a collection-time
`ModuleNotFoundError` for `dynamic_agent_adapters.native_external`. The adapter
repo now exports Apple Foundation Models and llama.cpp external wrapper
factories from that module. The wrappers consume public DAR native adapter,
configuration, preflight, fingerprint, descriptor, timeout, and external-facade
APIs; DAR's original factories remain in place until T014.

`dynamic-agent-adapters` passed `poetry install --only dev,docs`, `poetry build`,
`poetry run pytest -q` (140 passed), `poetry run ruff check src tests scripts`,
`make -C docs html` (warning-clean), and the scaffold checker. The built wheel
was force-installed with `pip install --no-deps`; the four native-wrapper tests
passed from `site-packages`, and the import path confirmed the installed wheel.
`git diff --check` passed. No live Apple SDK, llama.cpp model, or provider was
used. Mixed-source provenance was checked with `git log -L` for the Apple
factory (commit `29d49796`) and llama.cpp factory (commit `7f348318`); no
standalone filtered path history is claimed for these extracted functions.

MLX wrapper extraction remains open: `_ensure_supported_platform` and
`_backend_supports_tool_codec` are DAR-private, and `_mlx_health` inspects
internal state. Draft `specs/mlx-external-adapter-inspection/spec.md` captures
the missing public contract.

## Post-base-split clean-break scope amendment (2026-11-27)

Per user direction, the approved split now distinguishes the additive base
split from the later official clean break. `spec.md` adds FR-006 and defines the
M4 acceptance gate; `plan.md` and `tasks.md` place all deletion and canonical
rewrite work after that gate. T014 covers DAR removals and consumer updates,
T015 covers the adapters repo rewrite, T016 covers the examples repo rewrite,
T017 reconciles shared versions/links/docs/release records, and T018 verifies
all three repositories. The migration inventory has the path-family checklist.
No clean-break implementation has been performed by this amendment. Remotes
and publication remain separately authorized. Validation of this artifact-only
amendment is the cross-reference and task-order audit recorded by the current
M4/M5/M6 task graph; no runtime tests were run.

## DAR compatibility floor correction (2026-11-27)

During T009 execution, the adapter's inherited `>=0.1.21,<0.2.0` constraint
was checked against actual source and distribution evidence. DAR tag `0.1.21`
(commit `23dd910091cd341cacc7db69c6517d72950601e5`) does not contain
`src/dynamic_agent_runner/external_adapter.py`; the first local supported
distribution proven by the existing installed-wheel tests is DAR 0.1.28.
Accordingly, the adapter dependency and docs now state `>=0.1.28,<0.2.0`, and
adapter CI includes a DAR 0.1.28 assertion for Python 3.13/3.14. Poetry lock
regeneration succeeded. This is a conservative floor based on verified API
availability; additional DAR versions should enter the support matrix only
after their wheel passes the same tests.

## T013 DAR dependency-boundary checker (2026-11-27)

The DAR build now runs `scripts/check_repository_boundaries.py` before packaging.
The checker parses DAR's dependency metadata and Python ASTs without importing
sibling code; when all three checkouts are supplied, it also validates allowed
dependency edges and detects cycles. Its six focused tests cover current DAR
independence, a forbidden import whose module contains a runtime side effect,
forbidden DAR dependencies, the allowed examples-to-adapters-to-DAR graph, and
a synthetic cycle. RED was observed before the checker existed (`FileNotFoundError`
loading the missing checker); GREEN: `poetry run pytest
tests/test_repository_boundaries.py -q` passed 6 tests, Ruff passed, and the
checker passed against all three local repositories. This supplies T013's
implementation evidence. The review gate was completed on 2026-11-30 after
rechecking the three official remotes, T009's adapter local-wheel matrix,
T011's examples floorplan installed-wheel receipt, and T012's examples Fastmail
offline and accepted-package runtime receipts. The six checker tests pass, and
the checker passes against all three current workspaces. M2.4b and T3.3 are
closed with the v6 host-runtime receipt above. The inventory maps each moved
implementation to an accepted destination and preserves its disposition.
T005b-index remains deferred until final packaging and does not block M4.

### 2026-11-30 T014a Fastmail probe source removal

After M4 acceptance, DAR's duplicate `fastmail_live_probe.py`,
`run_fastmail_support_probe.py`, and their dedicated tests were removed. The
examples-owned probe, support-command, report, and support-matrix suites passed
18 tests after the removal. No live Fastmail call was made. Migration inventory
rows now distinguish completed T014a removals from remaining T014b report and
support-matrix work.

### 2026-11-30 T014b Fastmail report and support-matrix cleanup

DAR's Fastmail report parser and report tests, workflow support-matrix Fastmail
fixture cases, deidentified Fastmail fixtures, and duplicate
`specs/fastmail-inbox-triage/` corpus were removed. The examples corpus now
records v5/v6 acceptance and specifies the generic GGUF model pattern. Its
support-probe command was updated to recognize that generic pattern and passed
the complete Fastmail examples test set (28). DAR's remaining generic support
matrix and semantic-MCP tests passed (26), Ruff passed, `make -C docs html`
succeeded, and changed-file pre-commit plus `git diff --check` passed. A source
search found no Fastmail-specific references under DAR `src/`, `tests/`, or
`scripts/`; cross-repository links and historical WMS evidence point to the
examples-owned acceptance corpus.

### 2026-11-30 T014c floorplan probe and fixture cleanup

Removed DAR's duplicate floorplan MPS probe module and command, the 11-file
floorplan workflow fixture, and its dedicated probe, fixture, and converter
tests. The floorplan terminal-output case was removed from the mixed DAR runner
suite; its destination case remains in examples. Two generic local-model
preparation checks now build synthetic material mappings instead of reading
the task fixture, and the saved-host CLI test uses a generic image workflow.
Examples floorplan acceptance passed (24 tests); the affected DAR preparation,
package CLI, runner, and multimodal suites passed (166). Ruff passed. The
warning-as-error Sphinx build, pre-commit, and `git diff --check` passed. No
live MPS/model probe ran. Remaining model-specific Qwen references in DAR are
tracked under T014d's adapter and public-API cleanup.

### 2026-11-30 T014d OpenAI-compatible adapter removal

Before removal, the adapter repository's installed-wheel distribution and
fake-transport checks passed (15). DAR no longer contains the duplicate
OpenAI-compatible adapter module or its focused test file, and its eight root
exports were removed under the approved versioned-move policy. The DAR README
sample imports from `dynamic_agent_adapters`. The focused DAR external-adapter
protocol, registry, CLI, and local-model suites passed (177); Ruff, pre-commit,
docs build, and `git diff --check` passed. No endpoint was contacted.

### 2026-11-30 T014d native wrapper factories

Copied the focused native-wrapper migration suite to ADAPTERS and changed its
factory imports to the adapter package. All 18 destination tests passed. DAR
then removed the Apple, llama.cpp, and sync/async MLX wrapper factory symbols,
their four root exports, and the duplicate focused test file. The retained DAR
Apple, local-model, MLX, and external-adapter suites passed (380). No live model
or provider call ran.

### 2026-11-30 T014d Qwen3 MLX adapter removal

The adapter destination's Qwen3 codec, executor, and distribution suites
passed (17). DAR's duplicate Qwen3 MLX implementation, matrix command, root
exports, and mapped Qwen3 cases from mixed MLX/executor tests were removed.
The additional Qwen3-specific parity test was retired with its adapter-specific
coverage represented by the destination codec/executor tests; the generic
stock-MLX parity test remains in DAR. The affected DAR MLX and executor suites
passed (313); Ruff, docs build, pre-commit, and `git diff --check` passed. No
live MLX model or qualification ran.

### 2026-11-30 T014d decision-adapter transfer cleanup

The adapter destination now owns the six decision adapter modules and their
focused behavior, preflight/smoke commands, runtime locks, and qualification
receipts. The decision-adapter distribution, execution, smoke, and preflight
test group passed 147 tests; Ruff passed. DAR removed the six modules, their
dedicated tests and scripts, transferred receipts/runtime directories, two
concrete-adapter assertions from `test_decision_models.py`, and three
Jevstyle-specific executor cases. The two adapter-model cases and three
executor cases are retained in adapter-owned acceptance tests. The affected DAR
decision-model and executor suites passed 259 tests. The full DAR suite was
also attempted but collection stopped because `nltk` was missing from the
active environment; this does not replace the focused acceptance result.
Ruff and `git diff --check` passed. The decision-model support specifications
retain historical source-path references as provenance; no live model
qualification ran.

## T008c Qwen3 MLX codec and qualification runner (2026-11-27)

The Qwen3 tool codec/backend and manual model-interface matrix runner are now
in `dynamic-agent-adapters`. The package declares `mlx-lm` only in its optional
`mlx` extra. Adapter wheel tests passed against the released DAR 0.1.28 wheel
on Python 3.13 and 3.14; the full adapter suite passed 180 tests on both
versions. Ruff, package build, scaffold checks, docs build, Poetry metadata and
lock checks passed. Tests use fakes; no MLX model was loaded and no live
qualification ran.

The sibling's `history/qwen3` ref contains filtered source, test-matrix and
feature-spec history. `git log` and `git blame` were checked on the moved module.
Two Qwen-specific tests were extracted from mixed DAR test files, so their
source-file history remains in DAR; that exception is documented in the
adapter feature's `history.md`. The inventory records the source-to-destination
mapping. DAR source removal remains gated on T014.

## T009 adapter metadata and migration guide (2026-11-27)

The adapter package now has `MIGRATION.md`, linked from its README and generated
documentation source. It records the DAR support range, versioned import moves,
optional MLX extra, and the later DAR cleanup boundary. Against the released
DAR 0.1.28 wheel, the full 180-test adapter suite passed on Python 3.13 and
3.14. On the adapter checkout, `poetry check`, `poetry check --lock`,
`poetry build`, `poetry run pytest -q`, `poetry run ruff check src tests
scripts`, `make -C docs html`, and the scaffold check passed. T009 remains open
only because its task dependency requires completion of the full T008 set,
including the separately gated MLX external-wrapper contract and extraction.

The root boundary/scaffold tests passed (16 tests), and the boundary checker
passed across all three local staging checkouts. Poetry 2.5.2 does not accept
`poetry lock --check`; `poetry check --lock` is the supported lock validation.

## Local wheel and OCI staging evidence (2026-11-27)

The adapter and examples staging packages both build local validation wheels.
Their floorplan integration tests passed using locally built adapter/examples
wheels alongside the released DAR 0.1.28 wheel: 23 passed and one
operator-gated test skipped.
All three package imports resolved from the temporary installed-wheel target,
which was removed after validation. Ruff passed for examples source/tests/scripts;
the docs source transform and warning-clean Sphinx build passed; and the probe's
history was verified: `git log` identified commit `40369fc`, and `git blame`
mapped the probe's first eight lines to `7efb42a3` by Bob Schumaker (2026-09-13).
No sibling path dependency or package publication was used. This completes
T011's staging acceptance; the examples Poetry/index lifecycle remains
separately open under T005b-index.

After the user directed local wheels for all feature work, both full sibling
test suites were run from locally installed wheels beside released DAR 0.1.28:
the adapter suite passed 189 tests, and the examples suite passed 43 with one
operator-gated skip. Imports resolved from the temporary wheel target. Ruff,
Sphinx, and representative history checks passed. These results unblock feature
work; they do not generate the portable Poetry lockfile.
The suite commands were `PYTHONPATH=<temporary-wheel-target> poetry run pytest
../dynamic-agent-adapters/tests -q` and the corresponding command for
`../dynamic-agent-examples/tests`.

## Sibling local-wheel revalidation (2026-11-28)

Installed the cached released DAR 0.1.28 wheel and the adapter's existing local
0.1.0 wheel into a temporary target. From that target, the adapter suite passed
190 tests on Python 3.14.6, Ruff passed, and a warning-clean Sphinx HTML build
passed. The temporary install and docs output were removed. This revalidates
the current adapter test set for one supported Python/DAR combination; the
declared matrix and T008's MLX-gated dependency remain incomplete.

Using the cached DAR 0.1.28 wheel with the existing adapter 0.1.0 and examples
0.1.0 wheels, the examples suite passed 52 tests with 1 skipped on Python
3.14.6. All three imports and versions resolved from the temporary install
target. Ruff and a warning-clean examples docs build passed; all temporary
install/docs outputs were removed. This is a current compatible local-wheel
result, but Fastmail's final acceptance still waits on T010b2/T012c.

The latest T005b-index probes copied the examples metadata to a temporary
project and removed only its optional adapter extra, then ran the full install
outside the sandbox under the user's earlier Poetry authorization. The lock
probe still failed because the Artifactory host was unreachable; the direct
install reached both configured indexes, but each returned an authorization
error for `dynamic-agent-adapters>=0.1.0,<0.2.0`. No source metadata changed and
no lockfile was generated. Per the latest user direction, use local wheels for
feature work; defer this index/lock gate until after feature completion and
final packaging.

Both staging checkouts now contain the same OCI package-build helper and
scaffold checker tests, plus package-specific OCI configuration. The helper
and checker copies compare byte-for-byte; their focused test files passed 19
tests in each checkout, Ruff passed, and the adapter scaffold check passed. The
examples scaffold check reports only its absent `poetry.lock`, which cannot be
generated until its declared dependencies resolve. OCI Build itself has not
run, no official remote is configured, and no remote or OCI project setup was
performed. T005d and the declared-index clean lifecycle remain open.

The scaffold checker now has an explicit `--staging` mode for the unpublished
examples checkout while its declared lockfile is deferred. The default checker
and CI path still require the lockfile. After this change, the identical focused
scaffold suites passed 14 tests in each checkout, both staging-mode commands
passed, and Ruff passed in both repositories.

The examples package currently declares DAR `>=0.1.21`, but the `0.1.21` source
tag is missing several modules imported by the transferred floorplan workflow
and tests, including `workflow_support_matrix`, `model_execution_binding`,
`transformers_peft_model`, and `model_materials`. The tested DAR 0.1.28 wheel is
the known working baseline. T016 must correct or otherwise verify the examples
compatibility floor before package acceptance; no metadata was changed ahead of
the M4/M5 gate.

The Fastmail v4 source search also covered reachable Git history: `git
rev-list --all --objects` shows only the Fastmail implementation, tests,
redacted fixtures, and specs; `git log -S` for the accepted v4 package ID and
digest points only to validation/spec changes, not a four-file package. The
original package bytes remain unavailable in this repository's reachable
history. T012 still needs the host-owned bytes or an owner-approved new package
identity; the digest will not be used to reconstruct them.

T012a began independently: the Fastmail report parser and seven offline report
tests were copied into the examples package with imports targeting its canonical
module path. The test command failed first with `ModuleNotFoundError` for the
not-yet-transferred examples module, then passed all seven cases after the
parser moved. `poetry build --format wheel` built a local examples validation
wheel; it was installed with `--no-deps` into a temporary target, and all seven
tests passed with the module import verified from that target. The six-file
Fastmail spec corpus and three deidentified fixtures also match their source
copies. `history/fastmail` contains filtered source/test/spec/fixture history.
The complete examples test suite passed 51 tests with one operator-gated skip
from a temporary target containing the DAR 0.1.28, adapters 0.1.0, and examples
0.1.0 wheels; all three imports resolved inside that target, which was removed
after the run.
Remaining Fastmail host/model/probe behavior still relies on internal DAR seams
or the draft contracts; the v4 package and those acceptance gates remain open.

## Final packaging sequence clarification (2026-11-27)

The user specified that final packaging can follow all development work and
that local wheels should serve until feature completion. The spec and plan now
allow local wheels for feature-development tests and place final distribution
builds in M7 after M6 acceptance. T019 tracks those builds from connected OCI
Build configurations. Publishing or releasing the artifacts remains separate.
This was a spec/task sequencing update; no final package or OCI Build was run.

## Fastmail v4 package recovery (2026-11-27)

This update supersedes earlier statements in this file that the accepted v4
package bytes were unavailable. The exact source was recovered from the
host's DAR authoring staging directory. The package manifest and all four
payload file hashes and byte counts were
verified against the files, and DAR's `_content_digest` implementation
recomputed the accepted digest
`ce7f3d349745ee113ed6d11584cb58e87bdc896a2b1625babcbc9f7ed46a54ec`.
The five files were copied byte-for-byte into
`../dynamic-agent-examples/examples/fastmail-inbox-triage-qwen-v4`; no package
content or identity was regenerated.

`dynamic-agent-examples/tests/test_fastmail_package.py` first failed because
the destination package directory was absent, then passed after transfer (1
test). The final command was
`PYTHONPATH=../dynamic-agent-examples/src poetry run pytest ../dynamic-agent-examples/tests/test_fastmail_package.py -q`.
A recursive `diff -qr` between the staging source and destination reported no
differences. Ruff on the new test and `git diff --check` in DAR and both
siblings passed. The package descriptor declares
`dar_runtime.required_version: 0.2.1`.
This value remains untouched. Package integrity and transfer are complete;
local runtime compatibility and Fastmail workflow acceptance remain gated on
the approved DAR contracts and compatible local DAR wheel. No live model,
MCP, or Fastmail calls were made.

## Model source-resolution decision (2026-11-27)

The user selected resolution during workflow construction, before package
identity is committed. The model-composition spec now records this decision and
excludes per-run source selection. The workflow-model-materials and local-model
runner-interface proposals describe resolving the request into the existing
sealed lock, while preserving exact receiver dispatch and existing package
 identities. On 2026-11-29, the user approved host-bound local storage,
 ordered typed sources, and deterministic local-file enumeration. The
approved implementation plan defines local CAS lock v3 and preserves v1/v2.
DAR now has parser/store/admission, two-phase local and Hub resolvers, and four
DAR-owned initial pattern definitions. The Hub resolver pins the reported
commit and downloads only pattern-selected files; the local resolver
enumerates caller-supplied paths without copying, then stores only selected
files. Transformers closure selection enforces one weight representation,
contiguous shards, exact index `weight_map` membership, and tokenizer assets;
the single-image and GGUF patterns have closed selectors. Focused
composition/store tests pass (25), the full suite passes (3,233 passed, 1
skipped, 7 deselected), and full Ruff passes. Runtime loader integration,
construction-time package binding, and local-wheel acceptance remain open;
T010b2 is in progress.

## Semantic MCP contract approval and implementation (2026-11-28)

Expanded `host-semantic-mcp-bindings` with an immutable host registration
proposal, exact workflow-tool/reviewed-remote matching, input/output schema
validation, callback error handling, reuse of the transport response-byte cap,
and the shared workflow invocation counter. The approved JSON bounds are the
configured transport maximum (up to 1 MiB), depth 32, and 100,000 nodes. Added
its plan and task files and linked them from the split task gate. The user
approved the registration shape and bounds on 2026-11-28. Tests first
failed collection because `SemanticMCPToolBinding` did not exist; afterward,
the MCP, runner, and host focused suite passed 124 tests, including generic
pass-through, duplicate/mismatched registration, invalid schema/arguments,
builder/projection failures, changed surface, byte/depth/node bounds, shared
invocation limits, dormant registrations, and host registration. The source
suite passes 125 tests; an earlier run of the same suite from the local wheel
passed 124 tests before the dormant-registration case was added. Ruff passed on
`src` and `tests`, and `git diff --check` passed.
The full DAR suite reported 3,192 passed, 1 skipped, 7 deselected, and one
failure in `tests/test_agent_engineering_plugin.py` because two tracked Agent
Engineering source files do not match the checked-in classification manifest.
Both files match `HEAD` byte-for-byte, so this failure predates this feature
and is unrelated to the MCP changes. A local DAR 0.1.21 wheel was installed
into a temporary target; the three focused suites passed from that installed
wheel (124 tests), and the temporary target was removed. Combined Fastmail
acceptance remains pending the model-composition contract.

## DAR full-suite baseline repair (2026-11-28)

The classification manifest was regenerated using
`scripts/validate_agent_engineering_classification.py --write`; the only
changes are the hashes for the two tracked Agent Engineering source files
identified above. The previously failing manifest test now passes. The full
DAR suite then passed: 3,194 passed, 1 skipped, and 7 deselected. The manifest
repair is generated-artifact synchronization, not a source behavior change.

Re-ran the semantic MCP, runner, and host tests after this repair: 125 passed.
Ruff passed on `src` and `tests`; `poetry run make -C docs html` succeeded.

## MLX external-adapter contract proposal (2026-11-28)

Rechecked the mixed DAR MLX source and adapter sibling. The sibling's Apple and
llama.cpp wrappers already reach into private native adapter state; the pending
MLX wrapper source similarly reads `_sync_adapter`, `_config`, `_tool_codec`,
`_backend`, `_platform_system`, and `_resolved_model_path`. Updated the MLX
contract with a concrete public metadata record and inspection/health helper
proposal. The proposed helper keeps identity and runtime policy inside DAR,
returns no paths/backend/codec objects, and performs no model download or load.
No code or API changed; T008b2a remains gated on approval.

## MLX external-adapter inspection implementation (2026-11-28)

The user approved the public metadata and health helper proposal. Added frozen
`MLXExternalAdapterMetadata`, `describe_mlx_external_adapter`, and
`probe_mlx_external_adapter` to DAR's public API. Metadata reuses the existing
canonical identity inputs and exposes no paths, backend, codec, or mutable
configuration. Health checks platform, configured material availability, and
runtime presence without downloading or loading MLX. Existing external wrapper
factories now build their descriptors from the public metadata helper.

Test-first evidence: focused tests first failed at import because the public
helpers were absent; `poetry run pytest tests/test_native_model_adapter_migration.py
-q` then passed (17 tests). Ruff passed for the touched Python files, and
`poetry run make -C docs html` succeeded. Wheel verification remains deferred
to T013 per the instruction to package only after feature work is complete.

## Fastmail terminal processor boundary (2026-11-28)

Source inspection found that DAR already supports exact package-declared
`terminal_output_processors`, validates their assets and digests at admission,
and runs them through the bounded local tool sandbox. The proposed
`host-structured-terminal-output` draft was removed before approval because a
new DAR contract is unnecessary. The split tasks now require Fastmail report
normalization to use that existing seam, keep accepted v4 bytes unchanged, and
give any revised workflow package a distinct identity and acceptance evidence.
No implementation was changed.

Re-ran the repository boundary checker across DAR and both sibling checkouts;
all checks passed. Re-ran each sibling's scaffold checker (using `--staging`
for examples, whose lockfile is intentionally deferred); both passed.

## Semantic MCP implementation reopened (2026-11-28)

After resuming the split goal, current `HEAD` and working-tree inspection found
no `SemanticMCPToolBinding` symbol in DAR source or tests, no semantic binding
registration in `LocalWorkflowHost.open`, and the Fastmail adapter-ID branch
still present in `WorkflowRunner._mcp_tool_bindings`. Earlier M2 implementation
and test results in this file do not describe the current checkout. Reopened
T010b1 and the semantic MCP M2/M3 implementation and validation tasks; the user
approval for the contract remains valid.

## Semantic MCP host contract restored (2026-11-28)

Implemented frozen host-installed `SemanticMCPToolBinding` registrations in
`LocalWorkflowHost.open` and workflow-runner composition. A selected binding
validates the model-facing schema, rechecks the reviewed read-only MCP surface,
builds and validates fixed remote arguments, claims the shared call counter
once, bounds and projects the result, and validates the output schema. JSON
values are capped at the configured MCP response bytes, depth 32, and 100,000
nodes. Callback and transport errors are redacted. Unmatched registrations
remain dormant and generic pass-through remains available.

The initial focused test run failed at collection because the binding API was
absent. After implementation, the focused MCP, runner, host, and MLX migration
tests passed. The final full suite passed 3,196 tests, with 1 skipped and 7
deselected; Ruff and the docs build passed. `docs/files/integration-recipes.rst`
now documents host registration. Local-wheel verification remains open and is
now complete for the focused MCP, runner, and host suite using the installed
local DAR validation wheel (124 passed). The Fastmail adapter-ID branch remains
until its examples-side migrated acceptance passes.

The full-suite run first identified a stale generated Agent Engineering
classification manifest. Regenerating it changed only two source-output SHA-256
entries; the full suite then passed.

## Installed local-wheel contract checks (2026-11-28)

Built local validation wheels for the current DAR and adapter checkouts and
installed both with `pip --no-deps --target` into an isolated temporary target.
The wheel imports resolved from that target. The complete adapter suite passed
against the installed wheels: 191 passed, including the approved MLX metadata
and health helpers through both sync and async external facades. The focused
DAR MCP, runner, and host suite passed against the installed DAR wheel: 124
passed. After the adapter minimum moved to 0.1.29, its wheel metadata was
verified to require `>=0.1.29,<0.2.0`; the current DAR source wheel identifies
as 0.1.21 and was installed with `--no-deps`, so this proves source API
behavior, not dependency resolution or compatibility with a versioned 0.1.29
artifact. Final distribution builds remain under T019.

Separately installed the adapter wheel beside the released DAR 0.1.28 from the
adapter's Python 3.13 environment. Imports resolved from the installed adapter
wheel and DAR's 0.1.28 `site-packages`; 190 tests passed with only the new MLX
metadata/health wrapper test deselected, because those helpers are absent from
0.1.28. This confirms the existing adapter surface remains compatible while
making the MLX helper dependency explicit for T009.

## Model composition construction and host-store progress (2026-11-29)

The public API now exposes `ModelCompositionRequest`, `ModelSourceReference`,
`write_model_composition_lock`, `LocalModelContentStore`, and
`host_model_content_store`. Construction writes the canonical model-material
lock only before package finalization; tests confirm the finalized manifest
contains both the lock file and its digest. DAR uses the stable host store at
`<host_state_root>/model-content-store` for construction and prepared
Transformers material resolution. The preparation service selects a local
artifact only by exact store ID and SHA-256 and does not use Hub cache or
download fallback for it.

Focused local-store, model-composition, binding, preparation, and Transformers
tests pass. A configured Transformers preparation test reads local materials
from the host store; service tests also cover a foreign store with no Hub
fallback. The full DAR suite passes: 3,242 passed, 1 skipped, 7 deselected;
Ruff passes. Authored docs build with `poetry run make -C docs html`.
`make -C docs html` outside Poetry could not find `sphinx-build`; rerunning
inside the configured Poetry environment succeeded. At this receipt, generic
causal-LM and causal-LM-plus-PEFT inference loaders, full workflow invocation,
foreign-store host failure, sibling acceptance, local-wheel matrix, and final
packages remained open. No wheels were built.

After the user selected DAR 0.1.29 as the adapter minimum, adapter metadata,
README/migration guidance, and the CI matrix now target `>=0.1.29,<0.2.0`.
`poetry check` reports that `poetry.lock` is stale and must be regenerated; the
lock still resolves 0.1.28. No lockfile was edited by hand. Local validation
wheels are the feature-development path; declared-index resolution and the
portable lock remain deferred to T005b-index.

On 2026-11-29, built a temporary DAR 0.1.29 wheel from a temporary source copy
by changing only the copied wheel metadata version. Installed it beside the
existing adapter wheel into temporary targets on Python 3.13 and 3.14; both
imports resolved from the target and the complete adapter suite passed 182
tests on each interpreter. A separate offline dependency-resolution attempt
could not resolve `PyYAML>=6.0.3` because the temporary wheelhouse contained
only DAR and adapter wheels. The temporary source and wheels were deleted. This
is local minimum-version API validation, not an official DAR artifact or clean
declared-index install; the lock remains open.

The current adapter wheel was also installed offline against an environment
containing DAR 0.1.28. Pip rejected it specifically because
`dynamic-agent-runner>=0.1.29,<0.2.0` was unsatisfied. The temporary install
target was deleted.

T009's local compatibility matrix is complete: the adapter suite passed against
the current DAR source wheel labeled 0.1.29 on both supported Python versions.
The only remaining versioned-distribution check is the declared-index and
portable-lock lifecycle under T005b-index/T019. The adapter wheel and source
range are pinned at `>=0.1.29,<0.2.0`.

The MLX wrapper source is a mixed section of DAR's `mlx_models.py`, so its
path-history exception is function-level provenance rather than a copy of the
whole DAR file. `git log -L` attributes both factories and their descriptor/
health helpers to commit `3339598b09946ade05ec82702769ca753eab54bc` (2026-09-23,
Bob Schumaker); `git blame` confirms those original lines. The adapter source
uses only the approved public helper API. Released DAR 0.1.28 lacks those
helpers, which is why the adapter minimum is 0.1.29; the checked-in adapter
lock remains 0.1.28 until the deferred index/lock gate.

## GitHub remote setup and OCI scaffold removal (2026-11-28)

Both sibling repositories now use their GitHub `origin` remotes and have
`main` pushed: adapters at `a0d500c` and examples at `ae5bc1b`. The sibling
working trees contain no `ocibuild.*` files, OCI package-build helper/tests, or
references to that scaffolding; the scaffold checkers require the shared
Poetry lifecycle instead. `git diff --check` passed for the repository-split
spec updates. No test suites or package builds were run for this cleanup.
Git setup and pushes have no OCI Build configuration requirement; package
publication and final packaging remain separate gates.

## Generic pattern runner selection (2026-11-29)

The initial T3.1 registry test failed with `runner_unavailable` for the first
causal-LM pattern. Registering the approved Transformers pattern-profile
contracts fixed selection. The focused test now resolves causal-LM,
causal-LM-plus-PEFT, and single-image patterns through the same DAR runner
registration while varying model and repository identities. This proves
contract selection without model-specific allowlists.

## Generic causal LM runtime profiles (2026-11-29)

Added DAR-owned loader profiles for standalone Transformers causal LM and
causal LM plus PEFT. The existing bounded generation worker selects
`AutoTokenizer`/`AutoModelForCausalLM` and optional `PeftModel` from the sealed
pattern recipe, with `local_files_only=True` and `trust_remote_code=False`.
The existing single-image Transformers path remains available. The host
accepts both generic profiles through the same `transformers-generate-v1`
runner and keeps the causal profiles text-only.

Focused RED/GREEN tests cover recipe derivation, profile validation, fake
backend loading, generation, packed input capability, and host preparation.
`poetry run ruff check src tests` and `git diff --check` passed. The focused
host/runtime suite passed 162 tests (one upstream pytest-parallel deprecation
warning). The full DAR suite passed 3,251 tests, with 1 skipped and 7
deselected (the pytest-parallel deprecation and one Pydantic warning).
At this receipt, generic package invocation and foreign-store host failure
remained open under T4.2; no live model was loaded and no wheel was built.

The T4.2 resolver test reproduced a classification mismatch: a foreign host
store raised `preparation_required` instead of `material_unavailable`. The
resolver now classifies any absent verified `dar_content_store` artifact as
`material_unavailable`, with no Hub fallback, and the workflow runner
preserves that bounded reason. The focused preparation and runner tests pass
(17 passed); Ruff and `git diff --check` pass. This closed the classification
gap only; full package invocation on matching and foreign hosts remained open
at this receipt.

The generic recipe derivation also now accepts the locked
`llama-cpp-single-gguf-v1` pattern and emits a DAR-owned `llama-cpp-v1`
preparation recipe for any logical model identity. Its focused test first
failed with `recipe_invalid`, then passed after the recipe mapping was added.
The host profile control plane now derives and reloads the generic
`dar-pattern:llama-cpp-single-gguf-v1` profile without a model-specific ID.
The DAR host now selects its no-network llama.cpp adapter from the prepared
GGUF artifact. A full package invocation passes on the host containing the
sealed model file. Reopening and invoking the same package on a second host
fails with `material_unavailable`; that host's content store remains empty and
the llama.cpp backend is not called. The first full-suite run caught two
legacy Transformers routing regressions after dispatch was generalized; both
were fixed by routing legacy and pattern profiles through one helper. The
final full DAR suite passes 3,256 tests, with 1 skipped and 7 deselected.
Focused preparation, runner, profile, host, and binding tests pass (157 passed);
Ruff and `git diff --check` pass. Installed-wheel Fastmail acceptance remains
open under T3.3/T010b3.

## Fastmail examples extraction progress (2026-11-29)

Moved the task-specific binding, pinned Qwen configuration, live-probe
boundary, and support-probe implementation into
`dynamic_agent_examples.fastmail`; added the `fastmail-support-probe` console
entry point. The report normalizer now lives at
`dynamic-agent-examples/examples/fastmail/normalize_report` and emits DAR's
bounded terminal-processor envelope. Its subprocess tests accept only known
projection-field removal and reject unknown fields. The accepted v4 package
was not modified. A successor package still must be finalized through DAR's
authoring path before removing the DAR identity branch.

Filtered module and dedicated test history is available on the examples
checkout's `history/fastmail-runtime` ref. The Fastmail binding tests were
extracted from mixed DAR test modules; `git log -L` traces them to commits
`74476a2d`, `8d49206e`, and `6a5a4a70` (MCP binding), `6d21274b` and
`4659b90c` (terminal output), `8c9ca7ba` (profile), and `b3b236a0` and
`31b99e54` (support matrix). These remain function-history exceptions rather
than whole-file copies in the filtered history ref.

Validation used local wheels: DAR 0.1.21 and examples 0.1.0 were built,
installed with `--no-deps` into the development Poetry environment, and the
import paths resolved from `site-packages`. The complete examples suite passed
(63 tests); Ruff and the warning-as-error Sphinx build passed. The installed
DAR wheel also passes 113 focused execution-binding, runner, local-model, and
profile tests, plus the generic GGUF host package invocation test. No live
model, MCP, Fastmail, or Hub calls ran.
This does not establish clean dependency resolution: accepted v4 declares DAR
0.2.1, while examples currently requires `>=0.1.21,<0.2.0` and the built DAR
wheel identifies as 0.1.21. The source transfer and offline case-suite tasks
T012 and T010b3 are complete. T010b4 remains open for host-authorized successor
authoring, accepted-package runtime acceptance, and compatible declared
dependency installation.

The pinned Qwen GGUF source was checked by exact repository ID, filename, and
revision in DAR's configured Hugging Face cache. It is not cached. Its Hub
repository contains multiple quantizations, so the model-composition request
now accepts an optional filename on supported Hub sources. The GGUF pattern
validates the file against the listed repository; ambiguity remains an error
when no filename is supplied. Fake-only selection and source-resolution tests
pass. No model download was attempted. Successor-package authoring and its
compatible-wheel runtime acceptance remain open.

### 2026-11-29 model-composition verification

After adding exact Hub filename selection for the generic GGUF pattern, the
focused composition and binding tests passed (32), Ruff passed, and
`poetry run make -C docs html` succeeded. The full DAR source suite passed
(3,260 passed, 4 skipped, 7 deselected). A temporary DAR 0.2.1 wheel was built
from the current source and installed with the local examples 0.1.0 wheel into
an isolated target; imports resolved from that target and all 27 Fastmail tests
passed. Installation used `--no-deps`: examples still declares
`dynamic-agent-runner >=0.1.21,<0.2.0`, so this proves installed-code
compatibility but does not pass the declared dependency-resolution gate. The
accepted v4 package was not rewritten or invoked; generating its successor
through DAR authoring and validating host execution remain open under T010b4.
The required host-provided `dar-package` command and host-issued material-set
ID are not available in this environment, and the exact Qwen GGUF is not cached. No
internal authoring API, alternate model, or live Hub/model/Fastmail/MCP call
was used to bypass that gate.

### 2026-11-30 generic successor progress

The prior “not cached” status above was superseded: the exact pinned Qwen GGUF
is present in the configured Hugging Face cache and its SHA-256 matches the
approved source. DAR's host authoring commands finalized the generic v6
Fastmail successor with the path-free model lock, executable report
normalizer, and generic `llama-cpp-single-gguf-v1` capability requirement.
Examples commit `59c6637` includes the six-file package; the focused Fastmail
package checks pass (3), and the examples offline floorplan/Fastmail/package
acceptance set passes (15). The installed DAR 0.1.21 wheel also passes
`test_host_runs_generic_gguf_pattern_from_its_bound_content_store` (1).

The earlier v5 package host-runtime acceptance remains recorded under
T010b4. The v6 generic successor has not yet passed host-runtime acceptance,
so T3.3's Fastmail identity-dispatch removal remains open. No mailbox run was
performed for v6 in this slice. The examples commit is `59c6637`; the group
workspace pointer update is `ad39819`.

### 2026-11-30 v6 host acceptance and T3.3 closure

The finalized v6 successor completed a bounded read-only host-runtime run with
the examples-owned `SemanticMCPToolBinding` registered explicitly. DAR
revalidated the reviewed `search_email` binding; the run completed with only
the normalized `message` output field exposed. No mailbox content was copied
into this receipt. This satisfies T3.3's accepted-package runtime gate.

After that acceptance, DAR removed its Fastmail model profile constructor,
model/adapter identity selection branch, direct-model module, and dedicated
`configure-fastmail-triage-llama-cpp` CLI command. The M2.4b follow-up removed
the obsolete DAR Fastmail semantic constructor and its tests. Accepted v4/v5
package bytes were not changed. Source-focused host/profile/CLI and semantic
binding checks passed (72 tests), followed by 90 focused MCP/runner/generic
GGUF tests after constructor removal. The refreshed group-installed DAR wheel
passed 38 focused profile/CLI/generic-GGUF tests after T3.3 and 89 MCP/runner
tests after M2.4b. Ruff, pre-commit, and `git diff --check` passed.

### 2026-11-30 T015 adapter canonical-import slice

The migrated DMS-17 smoke test now imports `JEVSTYLE_V3_GGUF_PROFILE` from
`dynamic_agent_adapters.decision_adapters.jevstyle_decision_adapter`, not the
removed DAR module. The focused smoke suite passed (7). The adapter 0.1.0 wheel
was force-installed; imports resolved from `site-packages`, and its full suite
passed (237) beside a wheel built from current DAR source. Adapter Ruff,
package build, generated docs, warning-clean Sphinx, and `git diff --check`
passed. The local DAR wheel reports 0.1.21, below the
adapter's declared `>=0.1.29` floor; this check proves no dependency on the
removed source module but does not establish minimum-version compatibility.
An attempt to rebuild current source as a temporary 0.1.29 wheel was blocked by
the unavailable Poetry backend/private index in this environment. The earlier
T009 temporary 0.1.29 matrix remains the available minimum-version evidence.
T015 closes with a documented development boundary: CI builds a DAR validation
wheel from `develop`, then installs it beside the adapter wheel, while the
declared-index lock and published compatibility checks remain assigned to
T005b-index and T018/T019. `poetry check --lock` was also run and fails because
the existing lock resolves DAR 0.1.28 while adapter metadata requires
`>=0.1.29,<0.2.0`; no lockfile was fabricated without the compatible package.

### 2026-11-30 T016 examples canonical ownership

The examples 0.1.0 wheel was built, force-installed, and imported from
`site-packages` beside the current local DAR wheel. The full suite passed 63
tests with one operator-gated skip. Ruff, the staging scaffold checker,
generated docs, warning-clean Sphinx, and `git diff --check` passed. CI now
builds DAR and adapter validation wheels from their active branches and
installs them beside the examples wheel; YAML and command structure were
checked locally. No remote CI run was triggered.

The source-tag audit checked the host modules imported by examples against DAR
tags 0.1.21, 0.1.28, and 0.1.29. The tags lack multiple required modules, so
they do not establish a compatible released floor. T017 sets DAR 0.3.0 as the
next minor release with the complete contract surface; its current-source
wheel passed the examples suite. The examples dependency is now
`>=0.3.0,<0.4.0`. All workflow-specific implementations, tests, and evidence
remain examples-owned; DAR supplies the generic host contracts. Declared-index
lock resolution stays deferred under T005b-index.

### 2026-11-30 T017 cross-repository version and reference reconciliation

The checked runner source tag 0.1.29 declares package version 0.2.1 and lacks
several current host/adapter modules. T014's removals are breaking, so the
runner source/package target is now 0.3.0. Adapters and examples remain package
version 0.1.0 and both require DAR `>=0.3.0,<0.4.0`; examples' optional
adapter extra remains `>=0.1.0,<0.2.0`. The accepted v4 package keeps its
immutable 0.2.1 requirement; accepted v5/v6 bytes remain unchanged. No package
was published.

A current-source DAR 0.3.0 wheel and the built adapter/examples wheels were
installed from `site-packages` in the shared Python 3.14 environment. The
adapter suite passed 237 tests; examples passed 64. Both Ruff checks, both
scaffold checks, adapter/examples warning-clean Sphinx builds, and the group
`poetry check --lock` passed. `poetry install` resolved all three local path
packages and selected DAR 0.3.0. Package metadata and CI workflow commands
were inspected; no remote CI run was triggered. The standalone adapter lock
still points to DAR 0.1.28 and cannot resolve the unpublished 0.3.0 artifact;
examples has no portable lock. These declared-index checks remain under
T005b-index. Canonical repository links match Git `origin`, and the two stale
absolute checkout paths in the runner handoff are now repo-relative.

### 2026-11-30 T018 final three-repository acceptance

The final runner suite passed 2,981 tests, with 3 skipped and 7 deselected.
The runner's duplicate `test_model_interface_matrix.py` cases that imported
the removed runner script were deleted; the shared runner-owned scenario
catalog checks remain, and the complete adapter matrix suite passed 23 tests.
Six fake Transformers/PEFT tests now provide a local `torch.inference_mode`
context stub; the dedicated inference-mode behavior test keeps its own fake.
This keeps the default test command independent of the optional torch extra.
The adapter and examples full suites passed 237 and 64 tests.

Runner Ruff, repository-boundary checks, and Sphinx passed. Adapter Ruff,
staging scaffold checks, and warning-clean Sphinx passed; examples Ruff,
staging scaffold checks, and warning-clean Sphinx passed. The group
`poetry check --lock` passed and resolves the three local package paths.
Adapter standalone `poetry check --lock` still fails because its lock resolves
DAR 0.1.28, below `>=0.3.0,<0.4.0`; this remains the explicitly deferred
T005b-index artifact gate. No published package or remote CI result is claimed.

The runner dependency-boundary checker passed. Searches across active source,
tests, READMEs, and docs found no retired runner imports, removed Fastmail or
floorplan commands, old checkout paths, or stale pre-0.3 sibling ranges.
Representative `git log` and `git blame` checks passed for the examples
floorplan implementation, Fastmail report/runtime refs, adapter decision
implementation, and the adapter `history/qwen3` ref. T012c records its source
baseline, filter tool, preserved paths, destination ref, and representative
provenance. The exact historical filter commands/source-side path arguments
for T008a, T012a, and T012c were not retained; the inventory records those
missing values as explicit exceptions instead of reconstructing them as facts.
Mixed-file test history is also a documented function-history exception. No
external/live checks were made.

The Agent Engineering plugin remains separately released at 0.1.5 and pins
the latest released DAR runtime 0.1.21. Its release-contract tests validate
that released plugin artifact independently from the unreleased source
candidate at 0.3.0. Updating and publishing the plugin payload is a separate
plugin release action.

`git diff --check` passed. T018 is complete. T005b-index remains deferred
because the compatible 0.3.0 runner wheel is not published to the configured
package index.

### 2026-11-30 T019 final package artifacts

`poetry build` completed in each accepted repository checkout. Metadata was
read from both wheel `METADATA` and sdist `PKG-INFO`:

| Repository | Accepted source commit | Version | Artifact | SHA-256 |
| --- | --- | --- | --- | --- |
| DAR | `10e178d7` | `0.3.0` | `dynamic_agent_runner-0.3.0-py3-none-any.whl` | `2478c46f3a90cc759058c50a7d5d51d3a25931f38771850268e3cdd65563648b` |
| DAR | `10e178d7` | `0.3.0` | `dynamic_agent_runner-0.3.0.tar.gz` | `c0582c6055401844b4305f41b1fdfb0d29a17a783cbf6acf2814eed4a15540f2` |
| Adapters | `456aa543` | `0.1.0` | `dynamic_agent_adapters-0.1.0-py3-none-any.whl` | `e531cff2731e5cac5b8c4982ab3e17925c39aa323a8b81c7feafe060eeaad285` |
| Adapters | `456aa543` | `0.1.0` | `dynamic_agent_adapters-0.1.0.tar.gz` | `bccc60cf44fb03f63168316d238fa94f91841fddec30ddd3b141496b8d99d110` |
| Examples | `38cfb7a` | `0.1.0` | `dynamic_agent_examples-0.1.0-py3-none-any.whl` | `b722da13954e22928011daa103713bc585b0fa0eea01185a50ba4572a2ec2b31` |
| Examples | `38cfb7a` | `0.1.0` | `dynamic_agent_examples-0.1.0.tar.gz` | `48c8a9a0004f46aea44d0b6cda6310887ec2034db4e944f2b213fcff2477c94c` |

DAR wheel and sdist both report `dynamic-agent-runner==0.3.0`. Adapter wheel
and sdist both require `dynamic-agent-runner>=0.3.0,<0.4.0`. Examples wheel
and sdist require the same DAR range and retain the optional adapters range
`>=0.1.0,<0.2.0`. T005b-index remains deferred; no artifacts were published.
T018 and T019 are complete.

### 2026-11-30 T005b-index retry after final builds

Retried `poetry lock` in both sibling repositories after building T019
artifacts. Adapter resolution failed because no indexed version satisfies
`dynamic-agent-runner>=0.3.0,<0.4.0`. Examples resolution returned
Artifactory authorization errors for `dynamic-agent-adapters` on both
configured indexes and then failed to find the required DAR 0.3.0 range.
Neither lockfile changed. A clean declared-index install was not attempted
because dependency solving could not produce a lock. This was the open
package-resolution gate at the time; the user later selected GitHub VCS
dependencies, which supersede the index-based resolution approach.

### 2026-11-30 T005b GitHub upstream decision

The user selected the GitHub repositories as the sibling package sources.
At decision time, existing remote refs still contained pre-split versions:
runner `0.1.21`,
adapter `0.1.0` targeting runner `>=0.1.29,<0.2.0`, and examples `0.1.0`
targeting runner `>=0.1.21,<0.2.0`. Accepted local source commits are runner
`d4c3209f728a1011be2e4433d6e3b903f1e93679`, adapter
`456aa543b76ac03b48b7a38504bc1c4d5638b878`, and examples
`38cfb7acaaeda73494a30d3f9218c555c484e2ff`; none is reachable from the current
GitHub refs. T005b is therefore redefined as pinned GitHub dependency,
portable-lock, and clean-install validation. No remote refs were changed.

The sibling Poetry metadata now pins runner `5d262b61d9825965a79c0eaabf0d08cac00b35b4`,
adapter `13b39739829f21c8169ba7033c82b3747c0f7398`, and examples
`62d141516049b75a4e45dcadc86e3d98c0a72f43`. `poetry check` passes for
examples. Adapter reports its existing lock as out of date, as expected after
the source change. Both new wheels build, and their metadata contains the
intended direct GitHub references. `poetry lock` in both repositories reaches
the VCS resolver but fails because the pinned commits are not yet present on
GitHub. No lockfiles changed and no clean install was attempted.

### 2026-11-30 T005b-git completion

Published the reviewed runner, adapter, and examples revisions to new
`codex/repository-split-upstream-2026-11-30` branches, preserving the existing
branches. Adapter pins DAR commit `5d262b61d9825965a79c0eaabf0d08cac00b35b4`;
examples pins the same DAR commit and adapter commit
`13b39739829f21c8169ba7033c82b3747c0f7398`. `poetry lock` and
`poetry check --lock` pass in both siblings. The adapter lock records the
resolved DAR Git commit; the examples lock records both Git commits. Clean
dependency installs succeeded in fresh temporary Poetry environments:
adapter main dependencies, and examples main dependencies with the optional
`adapters` extra. Both wheels also build with the intended GitHub direct-source
metadata. Lockfiles are committed in adapters `d79dad4` and examples `3a44c41`.
No package-index publication was performed or required.

### 2026-11-30 post-T018 split review follow-up

A read-only review found that adapter and examples CI still built sibling
packages from the old `develop`/`main` refs, three adapter evaluation projects
still resolved `dynamic-agent-runner` to the adapter repository root, and
user-facing install guidance still described version ranges and index
resolution. Runner docs also lacked an adapter install step and used a
workspace-relative link to examples. The runner boundary checker was not run
against real sibling project metadata in CI.

These findings were corrected in runner `6f500397`, adapters `dd8c6b2`, and
examples `69181e9`. The CI workflows now check out the pinned sibling commits;
the real three-repository boundary command passes. The three evaluation
projects pin the historical DAR 0.1.21 source at
`5ff5dc5994e1efe658a64d76e9d67e72ffbcff53`, and Poetry regenerated each lock
under Python 3.14.7. The dated 2026-10-03 preflight receipt remains unchanged as
historical evidence. `poetry check --lock`, scaffold checks, YAML parsing, and
`git diff --check` pass for the changed repositories. Adapter documentation
sources were regenerated; the Sphinx HTML build was unavailable because
`sphinx-build` is not installed. No full test suite, live model run, or remote
CI run was performed.
