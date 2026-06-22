# ProofPass

**Product code is frozen.** This README reflects the final, submitted
state of the project for the Anna AI-Native App Hackathon.

ProofPass is an Anna App. It flags overstated, unsupported, or
evidence-needing claims in a block of text, lets a human Approve, Edit,
or Reject each flagged claim, and saves the reviewed result via Anna's
storage host API. An optional "Improve with Anna AI" step can enhance a
single flagged rewrite using Anna's documented Sampling capability, with
a deterministic fallback when AI access isn't available.

The Executa is published. Its real, server-minted identity is:

```
tool-faadil-claim-audit-zx7usfbg
```

## What's included

```
.
├── SUBMISSION.md             # what to actually submit to DoraHacks
├── DEMO-SCRIPT.md            # exact demo walkthrough
├── TEST-EVIDENCE.md          # test/validation/boot results
├── LIMITATIONS.md            # what is NOT proven, read before claiming anything
├── AUDIT.md                  # full readiness audit
├── AUTH-HANDOFF.md           # manual login steps (historical — login already completed for publish)
├── FREEZE-RECORD.md          # exactly which files are frozen and why
├── HACKATHON-STATE.md        # full project history and current state
├── app.json                  # App Store listing metadata
├── manifest.json             # Anna App manifest (schema 2) — FROZEN
├── bundle/                   # UI bundle — FROZEN
├── executas/claim-audit/     # the published Executa — FROZEN
│   └── .anna/executa.json    # identity cache (real tool_id)
├── tests/                    # plugin contract tests (pytest) + bundle tests (vitest) — FROZEN
├── scripts/post-login-release.sh   # release pipeline used to publish (already run)
└── evidence/                 # all test/validation/E2E/browser evidence (sanitized)
```

## Quick start — run it locally

### Prerequisites

```bash
npm install -g @anna-ai/cli
curl -LsSf https://astral.sh/uv/install.sh | sh   # if uv isn't already installed
```

### 1. Install dependencies

```bash
cd proofpass
npm install
uv sync --project executas/claim-audit --extra dev
```

### 2. Run the full regression harness

```bash
uv run --project executas/claim-audit pytest tests/plugin -v   # expect 17/17
npx vitest run                                                   # expect 11/11
anna-app validate --strict                                       # expect PASS
```

### 3. Run the app

```bash
anna-app dev --no-llm
```

Open the printed `http://localhost:5180/` URL (or whichever port is
shown). The published Executa (`tool-faadil-claim-audit-zx7usfbg`)
resolves automatically — no login is required to run `analyze`, the
Approve/Edit/Reject review flow, or the deterministic AI-rewrite
fallback. See `DEMO-SCRIPT.md` for the exact walkthrough used to produce
the final browser evidence.

## Accurate limitations (read before claiming anything about this submission)

See `LIMITATIONS.md` for the full list. In short:

- **APS (persistent) storage** is blocked: the developer handle this
  project is published under requires Verified Developer status to
  enable `--storage aps`. Storage works correctly *within a session*
  (proven live, including Approve/Edit/Reject and the Approved Output
  panel) but does **not** survive a page reload in this submission.
- **Authenticated, live Anna-AI-enhanced rewrites** were not proven live
  end-to-end. The feature is fully implemented and tested, and its
  deterministic fallback was proven live (correctly activates when AI
  access isn't available).
- **Publishing the Anna App itself** (as opposed to the Executa, which
  *is* published) is blocked by the same Verified Developer requirement.
- A runnable local project is an accepted submission artifact for this
  hackathon and does not require the App to be published.

## Where to look first

- **`SUBMISSION.md`** — what to actually put in the DoraHacks submission.
- **`DEMO-SCRIPT.md`** — the exact walkthrough for recording a demo.
- **`TEST-EVIDENCE.md`** — test/validation/boot results, compactly.
- **`LIMITATIONS.md`** — what is NOT proven; do not claim these things.
- **`evidence/`** — full raw evidence backing every claim above.
