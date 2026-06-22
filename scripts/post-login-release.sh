#!/usr/bin/env bash
# scripts/post-login-release.sh
#
# Idempotent, gated release pipeline for ProofPass. Each numbered step is
# a hard gate -- if it fails, the script stops and reports BLOCKED rather
# than continuing or forcing anything downstream. Never echoes secrets.
#
# Usage:
#   bash scripts/post-login-release.sh            # real run
#   bash scripts/post-login-release.sh --dry-run   # resolve identity/diff, no writes/uploads
#
set -euo pipefail

DRY_RUN=false
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=true
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

EVIDENCE_DIR="evidence/release"
mkdir -p "$EVIDENCE_DIR"

PLUGIN_DIR="executas/claim-audit"
MAX_REPAIR_ITERATIONS=2

log() { echo "[post-login-release] $*"; }
fail() { echo "[post-login-release] FAIL: $*" >&2; echo "RELEASE: BLOCKED ($*)"; exit 1; }

# ---------------------------------------------------------------------------
# 1. Verify authenticated status without exposing secrets
# ---------------------------------------------------------------------------
log "Step 1/12: checking authentication (no secret values are ever printed)"
WHOAMI_JSON="$(anna-app whoami --json 2>&1)" || fail "whoami command itself failed: $WHOAMI_JSON"
echo "$WHOAMI_JSON" > "$EVIDENCE_DIR/01-whoami.json"

CURRENT_ACCOUNT="$(echo "$WHOAMI_JSON" | python3 -c 'import sys,json; d=json.load(sys.stdin); c=d.get("current"); print(c if c else "")' 2>/dev/null || echo "")"

if [[ -z "$CURRENT_ACCOUNT" ]]; then
  fail "no authenticated account. Run the manual steps in AUTH-HANDOFF.md first (anna-app login --host <url>)."
fi
log "Authenticated as account host: $CURRENT_ACCOUNT (handle/PAT value never printed)"

# ---------------------------------------------------------------------------
# 2. Preserve the current local working version (git commit, or file backup
#    if git is unavailable / not yet a repo)
# ---------------------------------------------------------------------------
log "Step 2/12: preserving current working version before any ID rewrite"
if [[ "$DRY_RUN" == "true" ]]; then
  log "(dry-run) skipping commit/backup -- no writes will occur"
else
  if [[ ! -d .git ]]; then
    git init -q
    log "Initialized a new git repository for backup purposes"
  fi
  git add -A
  if git diff --cached --quiet; then
    log "No changes to commit -- working tree already matches last snapshot"
  else
    git commit -q -m "pre-release snapshot (before tool_id mint/replace)" || fail "git commit failed"
    log "Committed pre-release snapshot: $(git rev-parse --short HEAD)"
  fi
fi

# ---------------------------------------------------------------------------
# 3. Enable or verify APS storage
# ---------------------------------------------------------------------------
log "Step 3/12: verifying APS storage is reachable for this account"
# --storage aps requires login (already confirmed in step 1). There is no
# documented standalone "verify APS" CLI command, so verification happens
# implicitly: the boot in step 10 uses --storage aps, and if that fails
# the whole pipeline stops there. Here we just record intent.
echo "storage_mode=aps (verification deferred to final boot, step 10)" > "$EVIDENCE_DIR/03-storage-mode.txt"
log "APS storage mode selected; will be exercised live at final boot (step 10)"

# ---------------------------------------------------------------------------
# 4. Attempt one real Anna AI rewrite
# ---------------------------------------------------------------------------
log "Step 4/12: attempting one real AI-enhanced rewrite via the live, authenticated bridge"
if [[ "$DRY_RUN" == "true" ]]; then
  log "(dry-run) skipping live AI attempt"
else
  DEV_PORT=5190
  anna-app dev --port "$DEV_PORT" --llm-account "$CURRENT_ACCOUNT" > "$EVIDENCE_DIR/04-dev-boot-for-ai-test.log" 2>&1 &
  DEV_PID=$!
  sleep 6

  SESSION_JSON="$(curl -s -X POST "http://localhost:$DEV_PORT/api/session/create" || echo '{}')"
  SID="$(echo "$SESSION_JSON" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("session_id",""))' 2>/dev/null || echo "")"

  if [[ -n "$SID" ]]; then
    AI_RESULT="$(curl -s -X POST "http://localhost:$DEV_PORT/api/session/call" \
      -H "content-type: application/json" \
      -d "{\"session_id\":\"$SID\",\"ns\":\"tools\",\"method\":\"invoke\",\"args\":{\"tool_id\":\"tool-local-claim-audit\",\"method\":\"improve_rewrite\",\"args\":{\"original_text\":\"Our platform always works perfectly.\",\"classification\":\"OVERSTATED\",\"reason\":\"Contains an absolute claim.\",\"deterministic_rewrite\":\"Our platform often works well.\"}}}" \
      || echo '{}')"
    echo "$AI_RESULT" > "$EVIDENCE_DIR/04-real-ai-attempt.json"
    AI_SOURCE="$(echo "$AI_RESULT" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d.get("result",{}).get("data",{}).get("source","unknown"))' 2>/dev/null || echo "unknown")"
    log "Real AI attempt completed; source=$AI_SOURCE (ai = live-enhanced, deterministic = correct fallback, not a failure)"
  else
    log "Could not create a session against the live dev server -- recording as ENVIRONMENT_BLOCKED, not fatal to the release"
    echo '{"status":"ENVIRONMENT_BLOCKED","reason":"session_create_failed"}' > "$EVIDENCE_DIR/04-real-ai-attempt.json"
  fi

  kill "$DEV_PID" 2>/dev/null || true
  wait "$DEV_PID" 2>/dev/null || true
  sleep 1
fi

# ---------------------------------------------------------------------------
# 5. Publish/mint the claim-audit Executa using exact official CLI syntax
# ---------------------------------------------------------------------------
log "Step 5/12: minting/updating the claim-audit Executa"
PUBLISH_FLAGS=(--json)
if [[ "$DRY_RUN" == "true" ]]; then
  PUBLISH_FLAGS+=(--dry-run)
fi

(cd "$PLUGIN_DIR" && anna-app executa publish "${PUBLISH_FLAGS[@]}") > "$EVIDENCE_DIR/05-executa-publish.json" 2>&1 \
  || fail "executa publish failed -- see $EVIDENCE_DIR/05-executa-publish.json"

cat "$EVIDENCE_DIR/05-executa-publish.json"

# ---------------------------------------------------------------------------
# 6. Capture the minted tool ID
# ---------------------------------------------------------------------------
log "Step 6/12: extracting minted tool_id from publish output"
MINTED_TOOL_ID="$(python3 -c "
import json
try:
    with open('$EVIDENCE_DIR/05-executa-publish.json') as f:
        raw = f.read()
    start = raw.find('{')
    end = raw.rfind('}')
    if start == -1 or end == -1:
        print('')
    else:
        data = json.loads(raw[start:end+1])
        print(data.get('tool_id') or data.get('id') or '')
except Exception:
    print('')
" 2>/dev/null || echo "")"

if [[ "$DRY_RUN" == "true" ]]; then
  log "(dry-run) no real tool_id minted -- skipping ID propagation; validation against the placeholder remains valid"
  log "RELEASE: DRY_RUN_OK"
  exit 0
fi

if [[ -z "$MINTED_TOOL_ID" ]]; then
  fail "could not parse a minted tool_id from publish output -- check $EVIDENCE_DIR/05-executa-publish.json manually before retrying"
fi
log "Minted tool_id: $MINTED_TOOL_ID"
echo "$MINTED_TOOL_ID" > "$EVIDENCE_DIR/06-minted-tool-id.txt"

# ---------------------------------------------------------------------------
# 7. Replace the local placeholder consistently across all required files
# ---------------------------------------------------------------------------
log "Step 7/12: replacing placeholder tool_id across all required files"
PLACEHOLDER="tool-local-claim-audit"
FILES_TO_UPDATE=(
  "$PLUGIN_DIR/pyproject.toml"
  "$PLUGIN_DIR/executa.json"
  "manifest.json"
  "bundle/app.js"
  "tests/bundle/app.spec.ts"
)

for f in "${FILES_TO_UPDATE[@]}"; do
  if [[ ! -f "$f" ]]; then
    fail "expected file missing before ID replacement: $f"
  fi
done

REPAIR_ITER=0
REPLACE_OK=false
while [[ $REPAIR_ITER -lt $MAX_REPAIR_ITERATIONS && "$REPLACE_OK" == "false" ]]; do
  REPAIR_ITER=$((REPAIR_ITER + 1))
  log "Replacement attempt $REPAIR_ITER/$MAX_REPAIR_ITERATIONS"
  ALL_OK=true
  for f in "${FILES_TO_UPDATE[@]}"; do
    if grep -q "$PLACEHOLDER" "$f"; then
      sed -i.bak "s/$PLACEHOLDER/$MINTED_TOOL_ID/g" "$f" || ALL_OK=false
      rm -f "$f.bak"
    fi
  done
  VERIFY_OK=true
  for f in "${FILES_TO_UPDATE[@]}"; do
    if grep -q "$PLACEHOLDER" "$f"; then
      VERIFY_OK=false
    fi
  done
  if [[ "$ALL_OK" == "true" && "$VERIFY_OK" == "true" ]]; then
    REPLACE_OK=true
  fi
done

if [[ "$REPLACE_OK" != "true" ]]; then
  fail "could not consistently replace $PLACEHOLDER with $MINTED_TOOL_ID after $MAX_REPAIR_ITERATIONS attempts. Working tree was committed before this step (step 2) -- use 'git diff' / 'git checkout .' to inspect or revert."
fi
log "Placeholder replaced consistently across ${#FILES_TO_UPDATE[@]} files"
git add -A && git commit -q -m "release: replace placeholder tool_id with minted $MINTED_TOOL_ID" || log "Nothing new to commit after replacement (already committed?)"

# ---------------------------------------------------------------------------
# 8. Run strict manifest validation
# ---------------------------------------------------------------------------
log "Step 8/12: strict manifest validation"
anna-app validate --strict 2>&1 | tee "$EVIDENCE_DIR/08-validate-strict.log"
if ! grep -q "validate passed" "$EVIDENCE_DIR/08-validate-strict.log"; then
  fail "manifest strict validation failed after ID replacement -- see $EVIDENCE_DIR/08-validate-strict.log. Working tree was committed before replacement (steps 2/7); use 'git log' to find the rollback point."
fi

# ---------------------------------------------------------------------------
# 9. Run the full regression harness
# ---------------------------------------------------------------------------
log "Step 9/12: full regression harness"
uv run --project "$PLUGIN_DIR" pytest tests/plugin -v 2>&1 | tee "$EVIDENCE_DIR/09-plugin-regression.log"
if grep -q "failed" "$EVIDENCE_DIR/09-plugin-regression.log"; then
  fail "plugin regression has failures after ID replacement -- see $EVIDENCE_DIR/09-plugin-regression.log. Never force-publishing past a failed test."
fi

npx vitest run 2>&1 | tee -a "$EVIDENCE_DIR/09-plugin-regression.log"
if grep -qE "Tests.*[0-9]+ failed" "$EVIDENCE_DIR/09-plugin-regression.log"; then
  fail "bundle regression has failures after ID replacement -- see $EVIDENCE_DIR/09-plugin-regression.log. Never force-publishing past a failed test."
fi
log "Full regression PASS"

# ---------------------------------------------------------------------------
# 10. Boot the final local app (with --storage aps, exercising real
#     persistence per the authenticated account)
# ---------------------------------------------------------------------------
log "Step 10/12: final local boot with --storage aps"
FINAL_PORT=5191
anna-app dev --port "$FINAL_PORT" --storage aps --llm-account "$CURRENT_ACCOUNT" > "$EVIDENCE_DIR/10-final-boot.log" 2>&1 &
FINAL_PID=$!
sleep 6
FINAL_HTTP_STATUS="$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:$FINAL_PORT/" || echo '000')"
kill "$FINAL_PID" 2>/dev/null || true
wait "$FINAL_PID" 2>/dev/null || true
echo "final_http_status=$FINAL_HTTP_STATUS" >> "$EVIDENCE_DIR/10-final-boot.log"
if [[ "$FINAL_HTTP_STATUS" != "200" ]]; then
  fail "final local boot with --storage aps did not return HTTP 200 (got $FINAL_HTTP_STATUS) -- see $EVIDENCE_DIR/10-final-boot.log. Not publishing."
fi
log "Final boot OK (HTTP 200, --storage aps)"

# ---------------------------------------------------------------------------
# 11. Publish the Anna App only when ALL prior gates passed
# ---------------------------------------------------------------------------
log "Step 11/12: publishing the Anna App (all gates passed)"
anna-app apps publish --json 2>&1 | tee "$EVIDENCE_DIR/11-apps-publish.json"
if grep -qiE "error|failed" "$EVIDENCE_DIR/11-apps-publish.json"; then
  fail "apps publish reported an error -- see $EVIDENCE_DIR/11-apps-publish.json. Executa mint and local artifact remain valid and were not rolled back."
fi
log "App published successfully"

# ---------------------------------------------------------------------------
# 12. Save sanitized outputs under evidence/release/
# ---------------------------------------------------------------------------
log "Step 12/12: sanitizing evidence (defensive scrub of any token-shaped strings)"
for f in "$EVIDENCE_DIR"/*.json "$EVIDENCE_DIR"/*.log; do
  [[ -f "$f" ]] || continue
  sed -i.bak -E 's/eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/[REDACTED_JWT]/g' "$f" 2>/dev/null || true
  rm -f "$f.bak"
done

log "RELEASE: PASS"
echo "RELEASE: PASS"
