<!-- markdownlint-disable MD013 -->
# System Patterns

## Architecture

- DAR is a generic workflow runner. Domain-specific workflow semantics belong
  in client workflows; provider/model integrations belong in reusable adapter
  packages.
- Workflow model composition is selected by a DAR-owned pattern plus explicit
  sources. The source list is trusted client/host input, not workflow-controlled
  authority. Pattern metadata defines source slots, required file closure,
  component roles, runner contract, and loader.
- Resolve selected model material during workflow construction. Hub revisions
  and file digests are recorded in the sealed material lock for reproducibility
  and integrity, not used as global model allowlists. Local material is copied
  into the DAR-owned host content store and is host-bound for later execution.
- Custom repository code is a separately selected pattern; standard patterns
  keep it disabled. See
  [`host-model-adapter-composition/spec.md`](../specs/host-model-adapter-composition/spec.md)
  for the complete supported-pattern and trust contract.
- DAR retains runtime policy and execution control: capability admission,
  approved descriptors, generation/resource bounds, lifecycle, tracing,
  registry behavior, and result shaping.
- The sibling repository split is formalized in
  [`repository-split/spec.md`](../specs/repository-split/spec.md). The task list
  defines when extracted code may be removed from DAR.

## Current Model Pattern Catalog

The first composition slice records these general contracts: standard
Transformers causal LM, Transformers causal LM with PEFT, single-image PEFT,
and llama.cpp with one GGUF. A new compatible model or adapter uses the same
pattern; adding a new composition, representation/runtime, or task contract
requires a DAR-owned pattern and compatibility tests.

## Repository Conventions

- Python source is under `src/dynamic_agent_runner/`; tests are under `tests/`.
- Public runtime concepts use package-owned APIs and error types.
- Tests use fake adapters, transports, and registries; no live provider/model
  dependency is expected in unit tests.
- Update authored documentation in `docs/files/`; `docs/source/` is generated.
