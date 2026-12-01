Provider-neutral model adapter contracts
=========================================

The public ``dynamic_agent_runner`` package exposes immutable contracts for
caller-owned model adapters. A host supplies the exact adapter binding and
retains ownership of the model runtime, processor, codec, memory and execution
time limits. DAR validates capability admission, request and result values,
signals cooperative cancellation, revokes invocation-scoped media access, and
publishes only validated media outputs. DAR does not forcibly stop trusted
in-process inference or reclaim runtime-owned memory.

Generation
----------

Build a descriptor with one exact capability variant for each supported
operation, input-modality combination, and output mode. Generation requests
carry ordered text, JSON-state, or opaque media-reference parts and immutable
JSON-compatible generation parameters. Media bytes are resolved only through
the invocation context. Outputs are staged through its publisher and become
available to the host only after result validation.

Decision
--------

Decision requests carry ordered questions with declared answer kinds and,
where applicable, option IDs, units, and inclusive numeric bounds. Results
must preserve adapter identity, question identity, cardinality, and order.
Typed answers keep extraction, parse failure, missing values, no-match,
probability, confidence, ranking scores, and abstention distinct. Evidence
references exact request parts and uses half-open text spans, normalized image
or video regions, integer video timestamps, or millisecond audio intervals.
Unsupported evidence mappings must be omitted rather than guessed.

The legacy ``dar.external-model.v1`` protocol remains text-only and keeps its
wire contract. Existing decision adapters keep their current constructors and
behavior through explicit compatibility projections.

Interoperability fixture
------------------------

The deterministic fixture at
``tests/fixtures/model-adapter-contracts/public_fixture.py`` demonstrates
text generation, a multimodal request/result, and a typed decision using only
public package exports. It uses no model runtime or live provider.
