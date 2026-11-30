# Project Brief

## Project

- Name: `dynamic-agent-runner` (DAR).
- Repository: `/Users/roschuma/Personal/dynamic-agents/dynamic-agent-runner`.
- Python package version observed in `pyproject.toml`: `0.1.21`.
- Package manager/build backend: Poetry.

## Purpose

DAR loads and executes bounded agent workflows from generated workflow
artifacts. It owns the generic runtime contracts for model execution, tools,
material integrity, capability admission, limits, lifecycle, tracing, and
normalized results.

## Current Direction

- DAR should register and select reusable model-composition patterns rather
  than require a DAR release for every model, weight revision, or PEFT adapter.
- Clients choose a documented pattern and identify its local or Hugging Face
  sources. DAR resolves and seals the material at workflow construction and
  applies its pattern-specific loader.
- Model-specific adapters and task-specific examples are being split into the
  sibling repositories `dynamic-agent-adapters` and
  `dynamic-agent-examples`. The official split and clean break remain gated by
  [`repository-split/tasks.md`](../specs/repository-split/tasks.md).

## Constraints

- Python compatibility is declared in `pyproject.toml`; `.mise.toml` selects
  Python `3.13`.
- Poetry manages dependencies, tests, and release-wheel builds.
- Ordinary tests use fakes and do not call live models, Hugging Face, Marimo,
  Fastmail, or external tools.
- `ocihelper`, `ai-tools-core`, and `openai-tools-core` are not DAR runtime
  dependencies.

See `README.md`, `pyproject.toml`, source, tests, and active specs for details;
they are authoritative over this summary.
