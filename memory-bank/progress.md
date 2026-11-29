<!-- markdownlint-disable MD013 -->
# Progress

Status refreshed 2026-11-29. Detailed, current task status and validation
receipts are maintained in the linked spec corpora.

## Completed Recently

- DAR's generic model-material composition work passed its recorded source
  suite, Ruff, docs build, and local-wheel Fastmail tests. Exact commands,
  versions, and caveats are recorded in
  [`host-model-adapter-composition/tasks.md`](../specs/host-model-adapter-composition/tasks.md)
  and [`repository-split/tasks.md`](../specs/repository-split/tasks.md).
- The root split-plan and CI-guard updates are committed. Sibling repositories
  have been staged locally and use local wheels while feature development is in
  progress; final packaging is intentionally last.

## In Progress / Remaining

- `host-model-adapter-composition` still has T3.3 open: remove the remaining
  Fastmail model/adapter identity branch only after a distinct successor
  package passes installed-wheel acceptance.
- The repository split remains before base-split acceptance (T013). Open
  prerequisites include sibling scaffold completion (T005), floorplan and
  Fastmail acceptance work (T010/T012), then clean-break rewrites, cross-repo
  reconciliation, final verification, and final package builds (T014–T019).
- Do not change the accepted Fastmail v4 package; generate a distinct successor
  through DAR authoring for the remaining runtime gate. The `dar-package`
  authoring/material-set prerequisites and exact status are recorded in the
  split task list.

## Authority

- [`repository-split/tasks.md`](../specs/repository-split/tasks.md) is the
  source of truth for split gates and migration evidence.
- [`host-model-adapter-composition/tasks.md`](../specs/host-model-adapter-composition/tasks.md)
  is the source of truth for model-composition implementation state.
- Source, tests, `pyproject.toml`, and CI workflows are authoritative for
  implemented behavior and tooling. This file is a short navigation summary,
  not a validation receipt or release approval.
