# AUDIT — ProofPass (Anna AI-Native App Hackathon)

## Corrected final classification (binding, supersedes any earlier looser framing)

```yaml
deterministic_app: PASS
regression_tests: 29/29
real_protocol_e2e: PASS
browser_dom_e2e: ENVIRONMENT_BLOCKED
legacy_reload_persistence: NOT_SUPPORTED
aps_persistence: AUTH_BLOCKED
ai_fallback_live: PASS
authenticated_anna_ai: AUTH_BLOCKED
publish: AUTH_BLOCKED
```

## Value and Anna-native fit

ProofPass addresses a real, recognizable pain (overstated or unsupported
claims in professional writing) with a workflow that is structurally
native to Anna's stated differentiators: a Tool Executa for the
deterministic work, a structured non-chat UI for review, and host-managed
storage/sampling for state and optional AI — not a wrapper around a
single chat box. The human-in-the-loop Approve/Edit/Reject step is the
product's actual value proposition, not a bolted-on courtesy.

## Meaningful AI vs. deterministic fallback

The core claim-flagging logic is deterministic by design (Phase 1
requirement) and is the load-bearing part of the product — it works with
zero AI involvement, zero API key, zero account. The optional
`improve_rewrite` feature is a real, fully implemented integration with
Anna's documented Sampling capability (`sampling/createMessage`,
`host_capabilities: ["llm.sample"]`, no API key shipped), with strict
response-shape validation and a deterministic fallback on every failure
mode (not negotiated, malformed shape, timeout, internal error). The
fallback path itself was proven live against the real running dev
server. The AI-enhanced output was never live-proven in this environment
because no authenticated Anna account exists in this sandbox — this is
disclosed, not concealed.

## Evidence classification (per item)

| Claim | Classification | Evidence |
|---|---|---|
| Deterministic analyzer correctness | LIVE | tests/plugin (17/17), seeded deterministic input |
| Manifest schema validity | LIVE | `anna-app validate --strict` PASS, twice (Phase 1 + Phase 2) |
| Real tool invocation via real server | LIVE | evidence/e2e/02, 07, 14 — real spawned Python process, no Executa mock |
| Real storage read/write (same window) | LIVE | evidence/e2e/03, 04, 07 |
| Real malformed-input rejection through full stack | LIVE | evidence/e2e/09 |
| Browser DOM rendering / click-through | ENVIRONMENT_BLOCKED | evidence/e2e/00-browser-blocked.log — Playwright Chromium download blocked by network egress allowlist; no system browser binary |
| Reload persistence under default (`legacy`) storage | NOT_SUPPORTED (real finding, source-traced) | evidence/e2e/05b, source inspection of `anna_app_runtime_local/store.py` — window-scoped, not app-scoped |
| Reload persistence under `aps` storage | AUTH_BLOCKED | requires `anna-app login`, not available in this sandbox |
| AI-enhanced rewrite (live) | AUTH_BLOCKED | evidence/e2e/15, 16 — real attempt made, correctly fell back, no account to test the live path |
| AI fallback behavior | LIVE | same evidence — `source: "deterministic"` returned correctly, never crashed |
| App Store publish | AUTH_BLOCKED | evidence/e2e/22-PUBLISH-GATE-STATUS.md |

## Generic/recycled risk

Low. Claim-auditing-with-human-review is not a saturated hackathon
category the way "AI meeting assistant" is (this was explicitly weighed
against the runner-up, MeetingPrep Card, at DECIDE time). The
Executa/Skill/App architecture is used as intended — one Tool, one
clear UI, optional Sampling — rather than forcing an unrelated prior
project (Matchday Pulse) into this shape, which was explicitly rejected.

## Judge misunderstanding risk

Moderate, manageable. The differentiator is the **review workflow**
(structured claims + Approve/Edit/Reject + persisted decision), not the
text-analysis heuristics themselves, which could superficially read as
"just a grammar checker" if the demo doesn't foreground the human-review
step. The UI's "✨ Improve with Anna AI" button and visible
AI-enhanced/Deterministic badges help signal the Anna-native angle, but
only if a judge actually clicks through the flow rather than skimming a
screenshot.

## Demo failure risk

- **If demoed live without an authenticated Anna account**: the AI button
  will visibly say "AI unavailable — kept deterministic" rather than
  silently failing or hanging — this is a feature, not a bug, but it
  means the AI half of the pitch can't be demonstrated live without
  `anna-app login` having been run beforehand on the demo machine.
- **If demoed with a page reload mid-flow**: the saved review will NOT
  reappear unless `--storage aps` + an authenticated account is active.
  This must either be avoided in the demo script, narrated honestly, or
  fixed by running the release script first.
- **Core analyze → review → approve/edit/reject → final-output flow**:
  low risk — proven against real infrastructure repeatedly, no external
  dependency, sub-second response times.

## Storage limitation (explicit, must be disclosed if asked)

Default local dev storage (`--storage legacy`) is window-scoped, not
app- or user-scoped. A real reload only persists state if `--storage
aps` is used, which itself requires an authenticated Anna account. This
is a real platform characteristic of the local dev harness, not a
ProofPass defect, but the submission should not claim "reload-safe"
without that mode active.

## Authentication and publication status

No Anna account is authenticated in the development sandbox used to
build this project. `AUTH-HANDOFF.md` documents the exact manual login
step; `scripts/post-login-release.sh` automates everything from that
point forward (APS verification, real AI attempt, mint, ID propagation,
re-validation, re-test, final boot, publish) behind hard gates that stop
on any failure rather than forcing publication.

## Claims that must NOT appear in the submission write-up

- Do **not** claim the AI-enhanced rewrite was demonstrated live with a
  real model — it was not, in this environment. State instead that the
  feature is implemented, tested, and falls back cleanly, with a live
  attempt classified `ENVIRONMENT_BLOCKED`.
- Do **not** claim "persists across reload" or "reload-safe" without
  qualifying that this requires `--storage aps` + login, which was not
  exercised live in this sandbox.
- Do **not** claim the UI was tested in a real browser — it was driven
  via direct HTTP calls against the real dev server's RPC relay, not a
  browser DOM. Say "real server/dispatcher/Executa, no browser engine,"
  not "browser-tested."
- Do **not** claim the app is published to the Anna App Store — publish
  is `AUTH_BLOCKED`, not completed.
- Do **not** claim a numeric confidence score for judging outcome — no
  such score has been computed or should be implied.

## Readiness decision

**READY WITH CONDITIONS**

Conditions:
1. Submission as-is (runnable local project, per the hackathon's own
   accepted-artifact list) is valid without further action.
2. If the AI-enhancement and/or persistence story is meant to be part of
   the pitch, `anna-app login` must be run by the user before the
   deadline, followed by `scripts/post-login-release.sh`, to convert
   those from `AUTH_BLOCKED` to live-proven.
3. The demo script (when recorded) must not claim reload-persistence or
   live-AI behavior unless the authenticated release path was actually
   run first.
