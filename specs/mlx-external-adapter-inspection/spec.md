# MLX External Adapter Inspection Contract

## Metadata

- Feature slug: `mlx-external-adapter-inspection`
- Mode: light
- Status: implemented; released-version compatibility remains under T009
- Owner: dynamic-agent-runner maintainers
- Related: [`repository-split`](../repository-split/spec.md),
  [`external-model-adapter-protocol`](../external-model-adapter-protocol/spec.md),
  [`local-model-runner-interface`](../local-model-runner-interface/spec.md)

## Objective

Allow the separately distributed adapter package to project DAR's public MLX
local adapter onto the external adapter protocol without importing DAR-private
helpers or reproducing its platform, tool-codec, material, and health policy.

## Requirements

- **MUST** provide a documented public way for a trusted adapter package to
  obtain the MLX native adapter's model identity inputs, declared execution
  capabilities, platform/runtime health, and bounded material availability.
- **MUST** preserve DAR's existing platform restriction, local-material
  verification, model identity, tool-codec compatibility, health redaction, and
  generation policy.
- **MUST** keep model-family codecs and optional MLX runtime dependencies in
  adapter packages; generic platform and local-material policy remains DAR-owned.
- **MUST NOT** expose private objects or mutable internal state as an extension
  contract, or allow adapter metadata to bypass DAR execution checks.
- **SHOULD** permit offline tests with injected backends and fake health/material
  state; no model download or live generation is needed for ordinary tests.

## Acceptance criteria

1. A separately installed adapter can create the MLX external wrapper using
   documented DAR APIs only.
2. Unsupported platform, missing material/runtime, and incompatible tool codec
   produce the same fail-closed behavior as the current DAR factory.
3. A compatible adapter reports stable identity/capability metadata, and its
   calls still pass through DAR's existing external facade.
4. Existing direct MLX local adapter behavior remains compatible or has a
   documented versioned migration.

## Boundaries and open design questions

- This is an inspection and wrapper boundary, not a new model loader or plugin
  discovery mechanism.
- Add the immutable metadata record
  `MLXExternalAdapterMetadata` and public helpers
  `describe_mlx_external_adapter(native_adapter)` and
  `probe_mlx_external_adapter(native_adapter)` in `mlx_models.py`. Both helpers
  accept the sync or async DAR-native MLX adapter. The record contains exactly
  the single model alias, DAR-computed canonical model identity, model format,
  capability set, response-format set, and tool-call compatibility result. It
  contains no path, loader, backend, codec, or mutable config object. The probe
  returns the existing `ExternalModelAdapterHealth` with only bounded
  status/reason values for platform, material, and runtime. The adapter package
  builds its public external descriptor from this record and delegates calls
  through DAR's existing external facade.
- The metadata helper must compute the canonical identity using the same DAR
  identity inputs as invocation, without exposing those inputs. The health
  helper must not download material or import/load the MLX backend.
- Platform, material, identity, codec, and request checks remain authoritative
  inside the native MLX adapter at invocation time. Description and health
  results cannot authorize or bypass execution.
- The new surface must be released in DAR before the adapter package exposes
  these wrappers. The user selected `>=0.1.29,<0.2.0` as the target minimum;
  released DAR 0.1.28 does not contain this contract.
- The user approved the proposed public names, immutable fields, and health
  reason codes on 2026-11-28.
- Keep the runtime checks authoritative inside DAR even if the adapter package
  computes a descriptor from public metadata.

## Validation checklist

- [x] Trace current MLX factory behavior and identify the exact public seam
  needed by each check. The current wrapper reads `_sync_adapter`, `_config`,
  `_tool_codec`, `_backend`, `_platform_system`, and `_resolved_model_path`, and
  calls private platform/codec helpers in `mlx_models.py`.
- [x] Add fake-only tests for metadata and health, first observing RED for the
  missing public helpers and then passing with fake backends and material;
  existing migration tests cover wrapper compatibility.
- [x] Verify from an installed adapter wheel beside a local DAR validation
  wheel containing the approved helpers. The complete adapter suite passed
  (191 tests); this does not establish compatibility with released DAR 0.1.28.
- [x] Run focused MLX tests, Ruff, and affected docs checks. Installed-wheel
  verification passed with the local validation wheels as recorded above.
  Released-DAR compatibility remains tracked by repository-split T009; final
  distribution packaging remains T019.
