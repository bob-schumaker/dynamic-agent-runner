# LiteLLM-Only Codex Transport Validation

## Metadata

- Feature slug: `litellm-only-codex-transport`
- Status: transport postponed; LiteLLM baseline update completed; exact 1.112.1
  feasibility probe failed
- Spec: `spec.md`
- Plan: `plan.md`
- Tasks: `tasks.md`

## Commands

| Command | Result | Notes |
| --- | --- | --- |
| `pre-commit run rumdl --files specs/litellm-only-codex-transport/spec.md specs/litellm-only-codex-transport/plan.md specs/litellm-only-codex-transport/tasks.md specs/litellm-only-codex-transport/validation.md specs/litellm-only-codex-transport/decision-log.md specs/README.md` | pass | 2026-09-05 readiness review. |
| `poetry run pytest tests/test_openai_client.py -q` | not run | T001, T002, T005-T007, T009. |
| `poetry run pytest tests/test_litellm_provider_adapter.py -q` | not run | T002-T004, T006, T008, T010-T011. |
| `poetry run pytest -q` | not run | Required before live acceptance. |
| `poetry run ruff check src tests` | not run | Required before live acceptance. |
| `poetry update litellm` | pass | 2026-12-02; resolved LiteLLM 1.112.1 under `>=1.112.0,<1.113.0`. |
| offline 1.112.1 ChatGPT Responses transform probe | blocked | 2026-12-02; DAR renderer and identity boundaries are violated; no network or model call. |

## Traceability Matrix

| Requirement | Task(s) | Test/Check | Result |
| --- | --- | --- | --- |
| Transport feasibility gate | T000, P3 | exact-artifact offline probe | blocked on LiteLLM 1.112.1 |
| FR-1 resolver ownership and precedence | T001, T006, T007 | focused OpenAI-client tests | not run |
| FR-2 LiteLLM factory selection | T002, T007 | patched SDK-constructor tests | not run |
| FR-3 renderer, conflicts, auth, and headers | T002-T004, T008, T010-T011 | factory/final-callable/transform tests | not run |
| FR-4 catalog and redaction | T005-T006, T009 | injected HTTPS catalog tests | not run |
| FR-5 legacy-path removal | T014 | source/export/factory search plus regression suite | not run |
| FR-6 offline and live gates | T000, T006, T010-T013 | command results and redacted receipt | blocked |

## Contract Conformance

The implementation validation gates are inactive. The Feasibility Receipt is
preserved as the required re-entry evidence for any future revival.

- Credential discovery: not run; preserve DAR's existing precedence and secret
  redaction.
- Model execution: not run; LiteLLM must be the only ChatGPT/Codex request path.
- Model catalog: not run; DAR private HTTPS callable only.
- Header policy: blocked; bearer plus optional account ID only, with
  case-insensitive rejection of conflicting caller identity options.
- MCP OAuth: out of scope; no shared credential lifecycle changes allowed.

## Live Acceptance Gate

This is a manual, opt-in acceptance. Do not run it from CI or without explicit
user authorization. Before running, add the exact disposable-account command,
environment prerequisites, redaction plan, and expected checks here. Record no
token, account ID, raw headers, or raw model output.

Required receipt facts:

- resolved credential source and selected provider, without secret values;
- catalog listing result and visible/default-model outcome;
- text completion result classification;
- function-call and matching tool-result follow-up classification;
- confirmation that no unauthorized ambient auth/session/originator identity
  was observed; and
- date, LiteLLM version, command exit status, and reviewer acceptance.

The receipt must also name expected visible model IDs/default, verify each tool
call/result correlation, state request-count cap and timeout, classify any
non-secret failure, and include reviewer pass/fail signoff.

## Feasibility Receipt

### LiteLLM 1.112.1 (2026-12-02)

- Dependency decision: owner-approved baseline update to `>=1.112.0,<1.113.0`
  regardless of the transport probe; Poetry resolves 1.112.1.
- Artifact identity: installed distribution `litellm==1.112.1`; SHA-256 of
  installed `litellm-1.112.1.dist-info/RECORD` is
  `b78a47274a84d7f86c76d6732a1f98c3728738e298171f0d0791374edbc4e097`.
  The locked macOS ARM64 wheel SHA-256 is
  `e84cb1b6c85519dd93daaab8313fa193536f783b78c7df5b42620ed24ed7223b`.
  SHA-256 of `poetry.lock` is
  `079ad9b50c8d83a3fc5c5357d63995c93d3c2702c37f6dca9a6e927317a6e439`.
- Release evidence: PyPI lists 1.112.1 on 2026-12-02, after 1.112.0 on
  2026-12-01, and shows verified Trusted Publishing provenance. The LiteLLM
  changelog page still lists 1.112.0 as its latest stable changelog entry.
  Sources: [PyPI 1.112.1 release](https://pypi.org/project/litellm/1.112.1/)
  and [LiteLLM changelog](https://docs.litellm.ai/release_notes).
- Inspected boundary: `ChatGPTResponsesAPIConfig.__init__`,
  `validate_environment`, and `transform_responses_api_request` in
  `litellm.llms.chatgpt.responses.transformation`; helper seams
  `ensure_chatgpt_session_id`, `get_chatgpt_default_headers`, and
  `get_chatgpt_default_instructions` in `litellm.llms.chatgpt.common_utils`.
- Probe setup: constructed an injected fake authenticator whose token/account
  methods fail if called; used synthetic DAR token/account/input sentinels;
  patched session UUID creation to fail, then ran a capture pass. The transform
  path made no network, filesystem, authenticator, or device-login call.
- Result: **blocked**. The transform replaced DAR instructions with LiteLLM's
  bundled Codex instructions, forced `stream=true` and `store=false`, and added
  `reasoning.encrypted_content`. Environment validation reached the patched
  session-ID seam; the capture pass added `originator`, `user-agent`, and a
  generated `session_id` alongside DAR auth/account headers. The patched
  default `Authenticator` constructor is also an active constructor path.
- Decision: keep the direct-SDK Codex transport. Do not begin factory cutover;
  the dependency baseline update remains complete and is not rolled back.

### Historical LiteLLM 1.98.0 (2026-09-05)

- Date: 2026-09-05
- Lockfile-resolved package: LiteLLM `1.98.0`; `pyproject.toml` then permitted
  `^1.97.0`, so it was not a runtime pin.
- Inspected upstream boundary: `ChatGPTResponsesAPIConfig.__init__`,
  `validate_environment`, and `transform_responses_api_request`; the ChatGPT
  `Authenticator` and default-header/instruction helpers.
- Result: blocked. The transform constructs/calls its authenticator, obtains
  ambient token/account values, creates session/originator identity, and adds
  upstream instructions despite DAR token/header input. Its authenticator can
  read/write state, refresh, and invoke device login.
- Upstream-release research: blocked. The current upstream `main` source still
  constructs the authenticator, calls `get_access_token()` and
  `get_account_id()`, creates a session ID, and prepends default instructions.
  No conforming released or current-main configuration was identified.
- Required next evidence: P3 selects a version/configuration, then T000 records
  a passing no-network probe against that exact package artifact.

## Out-of-Scope Check

- No login, refresh, account picker, or Codex credential writes.
- No generic OAuth refactor or MCP OAuth behavior change.
- No workflow schema, executor-routing, or generic-provider change.
- No live network access in unit tests.

## Residual Risks

| Risk | Owner | Gate or follow-up |
| --- | --- | --- |
| LiteLLM upstream transform changes | runtime maintainer | exact-version probe, transform tests, and live receipt |
| Required unknown identity header | user and runtime maintainer | spec amendment before cutover |
| Catalog protocol differs from current client | runtime maintainer | T005/T008 and live receipt |
