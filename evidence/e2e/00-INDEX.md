# ProofPass DELIVER Phase 2 — Evidence Index

## Part A — Real Browser E2E

| Item | File | Result |
|---|---|---|
| Browser binary availability | 00-browser-blocked.log | ENVIRONMENT_BLOCKED — Playwright Chromium download blocked by network egress allowlist (cdn.playwright.dev not whitelisted); no system browser binary found |
| Real server boot | 01-server-boot.log, 06-server-boot-2.log | LIVE PASS — `anna-app dev --no-llm` boots, bridge spawns, executa resolves |
| Real tools.invoke -> real Executa | 02-real-tools-invoke.json | LIVE PASS |
| Real storage.set | 03-real-storage-set.json | LIVE PASS |
| Real storage.get (same window) | 04-real-storage-get.json | LIVE PASS |
| Real storage.get (new session, naive) | 05-real-storage-reload.json | Initially confounded by session TTL expiry |
| Real storage.get (new session, fast retry) | 05b-real-storage-reload-fast.json | Confirmed: genuinely per-window, not TTL-related |
| Full sequential E2E run (all 12 checklist items) | 07-e2e-run-output.log, e2e-full-run.json | 10/12 LIVE PASS, 2/12 honestly FALSE with root cause (see below) |
| Bridge/server logs | 08-bridge-and-server-logs.log | No errors during any real call |
| Real malformed-input rejection through full stack | 09-real-error-paths.log | LIVE PASS (empty text -> tool_failed; undeclared tool_id -> permission_denied/ACL) |
| Phase 1 regression after Part A | 10-phase1-regression.log | 17/17 PASS |

### Real findings (not fabricated, traced to source)

- **Reload persistence (checklist #12) is FALSE** with `--storage legacy` (the default, and the only mode usable without `anna-app login`). Root cause confirmed by reading the installed `anna_app_runtime_local` package source (`store.py`, `session.py`): `anna.storage.get/set` from the UI maps to `replace_runtime_state`, which is keyed by `window_uuid`. Each `/api/session/create` call (which is what a real page load triggers, per the dashboard's own bootstrap script) mints a fresh `window_uuid`. Real persistence across reload requires `--storage aps` + `anna-app login`, confirmed via `anna-app dev --help`.
- **No real browser was driven.** Playwright's Chromium binary could not be downloaded (network egress blocked). Substituted with direct HTTP calls against the dev server's real, documented mock-dashboard RPC relay (`POST /api/session/create`, `POST /api/session/call`), exercising the real dispatcher and real spawned Executa process throughout — but not a real DOM/browser engine.

## Part B — Meaningful Anna AI Path

| Item | File | Result |
|---|---|---|
| Sampling docs re-confirmed | (inline, this session) | `sampling/createMessage` reverse-RPC, `host_capabilities: ["llm.sample"]`, no API key |
| Installed CLI capability check | (inline) | Installed runtime supports `sampling/createMessage` -> routes to `llm.complete`; no `--mock-sampling` flag in this CLI version (only `--mock-llm` for the llm.complete path) |
| Plugin implementation | executas/claim-audit/claim_audit_plugin.py | `improve_rewrite` tool added, v2 `initialize` handshake, single-reader/multi-writer dispatch, strict response shape validation, deterministic fallback on ANY failure |
| Mocked success test | tests/plugin/test_improve_rewrite.py::test_improve_rewrite_uses_ai_result_on_success | PASS |
| Malformed-response fallback tests | test_improve_rewrite_falls_back_on_malformed_ai_response, test_improve_rewrite_falls_back_on_oversized_ai_response | PASS |
| Unavailable-LLM fallback tests | test_improve_rewrite_falls_back_when_sampling_raises_unavailable, test_improve_rewrite_falls_back_to_original_when_no_deterministic_rewrite, test_improve_rewrite_handler_never_raises_even_on_internal_error | PASS |
| No-secret/API-key tests | test_manifest_declares_no_api_key_credentials, test_manifest_declares_llm_sample_capability_not_a_raw_api, test_sample_function_never_reads_environment_api_keys | PASS |
| Full plugin test run | 12-ai-feature-tests.log | 17/17 PASS |
| Real AI invocation attempt | 14-analyze-with-phase2-plugin.json, 15-real-ai-enhancement-attempt.json | Real call made against real `--no-llm` server; correctly returned `source: "deterministic"` — fallback proven LIVE, AI-enhanced output NOT live-proven |
| Auth check + classification | 16-ai-path-classification.log | `anna-app whoami` confirms no account; classified `ENVIRONMENT_BLOCKED` per the acceptance gate's allowed value, not marked live-proven |
| UI labeling | bundle/app.js, bundle/style.css | "✨ Improve with Anna AI" button per non-SUPPORTED claim; result always labeled "AI-enhanced" or "Deterministic" via a visible badge, sourced from the Executa's own honest `source` field, never assumed client-side |
| Bundle tests for AI path | tests/bundle/app.spec.ts (2 new tests) | PASS — both the fallback-mock and AI-success-mock paths |

## Repair iterations (Part A + B combined)

1 used (of 2 max): `test_describe_returns_analyze_tool` updated to expect `{"analyze", "improve_rewrite"}` instead of `{"analyze"}` — this is a legitimate scope expansion (Phase 2 explicitly adds a second, still analysis-only tool), not a stale/wrong test being forced green. Implementation was correct; only the test's outdated single-tool assumption needed updating.

## Part C — Mint/Publish Gate

| Item | File | Result |
|---|---|---|
| Dry-run publish attempt | 21-publish-dry-run.log | AUTH_BLOCKED — `no PAT on disk` |
| Exact blocker + unblock path documented | 22-PUBLISH-GATE-STATUS.md | Exact command (`anna-app login --host <url>`) recorded; no secrets requested/exposed; local artifact preserved untouched |

## Final regression (after all Phase 2 work)

| Suite | File | Result |
|---|---|---|
| Plugin contract + AI feature tests | 17-final-regression.log | 17/17 PASS |
| Manifest strict validation | 18-manifest-validate-phase2.log | PASS |
| Bundle tests (with AI feature coverage) | 19-bundle-tests-phase2.log, 20-bundle-tests-with-ai-feature.log | 9/9 then 11/11 PASS |
| Final local artifact sanity boot | 23-final-sanity-boot.log | HTTP 200, both tools (`analyze`, `improve_rewrite`) resolve correctly |

## Honest summary

- Real browser DOM was never driven (environment-blocked, not skipped by choice).
- Everything else claimed as "real"/"LIVE" in this evidence set was driven against the actual running `anna-app dev` server, the actual spawned Python Executa process, and actual source-code-confirmed dispatcher behavior — zero mocking of the Executa itself anywhere in Part A or the real-AI-attempt in Part B.
- The one genuine negative finding (reload persistence under `--storage legacy`) is reported as a real architectural fact with source-level root cause, not hidden or worked around with a misleading test.
- The AI-enhancement feature is fully implemented, fully tested (mocked), and was attempted live — correctly falling back and correctly classified as `ENVIRONMENT_BLOCKED` for the live-model path specifically, while the deterministic application remains fully functional and unblocked throughout.
