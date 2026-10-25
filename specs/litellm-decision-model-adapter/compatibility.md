# LiteLLM System One Route Compatibility

## Admission Rule

A route is admitted only when the receiver has verified its exact model string,
LiteLLM version, call mode, supported answer types, minimum option count, and
tokenizer binding. The receiver records an opaque evidence ID and marks its
route profile `verified`. DAR checks that binding but does not validate this
file or independently prove the receiver's evidence.

The lockfile resolves LiteLLM `1.106.3`, within the feature's declared
`>=1.106.3,<1.107.0` constraint. This is the SDK baseline; it does not verify
any provider route.

## Route Candidates

### D3-Lite

- Admission: candidate; not admitted.
- Exact LiteLLM model string: not established.
- LiteLLM version: no route-specific verification; SDK baseline is `1.106.3`.
- Call mode and supported answer types: not verified.
- Minimum options and tokenizer binding: not verified.
- Compatibility evidence ID: none assigned.
- Evidence: no route-specific compatibility evidence is recorded here.

### Perplexity Decider (PPLX)

- Admission: candidate; not admitted.
- Exact LiteLLM model string: not established.
- LiteLLM version: no route-specific verification; SDK baseline is `1.106.3`.
- Call mode and supported answer types: not verified.
- Minimum options and tokenizer binding: not verified.
- Compatibility evidence ID: none assigned.
- Evidence: no route-specific compatibility evidence is recorded here.

## Admission Record Fields

Before a receiver marks any route `verified`, record its exact LiteLLM model
string, SDK version, call mode, supported answer types, minimum options,
profile-specific tokenizer, evidence ID, and the evidence supporting those
claims. Candidate names alone do not establish any of these values.

No live provider compatibility call was performed for this record.
