# DEMO-SCRIPT — ProofPass

This script only includes steps that match what was actually proven (see
`TEST-EVIDENCE.md` and `evidence/`). Do not improvise additions that
imply reload-persistence, live AI, or a published App — none of those
are proven; see `LIMITATIONS.md`.

## Setup (before recording)

```bash
cd proofpass
npm install
uv sync --project executas/claim-audit --extra dev
anna-app dev --no-llm
```

Open the printed dashboard URL in a real browser.

## Walkthrough

1. **Show the app loaded.** Point out the single screen: textarea,
   "Analyze" button, nothing else yet. Mention this is a real Anna App
   with a published Executa (`tool-faadil-claim-audit-zx7usfbg`), not a
   chatbot.

2. **Paste a claim-heavy draft**, for example:
   > "Our revolutionary platform is the first and only solution on the
   > market. It is proven to eliminate 100% of reporting errors. The
   > dashboard refreshes every five minutes."

3. **Click Analyze.** Narrate: this is a real call to the published
   Executa — `anna.tools.invoke` reaching the real claim-audit tool, not
   a mock.

4. **Show the three structured claim cards** that render, each with:
   - the original sentence,
   - a classification tag (OVERSTATED / NEEDS_EVIDENCE / SUPPORTED),
   - the reason it was flagged,
   - a suggested rewrite.

5. **Approve the first claim** (the clean factual one, "The dashboard
   refreshes every five minutes" or similar). Show the status line
   update to "Approved as-is."

6. **Edit the second claim.** Click Edit, show the inline textarea, type
   a custom rewrite, show the status line update to "Edited — pending
   final save."

7. **Reject the third claim.** Show the status line update to "Rejected
   — will be removed from final output."

8. **Show the Approved Output panel** appearing automatically once all
   three are decided. Point out: the approved sentence is there, the
   edited sentence is there in its custom-edited form, and the rejected
   sentence is correctly absent.

9. **Show the saved-review indicator** ("✓ Review saved.") confirming
   the decision was written via `anna.storage.set`.

10. **(Optional) Show the AI-enhancement path.** Click "✨ Improve with
    Anna AI" on one of the still-flagged cards. Narrate honestly: this
    attempts Anna's real Sampling capability; in this environment
    (no Verified-Developer / authenticated AI access), it correctly and
    visibly falls back — the button will show "AI unavailable — kept
    deterministic" rather than failing silently or producing a broken
    state. This is presented as a deliberate, tested design decision
    (see `TEST-EVIDENCE.md`'s AI-fallback tests), not as a bug to hide.

## What NOT to do in the demo

- **Do not reload the page** and claim the review is still there — it
  is not, in this submission (legacy storage is session-scoped; APS
  persistence is blocked by Verified Developer status). If you want to
  demonstrate the save, do it within the same session as shown in step
  9, and stop there.
- **Do not claim the rewrite shown after clicking "Improve with Anna
  AI" came from a live model** — label it exactly as the UI does
  ("AI-enhanced" vs. "Deterministic"), and narrate the fallback
  correctly if that's what's shown.
- **Do not show or claim an App Store listing** — only the Executa is
  published.
