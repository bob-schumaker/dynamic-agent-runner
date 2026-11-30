# Host Semantic MCP Bindings Tasks

Status: DAR contract implemented and fake-only validation complete. Fastmail
compatibility fallback removal and migration-record closure remain gated on
accepted-package host-runtime acceptance. M1 approval is recorded in
`specs/repository-split/decision-log.md`.

## M1 — Contract approval

- [x] M1.1 Approve the immutable host registration shape, host entry point,
  callback inputs, model-facing input/output schemas, and proposed JSON bounds:
  at most the configured MCP `max_response_bytes` (capped at 1 MiB), depth 32,
  and 100,000 total JSON nodes.
- [x] M1.2 Confirm exact binding behavior: selected semantic bindings replace
  pass-through only for the same sealed workflow tool ID and reviewed remote
  name; duplicates, mismatches, stale snapshots, changed read-only status, and
  schema mismatch reject selected semantic composition. Unmatched registrations
  remain dormant for other workflows.
- [x] M1.3 Record public compatibility and rollout boundary before source
  removal from DAR or migration of Fastmail host implementation.

## M2 — DAR implementation

- [x] M2.1 [tests, RED] Add fake-only tests for valid fixed mapping and
  projection; duplicate and mismatched registrations; invalid model arguments
  and builder output; changed reviewed surface; hostile and oversized remote
  results; invalid/oversized projection; JSON depth/node limits; and exhausted
  shared invocation limits. The first run failed collection because the
  approved binding API did not yet exist.
- [x] M2.2 [implementation] Add the approved immutable binding and host
  registration path. Validate schemas and bounded JSON values, revalidate the
  reviewed read-only binding at invocation, dispatch only its fixed remote
  name, and claim the shared invocation counter once. Registered semantic
  behavior is selected by the declared workflow tool binding; the legacy
  Fastmail fallback remains only until M2.4b acceptance.
- [x] M2.3 [tests, GREEN] Pass M2.1 with fake collaborators; prove every
  invalid/pre-dispatch case makes zero remote calls and the generic pass-through
  path remains unchanged. Evidence: the source-focused MCP, runner, and
  host-focused suite passed 125 tests, and the focused installed local-wheel
  suite passed 124; Ruff passed on `src` and `tests`.
- [x] M2.4a Exercise registered semantic bindings under a non-Fastmail model
  profile. The runner-level fake test proves host registration selects the
  generic binding path without relying on Fastmail identity. The compatibility
  fallback remains until M2.4b.
- [ ] M2.4b Remove the obsolete Fastmail-specific DAR constructor after the
  accepted-package successor passes generic host-runtime acceptance
  (T010b4). The examples-owned offline suite passed under M3.2/T012c, but the
  accepted v4 package still requires DAR 0.2.1 and its compatible successor has
  not been finalized; retain the constructor until that gate passes.

## M3 — Split acceptance

- [x] M3.1a Build and install a local DAR wheel containing the approved
  feature; focused MCP, runner, and host tests pass from the temporary wheel
  target (124 passed). Ruff and `git diff --check` pass.
- [x] M3.1b Full `poetry run pytest -q` gate. After regenerating the stale
  Agent Engineering classification manifest from its tracked source files,
  the suite passed 3,196 tests, with 1 skipped and 7 deselected.
- [x] M3.1c Affected docs check: `poetry run make -C docs html` succeeded;
  Sphinx reported no out-of-date sources.
- [x] M3.2 Run examples-owned Fastmail offline acceptance against local DAR and
  examples wheels. Keep all mailbox and live MCP calls out of unit tests.
  Evidence: examples records 63 tests passing from installed DAR 0.1.21 and
  examples 0.1.0 wheels; runner records the 27-test Fastmail set passing from
  temporary DAR 0.2.1/examples 0.1.0 wheels with `--no-deps`. This covers the
  offline cases, not accepted-package runtime or declared dependency resolution.
- [x] M3.3 Update the repository-split inventory, migration history, and
  decision/validation records; transfer is complete. Current workspace and
  compatibility evidence is recorded in `specs/repository-split/validation.md`
  (2026-11-29) and the T010b/T012 task notes. No new decision was needed;
  accepted-package runtime and legacy-fallback closure remain open under
  M2.4b/T010b4.
