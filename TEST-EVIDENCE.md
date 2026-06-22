# TEST-EVIDENCE — ProofPass

Compact summary. Raw logs are under `evidence/`.

## Final test run (post tool_id swap, post-freeze verification)

```yaml
plugin_tests: "17/17 PASS"
bundle_tests: "11/11 PASS"
total: "28/28 PASS"
manifest_strict_validation: PASS
final_local_boot: "HTTP 200 (anna-app dev --no-llm, executa resolves as tool-faadil-claim-audit-zx7usfbg)"
```

## Plugin test breakdown (tests/plugin/)

| File | Tests | Covers |
|---|---|---|
| test_claim_audit_contract.py | 8 | describe, 2-tool contract (analyze + improve_rewrite, no review-action tools), valid invoke + schema, seeded deterministic input, empty/missing-arg/unknown-tool/malformed-JSON rejection |
| test_improve_rewrite.py | 9 | mocked AI success, malformed-response fallback (2 cases), unavailable-LLM fallback (3 cases), no-secret/API-key checks (3 cases) |

## Bundle test breakdown (tests/bundle/app.spec.ts)

| Test | Covers |
|---|---|
| tools.invoke success | Real ACL-checked invocation through mounted host mock |
| tools.invoke ACL denial | Undeclared tool_id correctly rejected |
| storage.set / storage.get round-trip | Persistence within a mocked host session |
| storage.get miss case | Returns null for unset key |
| improve_rewrite fallback (default mock) | Mirrors real --no-llm behavior |
| improve_rewrite AI-success (override mock) | Confirms UI correctly displays AI-sourced result when available |
| approve / edit / reject decision logic (5 tests) | State-transition correctness, last-decision-wins, rejected claims excluded from final output |

## Real browser / published Executa evidence (final, confirmed)

```yaml
real_browser_harness_loaded: LIVE
published_executa_resolved: LIVE
executa_id: "tool-faadil-claim-audit-zx7usfbg"
real_analyze_invocation: LIVE
structured_claims_rendered: LIVE  # 3 claims
approve_action: LIVE
edit_action: LIVE
reject_action: LIVE
approved_output_reflects_decisions: LIVE
rejected_claim_excluded: LIVE
review_saved_via_anna_storage: LIVE  # within session
deterministic_ai_fallback: LIVE
```

## Evidence classification (binding)

| Category | Classification |
|---|---|
| Browser harness load | LIVE |
| Published Executa resolution | LIVE |
| `analyze` invocation | LIVE |
| Approve / Edit / Reject actions | LIVE |
| Storage save/read within session | LIVE |
| Legacy (session-scoped) storage behavior | LOCAL |
| Deterministic AI-rewrite fallback | LOCAL |
| APS (persistent) storage | ADMIN_BLOCKED |
| Anna App publication | ADMIN_BLOCKED |
| Authenticated, live Anna AI rewrite | ADMIN_BLOCKED |

## Earlier-phase evidence (Phase 1 / Phase 2 / pre-publish), for full history

See `evidence/00-INDEX.md` (Phase 1), `evidence/e2e/00-INDEX.md` (Phase
2: real server/dispatcher E2E without a browser, AI-path implementation
and fallback testing, publish dry-run), and `evidence/release/`
(auth-gate dry-run test of the release script). These remain accurate
records of what was true at each prior stage; this file reflects the
final, post-publish state.
