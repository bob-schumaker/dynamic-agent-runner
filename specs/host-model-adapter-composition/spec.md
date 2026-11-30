# Host Model Adapter Composition

## Metadata

- Feature slug: `host-model-adapter-composition`
- Mode: light
- Status: core composition implemented and validated; Fastmail package acceptance
  and legacy identity-branch removal remain open
- Owner: dynamic-agent-runner maintainers
- Related: [`repository-split`](../repository-split/spec.md),
  [`external-model-adapter-protocol`](../external-model-adapter-protocol/spec.md),
  [`local-model-runner-interface`](../local-model-runner-interface/spec.md),
  [`workflow-model-materials`](../workflow-model-materials/spec.md),
  [`model-execution-plugin-interface`](../model-execution-plugin-interface/spec.md)

## Objective

Let a client state the model composition pattern it wants to run, such as a
base model with a LoRA/PEFT overlay, and identify its sources. For common
patterns, the client supplies local paths or Hugging Face repository IDs; DAR
resolves the required files, validates compatibility, and chooses the matching
pattern-specific loader/runner internally. DAR may implement a distinct loader
for each general pattern; each loader handles any compatible model sources
following that pattern. A new model ID, repository, weight revision, or adapter
using a supported pattern must not require client-authored loader code or a
model-specific DAR source change. DAR continues to own material verification,
capability admission, generation bounds, lifecycle, and result normalization.

Hugging Face support is pattern-based, not a promise that every repository or
combination loads through one universal implementation. Pattern, source layout,
weight representation, task capability, and code trust are separate axes. DAR
documents supported combinations; naming a format or task below does not mean
that every combination is supported:

- **Composition:** standalone checkpoint; base plus PEFT/LoRA adapter; merged
  checkpoint; or model plus separately sourced components such as a tokenizer,
  processor, projector, or encoder.
- **Artifact layout:** one or more Hub repositories or explicit local paths,
  including sharded checkpoints. Pattern metadata determines the required
  file closure and component roles.
- **Representation/runtime:** ordinary Transformers weights and runtime-
  specific quantized formats such as GPTQ, AWQ, bitsandbytes, or GGUF. These
  formats are not interchangeable; DAR supports only combinations documented
  for an installed loader/runtime.
- **Task interface:** generation, embeddings, classification, reranking, and
  multimodal tasks have distinct input/output contracts. A repository ID alone
  does not establish that a workflow's requested capability is supported.
- **Loading behavior:** standard declarative loading, or client-selected
  repository code for models whose authors require custom Transformers code.
  These are separate patterns with different trust boundaries.

Fastmail currently has adapter-ID-specific model construction and profile
validation branches. `LocalModelRunner` already accepts host-supplied factories,
but profile creation/loading and `_create_model_adapter` still restrict
selection. `LocalModelPreparationCatalog` also keys recipes by exact model,
adapter, and runner IDs. This feature removes those per-model code gates for
supported patterns. Repository code is executable only through an explicit
client-selected custom-code pattern; workflow-package metadata cannot enable
it implicitly.

## Requirements

- **MUST** allow trusted host composition to provide a compatible adapter
  through a documented public DAR API and use a DAR-owned loader for each
  supported general pattern, without requiring client-authored loader code or
  changing DAR source for each new model ID, repository, weight revision, or
  PEFT adapter that fits that pattern.
- **MUST** let the client choose a documented model composition pattern (for
  example, a standalone model or a base model with a LoRA/PEFT overlay), then
  provide the sources used by that pattern. Treat source selection as trusted
  client/host input, not a value
  controlled by workflow-package content, model prompts, or untrusted runtime
  payloads. Accept an explicit set of local model paths or a list of Hugging
  Face repository IDs; do not require the client to provide DAR runner IDs,
  loader-profile IDs, internal adapter IDs, artifact digests, cache paths, or
  per-file role mappings when the selected pattern can infer them. When a
  supported pattern needs one exact file from a repository containing several
  valid alternatives, accept an optional filename on that source reference;
  the pattern validates that choice and still derives its role and loader.
- **MUST** make a recognized source request the normal resolution path. Do not
  require a separate model registration, per-model approval, or exact-identity
  allowlist entry before DAR can use a supported pattern. A deployment may
  impose its own source policy; that policy is not a per-model DAR release gate.
- **MUST** resolve the required file closure and supported loading pattern from
  the selected pattern and supplied sources using DAR-owned, documented
  metadata rules. The client identifies every source repository or local path
  set it authorizes. Metadata may infer component roles and validate
  relationships among those sources, but it must not authorize fetching an
  unlisted repository. Ask for an additional source only when the selected
  pattern requires one that is missing or ambiguous.
- **MUST** compute and retain the resolved revisions and content digests inside
  DAR for integrity, cache identity, and reproducibility. These values verify a
  selected material set; they are not a global allowlist that requires a DAR
  update when a model or weight version changes.
- **MUST** reuse the existing adapter and local-runner contracts where they
  apply; do not require the future isolated model-execution plugin ABI for
  host-owned in-process adapters.
- **MUST** select the loader from the requested pattern and available runtime
  capabilities. The client must not implement or register a loader for a model
  that fits a DAR-supported pattern.
- **MUST** validate loader registration identity and uniqueness by supported
  pattern/runtime capability, then validate source compatibility before
  loading. Model IDs, revisions, and adapter IDs identify resolved material;
  they are not per-model registration or admission keys. Missing, duplicate,
  or incompatible loaders fail closed without fallback.
- **MUST** preserve material digest/integrity checks, approved execution
  descriptors, resource and generation limits, tracing, lifecycle, and
  normalized results under DAR control.
- **MUST** keep changing model/weight/PEFT revisions in the resolved material
  binding when they conform to a supported pattern; they must not require a DAR
  source change.
- **MUST** keep standard declarative patterns from executing repository code
  implicitly. For those patterns, custom-code loading remains disabled unless
  the client explicitly selects the custom-code pattern.
- **MUST** provide a client-selected custom-code pattern for Hugging Face
  repositories that require repository-provided model or processor code. The
  selected repository code runs as client-authorized code in the client
  process; the client owns the consequences of enabling it. DAR must not add a
  per-repository review, registration, or release gate. DAR still applies its
  execution limits, material integrity, lifecycle, tracing, and result
  handling to the run.
- **MUST NOT** let adapter or repository metadata silently enable custom code,
  select a different source, or override DAR runtime policy.
- **MUST NOT** scan outside the paths supplied by the caller or infer authority
  to download repositories that the caller did not identify. An explicit
  Hugging Face source request authorizes resolving that source under the
  deployment's ordinary network policy; no additional confirmation is needed
  for a recognized pattern unless the deployment requires it.
- **SHOULD** support offline tests with fake factories and model dependencies;
  no network or live model load is required for ordinary tests.

## Initial Pattern Matrix

The first implementation registers four reusable patterns, each with a fixed
ordered source-slot definition and loader contract:

| Pattern | Ordered source slots | Runtime contract | Task |
| --- | --- | --- | --- |
| \`transformers-causal-lm-v1\` | model | DAR standard Transformers runner; standard code only | text generation |
| \`transformers-causal-lm-peft-v1\` | base, adapter | DAR Transformers/PEFT runner; standard code only | text generation |
| \`transformers-peft-single-image-v1\` | base, adapter | DAR Transformers/PEFT runner; standard code only | text plus one image |
| \`llama-cpp-single-gguf-v1\` | model | DAR llama.cpp runner; one GGUF artifact | text generation and tool calls |

The first three Transformers patterns require root `config.json`, a standard
tokenizer file set, and either one standard weight file or one indexed shard
set. Indexed shard names must be contiguous, and the bounded index JSON's
`weight_map` must reference exactly the selected shard filenames. The PEFT
patterns additionally require `adapter_config.json` and one adapter weight
file or a complete indexed adapter shard set. The single-image pattern retains
its closed current profile: the existing two safetensors base shards, index,
processor/tokenizer files, chat template, and one safetensors adapter. The
llama.cpp pattern accepts exactly one `.gguf` file from its single source. If
its repository contains multiple quantizations, the client may provide the
filename on the repository source; DAR verifies that the file exists and is a
GGUF before downloading it. Without a filename, multiple quantizations remain
ambiguous and fail before file download. The filename selects only within the
listed repository and does not supply a role, revision, digest, or loader.
These rules identify standard file closure; loader compatibility checks remain
a separate runtime gate.

The pattern catalog and source-slot order are DAR-owned. New model IDs,
repositories, revisions, and LoRA adapters that satisfy one row use the same
pattern without client loader code or per-model DAR registration. Adding a new
composition, artifact layout, runtime, or task interface requires a new
DAR-owned pattern and its compatibility tests. The first slice does not claim
support for every Transformers architecture, quantization format, multimodal
processor, embedding, classifier, reranker, or repository-code implementation.
Those are separate pattern additions, not model-identity allowlists.

## Acceptance criteria

The ordinary client request should amount to: “run this workflow using a
base-plus-LoRA model from these local paths” or “use this pattern with these
Hugging Face repository IDs.” The pattern tells DAR how the sources relate;
DAR resolves files, chooses its pattern-specific loader/runner, and handles
registration, cache identity, and integrity metadata internally. Adding a
loader for a new reusable pattern is DAR work; using that pattern with another
compatible model is client configuration. The request must become the existing
sealed model-material lock during workflow construction, before the package is
finalized. A different selected model material creates a new workflow package
revision, but does not require a DAR source or model-identity update.

1. Given a `base-plus-LoRA` pattern and local paths or Hugging Face IDs for its
   base and adapter, DAR validates their compatibility, resolves the complete
   file closure, and selects the DAR-owned loader/runner for that pattern
   without client-authored loader code, runner/profile IDs, or digests.
2. Given a newer model ID or revision using the same pattern, DAR accepts it
   without a model-specific source change or global exact-identity allowlist
   update.
3. Given another documented pattern, such as a standalone model or a model
   with a separate processor/projector, DAR resolves its required source set
   through the same client-facing request shape.
4. Given missing, ambiguous, incompatible, or unsupported sources, DAR asks
   only for the missing source or reports a bounded reason before loading; it
   never silently selects another model.
   Given a multi-quantization GGUF repository, an explicit existing `.gguf`
   filename selects exactly that file; an absent or invalid selection fails
   closed before download.
5. Given a standard pattern, DAR does not execute repository code. Given an
   explicitly selected custom-code pattern, DAR loads code only from the
   client-identified Hugging Face source and reports its resolved revision and
   digest as part of the run's material identity.
6. Given a new model or adapter that fits a supported composition, artifact,
   runtime, and task-interface combination, DAR supports it without a
   model-specific source change or client-authored loader. Unsupported
   combinations produce a bounded compatibility reason rather than an
   exact-identity rejection. A new reusable pattern may require a new
   DAR-owned loader, but clients using it provide only the pattern and sources.
7. Existing built-in host compositions and `LocalModelRunner` integrations
   remain compatible or have a documented versioned migration.

## Boundaries and open design questions

- Trusted host composition controls adapter availability; workflow packages
  may select only registrations already admitted by the host policy.
- Keep host plugin loading, package installation, and automatic code discovery
  out of scope. This spec does not implement the isolated model-execution
  plugin ABI. Client-selected custom code is an explicit source-loading
  pattern, not a DAR-discovered provider.
- **PROPOSED:** keep loader registration metadata internal to DAR and the
  configured host. Key it by supported pattern and runtime/task capability,
  not model ID, repository ID, revision, or adapter ID. The client supplies
  source references and a workflow/run request, not the registration record or
  callable.
- For local sources, accept only explicit caller-provided files/directories and
  the current caller-provided roots; do not scan arbitrary filesystem
  locations. For Hugging Face sources, accept repository IDs and resolve only
  the closure required by the recognized pattern under the deployment's normal
  network policy. The client does not first register or approve each model.
- Local source input names each file or directory to include. DAR enumerates
  only those inputs and hashes the resolved closure; symlink traversal and
  containment behavior must be specified before implementation. Hub input
  lists every repository ID the client authorizes; a metadata reference to an
  unlisted repository is reported as a missing source, never fetched
  implicitly.
- **APPROVED — resolve at workflow construction:** the user selected this
  boundary on 2026-11-27. DAR resolves the client-selected pattern and sources
  before package finalization, then seals the exact immutable material lock in
  the workflow package. Another repository, model revision, or adapter fitting
  the same supported pattern uses the same DAR loader without a DAR source
  update. Intentionally changing the selected model material creates a new
  workflow package revision. Do not resolve or replace model sources at
  invocation or after package identity is committed.
- **APPROVED — host-bound local material:** selected by the user on
  2026-11-28. During construction, DAR resolves only caller-supplied local
  paths, hashes the complete selected file closure, and stores immutable
  material in a DAR-owned content-addressed store on that host. The workflow
  records path-free material identity and contains neither absolute paths nor
  model weights. A workflow using local material can execute only on a host
  with the same host-store identity and exact stored objects. Copying the lock
  or workflow package to another host does not make its local sources
  portable. Otherwise execution fails with the bounded
  `material_unavailable` reason; DAR does not scan, fetch, or replace the
  source. The store root is `<host_state_root>/model-content-store`, opened by
  the public `host_model_content_store(...)` helper at both construction and
  execution. Reconstruct the workflow on another host to use local material.
  Hugging Face inputs remain portable repository references pinned by DAR
  during construction.
- **APPROVED — source request shape:** approved by the user on 2026-11-29.
  The client supplies a documented `pattern` and an ordered `sources` list.
  Each source is either a Hugging
  Face repository ID or a local file/directory path. The selected pattern
  defines the meaning and count of source positions (for example, position 1
  is the base and position 2 is the LoRA adapter); callers do not provide
  runner IDs, loader-profile IDs, digests, cache paths, or per-file roles.
  Pattern metadata may infer roles and required files only from those listed
  sources.
- **APPROVED — local input enumeration:** approved by the user on 2026-11-29.
  Resolve each supplied path once at construction. A file input includes only
  that file. A directory input
  includes regular files recursively in deterministic relative-path order;
  reject symlinks, sockets, devices, and other non-regular entries. Reject
  paths that are missing or unreadable. This gives a closed file set without
  following links outside the caller-selected tree.
- Keep physical local paths and credentials out of workflow packages. Bind
  resolved revisions and file digests into the immutable package lock before
  package identity is committed; never treat those values as a global model
  allowlist.
- Model revisions and hashes are generated from the resolved material set.
  They bind the selected run and cache result but do not define which model IDs
  DAR supports.
- DAR owns reusable pattern loaders and their declarative source resolution.
  The client owns the decision to select the custom-code pattern and source;
  client-authored loader code is unnecessary when a DAR pattern loader applies.
  DAR does not review or register each repository. Runtime compatibility
  remains bounded by installed loader/runtime capabilities.
- `runner.py`'s Fastmail-specific terminal-output behavior is a separate
  workflow semantic and must be removed through the MCP/workflow migration;
  this model-registration contract must not encode it as adapter metadata.
- Pattern selection must not expose DAR runner/profile IDs. The resolution
  boundary, host-bound local material policy, ordered typed source list, and
  strict local directory enumeration are approved. The supported
  pattern/runtime/task matrix is bounded by the loader patterns implemented
  and documented in the accompanying task plan. The existing
  `workflow-model-materials` and `local-model-runner-interface` contracts must
  be revised or explicitly superseded before implementation.
- **WONT:** weaken material verification or replace it with model IDs,
  repository names, or adapter-provided digests.

## Validation checklist

- [x] Trace profile creation/loading, adapter factories, and public runner
  contracts. `LocalModelRunnerCatalog` already admits host runners; profile
  create/load still has a fixed adapter-ID allowlist and digest-binds
  `runner_id`, model identity, requirements, and capabilities. The legacy
  preparation catalog also keys recipes by exact model/adapter/runner IDs;
  source artifacts already carry roles, Hugging Face repository/file/revision,
  and SHA-256 fields.
- [x] User selected workflow-construction-time source resolution; exact
  decision is recorded above. No source-request or local-path materialization
  API is approved by this choice alone.
- [x] User selected host-bound local material storage: immutable files are
  retained in a DAR-owned host store and local-material workflows require the
  same store identity and exact objects at execution. Copying the workflow
  package to another host does not transfer or substitute its local sources.
- [x] User approved the ordered source-list request shape and strict local
  directory enumeration policy on 2026-11-29.
- [x] Add fake-only tests for acceptance criteria 1–6, first observing RED for
  a base-plus-LoRA request, source compatibility checks, changing model
  revisions within one pattern, and rejection of unsupported patterns. T1–T3
  cover the four initial patterns and profile/runtime selection with different
  model identities; end-to-end package execution remains T4.2.
- [x] Run focused model/host tests, full pytest, Ruff, and affected docs checks.
  The focused host/runtime suite passed 162 tests; the full DAR suite passed
  3,251 tests, with 1 skipped and 7 deselected; Ruff passed. The docs build
  passed earlier in this implementation series.
- [ ] Update the repository-split inventory and hold adapter source removal
  until this contract is approved, released, and consumed by the adapter repo.
