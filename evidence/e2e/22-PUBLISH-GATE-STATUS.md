# ProofPass Publish/Mint Gate — Status

## Blocker (auth required, publication branch only)

Command run: `anna-app executa publish --dry-run --json` (from `executas/claim-audit/`)

Exact output:
```
✗ no PAT on disk and ANNA_APP_PAT not set — run `anna-app login --host <url>` first.
```

`anna-app whoami` confirms: `(no accounts — run anna-app login --host <nexus-url>)`

## Exact command required to unblock (run by the user, not by Claude)

```bash
anna-app login --host https://anna.partners
```

This opens a device-flow authorization in a browser. No secret, token, or
credential should be typed into this chat — the CLI handles the entire
flow locally and writes the resulting PAT to `~/.config/anna/credentials.json`
on the machine where it's run.

## What happens after login (prepared, not yet executed)

Once authenticated, run from the project root:

```bash
# 1. Mint/update the Executa identity (writes the real tool_id into
#    executas/claim-audit/.anna/executa.json -- does NOT touch any other
#    file automatically; that sync step is manual, see below)
cd executas/claim-audit
anna-app executa publish --bump patch --json

# 2. Capture the printed tool_id, then apply it consistently across:
#    - executas/claim-audit/pyproject.toml   ([project].name, [project.scripts] key)
#    - executas/claim-audit/executa.json     (tool_id field)
#    - manifest.json                         (required_executas[].tool_id, ui.host_api.tools)
#    - bundle/app.js                         (const TOOL_ID = "...")
#    - tests/bundle/app.spec.ts              (const TOOL_ID = "...")
#    (Focus Flow's set-tool-id.py pattern is the documented precedent for
#    this kind of atomic four-or-five-file rewrite; ProofPass does not yet
#    have its own copy of that script -- write one before minting if you
#    want it automated, or apply the rename manually since it's 5 files.)

# 3. Re-run strict validation and the full harness
cd ../..
anna-app validate --strict
uv run --project executas/claim-audit pytest tests/plugin -v
npx vitest run

# 4. Only after the live Executa ID resolves (i.e. `anna-app dev` shows it
#    under `executas` with no "missing tool_id" warning), proceed to the
#    App side:
anna-app apps publish        # or: anna-app apps push, then apps cut <version>, then apps release <version>
```

## Current state (unaffected by this blocker)

The local working version is fully preserved and untouched:
- `executas/claim-audit/executa.json` still uses the local placeholder
  `tool-local-claim-audit` (not a real minted ID).
- All 17 plugin tests, manifest strict validation, and 11 bundle tests
  pass against this placeholder, with no dependency on a minted ID or
  an authenticated account.
- The real E2E run (`evidence/e2e/`) against the real `anna-app dev`
  server also used this same placeholder successfully.

Per the hackathon's own accepted-artifact list, this runnable local
project (with these instructions) already satisfies "runnable project /
ZIP / private repo / local run instructions" -- publishing to the App
Store is a nice-to-have on top of that, not a submission requirement.
