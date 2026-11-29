# Host Model Adapter Composition Plan

Status: Approved for implementation on 2026-11-29.

## Outcome

At workflow construction, DAR accepts a trusted request containing a pattern
and ordered typed sources. DAR resolves the required source closure, stores
local files in its host-bound content-addressed store, and emits the existing
sealed model-material lock. Callers never select a runner/profile or supply
file roles, revisions, or hashes.

The initial pattern set is:

| Pattern | Sources in order | Execution |
| --- | --- | --- |
| transformers-causal-lm-v1 | model | Standard Transformers causal text generation |
| transformers-causal-lm-peft-v1 | base, adapter | Standard Transformers causal text generation with PEFT |
| transformers-peft-single-image-v1 | base, adapter | Existing bounded one-image Transformers/PEFT interface |
| llama-cpp-single-gguf-v1 | model | Existing bounded llama.cpp text/tool interface |

Each pattern owns its file-closure rules, source count/order, compatibility
checks, runner contract, and execution descriptor. Unsupported architectures
and ambiguous file layouts fail with bounded construction errors. A new model
or revision that satisfies an existing pattern does not require model-specific
DAR registration.

## Work sequence

1. Extend canonical model-material locks with v3 local content-store sources,
   preserving v1/v2 bytes and behavior and retaining the v1 loader-profile
   identity. Add fake-only parser and admission
   tests before implementation.
2. Add typed composition requests and an internal DAR-owned pattern registry.
   Prove slot count/order, pattern selection, and model-identity independence
   with fake-only tests before implementation.
3. Implement strict local path enumeration and a host-owned content-addressed
   store. Reject symlinks, non-regular entries, missing paths, and unreadable
   files. Prove path-free lock output, immutable stored bytes, store identity,
   and host-bound failure behavior.
4. Inventory only the caller-listed Hugging Face repositories, pin each
   immutable commit, let the DAR-owned pattern select required filenames, then
   download and hash only those selected files. A source may provide a filename
   only when its selected pattern supports choosing one exact file; the pattern
   validates it and derives the role. Never fetch a repository omitted from the
   request. No live Hub access is required in ordinary tests.
5. Resolve each approved request into a sealed lock at construction and route
   it through the existing exact execution binding and receiver runner
   registry. The selected pattern maps internally to one closed runner/profile
   pair. Keep invocation-time model replacement unavailable.
6. Replace exact model/profile selection branches with the pattern-owned
   selection path where required for the two repository-split integrations.
   Keep existing package APIs and v1/v2 lock admission compatible.
7. Run focused tests, the full DAR suite, Ruff, docs, and a local-wheel
   installed-package check. Then consume the local DAR wheel in Fastmail
   extraction/acceptance before marking T010b2 complete.

## Trust and compatibility

The construction request is trusted host/client input and is consumed before
package identity is committed; it is not a runtime field or an embedded
request file. Hugging Face IDs authorize only the listed repositories.
Resolved revisions and hashes remain exact integrity data in the lock.
Local-source locks include the host store instance ID and are not portable.
No custom repository code runs through the standard patterns.

Existing workflow packages using model-material formats v1 and v2 remain
valid. A Hugging Face-only request may produce v1; v3 is required when any
local source is selected. DAR continues to
own runtime selection, resource bounds, generation lifecycle, tracing, and
result normalization.

## Verification

- Fake-only tests fail before implementation for malformed v3 sources, wrong
  store IDs, missing CAS objects, source-slot mismatch, ambiguity, and
  incompatible model metadata.
- Focused construction and runner tests pass without network, a live model, or
  model framework imports.
- Existing v1/v2 canonical test vectors remain byte-for-byte unchanged.
- Full DAR tests, Ruff, affected docs checks, and the local-wheel sibling
  invocation tests pass.
