# SUBMISSION — ProofPass (Anna AI-Native App Hackathon)

## What to submit

- **Accepted artifact**: this runnable local project (ZIP or private
  repo), with local run instructions — see `README.md`. The Anna App
  itself is not published to the App Store (see `LIMITATIONS.md`), but
  this is an explicitly accepted artifact type for this event.
- **Demo video**: optional for this event, but recommended. See
  `DEMO-SCRIPT.md` for the exact walkthrough that matches the real,
  proven evidence in `evidence/` — do not deviate from it in ways that
  imply unproven capabilities.

## One-paragraph pitch

ProofPass turns a professional update, project summary, or any
claim-heavy draft into a structured review: it flags overstated,
unsupported, or evidence-needing sentences with a clear reason, lets you
Approve, Edit, or Reject each one, and saves your decisions. It's built
as a real Anna App — a published Tool Executa doing deterministic claim
analysis, a structured non-chat review UI, and an optional Anna-AI
rewrite assist that gracefully falls back to a deterministic suggestion
whenever live AI access isn't available.

## What's proven (see `TEST-EVIDENCE.md` and `evidence/` for the receipts)

- Published Executa (`tool-faadil-claim-audit-zx7usfbg`) resolves in a
  real Anna browser harness.
- Real `analyze` invocation against the real published Executa.
- Three structured claims rendered from a real seeded input.
- Approve, Edit, and Reject all work correctly in the real browser.
- The Approved Output panel correctly reflects all three decisions; the
  rejected claim is excluded.
- The review was saved through Anna storage within the session.
- The AI-enhancement feature degrades cleanly to its deterministic
  fallback when live Anna AI isn't available.
- 28/28 automated tests pass (17 plugin contract tests, 11 bundle tests).
- Manifest passes strict validation.
- The app boots locally to a clean HTTP 200.

## What is explicitly NOT claimed (see `LIMITATIONS.md` for full detail)

- The Anna App itself is not published (Verified Developer required).
- Persisted storage across a page reload (APS mode) is not proven —
  blocked by the same Verified Developer requirement.
- A live, AI-model-generated rewrite (as opposed to the deterministic
  fallback) was not proven end-to-end with an authenticated account.

## Strategic decision record (for judges who want the reasoning)

- **Decision**: BUILD_NEW.
- ProofPass was chosen over an existing portfolio project (Matchday
  Pulse — a fraud-investigation agent with no architectural fit to
  Anna's lightweight Tool/App model) and over a close runner-up concept
  (MeetingPrep Card — rejected for being a more saturated hackathon
  category with a less load-bearing human-review step).
- Full reasoning trail is in `HACKATHON-STATE.md`.
