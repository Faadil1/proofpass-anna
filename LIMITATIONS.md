# LIMITATIONS — ProofPass

Read this before writing, narrating, or recording anything about this
submission. These are administrative/environmental limitations, not
product defects — the deterministic application works correctly within
every one of them.

## Never claim these (binding)

1. **Published Anna App.** Only the Executa (`tool-faadil-claim-audit-zx7usfbg`)
   is published. The App itself is not. Do not say "available on the
   Anna App Store" or similar.
2. **APS (persistent) storage.** Storage is proven working *within a
   browser session* (save, then read back, including the full
   Approve/Edit/Reject flow and the Approved Output panel). It is not
   proven to survive a page reload. Do not say "your review is saved
   permanently" or "persists across sessions."
3. **Live Anna AI rewrite.** The "Improve with Anna AI" feature is fully
   implemented, tested (mocked success, malformed-response fallback,
   unavailable-LLM fallback, no-secret checks), and its deterministic
   fallback was proven live. A real, model-generated rewrite via an
   authenticated account was not proven end-to-end. Do not say "uses
   real AI to rewrite your text" without the qualifier that this is the
   fallback-tested path, not a live-model-proven one.
4. **Reload persistence.** Do not say "reload-safe," "your work is never
   lost," or imply the app remembers state after closing the tab/window,
   under the current (legacy/session-scoped) storage configuration.

## Why these are blocked (root cause, for anyone asking)

All three blockers — APS storage, live authenticated Anna AI, and App
publication — trace back to the same administrative requirement: the
developer handle this project is published under requires **Verified
Developer** status to unlock `--storage aps`, authenticated AI bridging,
and `anna-app apps publish`. This is an account-tier gate on Anna's
platform, not a bug in ProofPass, and not something retryable by
changing code.

## What IS proven and safe to claim

- A real Anna browser harness loaded the app.
- The published Executa resolved correctly by its real ID.
- A real `analyze` invocation against that real Executa returned 3
  structured claims.
- Approve, Edit, and Reject all worked correctly in that real browser.
- The Approved Output panel correctly reflected all three decisions,
  with the rejected claim correctly excluded.
- The review was saved through Anna's storage host API within that
  session.
- When Anna AI was unavailable, the deterministic fallback activated
  correctly and visibly (labeled "Deterministic," not silently broken).
- 28/28 automated tests pass; the manifest validates strictly; the app
  boots locally to HTTP 200.

## If a judge asks about any of the above limitations

Answer honestly using this document. The project's own operating
principles (see `HACKATHON-STATE.md`) treat honest disclosure of
unproven claims as more valuable than an inflated pitch — this file
exists specifically so that doesn't slip during a live Q&A or a rushed
demo recording.
