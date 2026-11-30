<!-- markdownlint-disable MD013 -->
# Progress

Status refreshed 2026-11-30. Detailed, current task status and validation
receipts are maintained in the linked spec corpora.

## Completed Recently

- DAR's generic model-material composition work passed its recorded checks.
  Fastmail successor v5 passed installed-wheel host-runtime acceptance with a
  single bounded, read-only `search_email` call; its report contained five
  matched items, all classified `needs_reply`, without truncation or warnings.
  The exact acceptance evidence is in
  [`repository-split/tasks.md`](../specs/repository-split/tasks.md).
- Terminal diagnostics now retain hashes, byte counts, and processor
  categories. The two retry diagnostics were physically purged from the
  owner-local store. Implementation and privacy evidence are in the split
  task record and repository history.
- The root split-plan and CI-guard updates are committed. Sibling repositories
  have been staged locally and use local wheels while feature development is in
  progress; final packaging is intentionally last.

## In Progress / Remaining

- `host-model-adapter-composition` T3.3 remains open: remove the Fastmail
  model-ID/adapter-ID selection branch. The successor installed-wheel runtime
  gate has passed; preserve accepted Fastmail v4.
- Repository split base-split acceptance (T013) remains open. The task list
  still marks T005 sibling scaffold, T010 floorplan offline acceptance, and
  T014 onward as remaining gates. T010b4 and T012 are complete. Follow the
  task list for exact status and sequencing.

## Authority

- [`repository-split/tasks.md`](../specs/repository-split/tasks.md) is the
  source of truth for split gates and migration evidence.
- [`host-model-adapter-composition/tasks.md`](../specs/host-model-adapter-composition/tasks.md)
  is the source of truth for model-composition implementation state.
- Source, tests, `pyproject.toml`, and CI workflows are authoritative for
  implemented behavior and tooling. This file is a short navigation summary,
  not a validation receipt or release approval.
