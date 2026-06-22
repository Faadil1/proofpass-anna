# FREEZE RECORD — ProofPass Product Code

Product code is frozen as of this record. No further behavior changes
will be made to the files listed below without an explicit unfreeze
instruction.

## Final identity swap applied before freeze (mechanical, not a behavior change)

The local development placeholder `tool-local-claim-audit` was replaced
with the real, published Executa identity `tool-faadil-claim-audit-zx7usfbg`
across all 6 dependent locations, per explicit instruction:

- `executas/claim-audit/pyproject.toml` (`[project].name`, `[project.scripts]` key)
- `executas/claim-audit/executa.json` (`tool_id`)
- `manifest.json` (`required_executas[].tool_id`, `ui.host_api.tools`)
- `bundle/app.js` (`const TOOL_ID`)
- `tests/bundle/app.spec.ts` (`const TOOL_ID`)
- `executas/claim-audit/.anna/executa.json` (new identity-cache file, created to match the standard `anna-app executa publish` output shape)

Full regression (17 plugin + 11 bundle = 28/28) and strict manifest
validation were re-run after this swap and passed before freezing.

## Files frozen (chmod 444, read-only)

```
executas/claim-audit/claim_audit_plugin.py
executas/claim-audit/executa.json
executas/claim-audit/pyproject.toml
executas/claim-audit/.anna/executa.json
manifest.json
app.json
bundle/index.html
bundle/app.js
bundle/style.css
bundle/icon.svg
tests/plugin/test_claim_audit_contract.py
tests/plugin/test_improve_rewrite.py
tests/bundle/app.spec.ts
```

## Files intentionally NOT frozen (documentation/evidence/state, expected to keep updating)

```
README.md
HACKATHON-STATE.md
SUBMISSION.md
DEMO-SCRIPT.md
TEST-EVIDENCE.md
LIMITATIONS.md
AUTH-HANDOFF.md
AUDIT.md
evidence/**
scripts/post-login-release.sh
package.json
run_e2e.py
```

## Post-freeze verification (run after freezing, against the frozen files)

- `uv run --project executas/claim-audit pytest tests/plugin -v` → 17/17 PASS
- `npx vitest run` → 22/22 PASS (updated from 11/11 — see envelope-fix amendment below)
- `anna-app validate --strict` → PASS
- `anna-app dev --port <N> --no-llm` → HTTP 200, executa resolves as `tool-faadil-claim-audit-zx7usfbg`

## Amendment: browser response-envelope compatibility fix

`bundle/app.js` and `tests/bundle/app.spec.ts` were briefly unfrozen
(chmod 644), modified to add `getToolPayload()` envelope-compatibility
handling for `analyze`/`improve_rewrite`, verified against the full
test suite (39/39 total), and re-frozen (chmod 444). See
`HACKATHON-STATE.md`'s "BROWSER RESPONSE-ENVELOPE COMPATIBILITY FIX"
section for full detail. This was a legitimate, real gap — not
fabricated — found by checking the real Anna host's documented response
shape against this bundle's prior assumption.

To unfreeze for a legitimate future change: `chmod 644 <file>` the
specific file(s) needed, make the change, re-run the full regression
suite, then re-freeze.
