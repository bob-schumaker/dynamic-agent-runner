# Technical Context

## Language and Packaging

- Python compatibility: `>=3.13,<3.14.1 || >3.14.1,<3.15` in `pyproject.toml`.
- `.mise.toml` selects Python `3.13`; Poetry manages dependency resolution,
  virtual environments, builds, and the `dynamic-agent-runner` CLI.
- Source layout: `src/dynamic_agent_runner/`; tests: `tests/`.
- Release wheels are built and tested through GitHub Actions. Check the current
  workflows and `pyproject.toml` for authoritative build details.

## Useful Commands

- Install: `poetry install --with dev --with docs`
- Build: `poetry build`
- Tests: `poetry run pytest -q`
- Lint: `poetry run ruff check src tests`
- CLI smoke run:

  ```sh
  poetry run dynamic-agent-runner \
    --package tests/fixtures/agent-patterns/basic-reasoning-agent \
    --prompt "Say hello from this workflow."
  ```

## Model Composition

- Composition requests resolve at workflow construction. DAR pattern
  definitions select supported files, roles, and loader; callers provide
  sources rather than internal runner IDs, digests, cache paths, or per-file
  role mappings.
- Hugging Face sources are resolved to immutable revisions and selected file
  digests. Local files are hashed and stored in a DAR-owned content-addressed
  store; local locks are bound to the host store that created them.
- The first patterns and exact requirements are maintained in
  [`host-model-adapter-composition/spec.md`](../specs/host-model-adapter-composition/spec.md).

## Development Constraints

- Keep unit tests offline and fake-backed; do not load live models or call
  external providers from ordinary tests.
- Do not edit generated `docs/source/*.rst`; update `docs/files/` and regenerate.
- Do not add runtime dependencies on `ocihelper`, `ai-tools-core`, or
  `openai-tools-core`.
- Keep split work on local wheels until feature-complete; the sibling repo
  split task list owns the final packaging order and acceptance gates.
