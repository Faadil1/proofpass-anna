// app.js — ProofPass bundle logic.
// Mirrors the documented Focus Flow SDK call shapes:
//   anna.tools.invoke({ tool_id, method, args })
//   anna.storage.get({ key }) / anna.storage.set({ key, value })
//
// TOOL_ID below is the local dev placeholder tool_id (see executas/claim-audit/executa.json).
// No skill is bundled — this app intentionally has no Skill layer for the
// Phase 1 MVP, per the build instruction to skip get_state/decide/approve/
// reject inside the Executa (those live here + in storage).

const TOOL_ID = "tool-faadil-claim-audit-zx7usfbg";
const STORAGE_KEY = "proofpass/last-review";

/**
 * Browser response-envelope compatibility helper.
 *
 * The real Anna host returns the Tool payload directly, e.g.
 *   { claims: [...] }
 * while some bundle mocks (and this project's own Executa, which wraps
 * its own JSON-RPC result as { success, data }) use the older
 *   { success: true, data: { claims: [...] } }
 * shape. This helper accepts either: if `success` is present on the
 * result, it's treated as the legacy envelope (and a falsy `success`
 * throws); otherwise the result itself is treated as the direct payload.
 */
function getToolPayload(result) {
  if (
    result &&
    typeof result === "object" &&
    Object.prototype.hasOwnProperty.call(result, "success")
  ) {
    if (!result.success) {
      throw new Error(result.error ?? "Tool call failed.");
    }
    return result.data ?? {};
  }
  return result ?? {};
}

// --- Module initialization -------------------------------------------
//
// The block below performs real side effects (connecting to the Anna
// host SDK, binding DOM elements, registering the click listener) that
// only make sense when this module is actually loaded inside a browser
// document. Guarding it on `typeof document !== "undefined"` lets pure
// functions in this file (notably getToolPayload, used directly by the
// test suite) be imported safely in a non-browser test runner without
// changing anything about how the bundle behaves when it's really
// loaded in the browser -- there, `document` always exists, so this
// guard is always true and execution is identical to before.

let anna;
let els;
let state = {
  claims: [],
  decisions: {}, // claim_id -> { decision: "approve"|"edit"|"reject", final_text }
};

if (typeof document !== "undefined") {
  try {
    const { AnnaAppRuntime } = await import("/static/anna-apps/_sdk/latest/index.js");
    anna = await AnnaAppRuntime.connect();
  } catch (err) {
    // Standalone preview (no host, no wid/t params) — fall back to a stub
    // so the bundle still renders and is visually inspectable, matching
    // the documented Focus Flow preview pattern.
    console.warn("[proofpass] AnnaAppRuntime unavailable, using stub:", err);
    anna = createStubRuntime();
  }

  els = {
    textarea: document.getElementById("input-text"),
    analyzeBtn: document.getElementById("analyze-btn"),
    analyzeStatus: document.getElementById("analyze-status"),
    claimsSection: document.getElementById("claims-section"),
    claimsList: document.getElementById("claims-list"),
    outputSection: document.getElementById("output-section"),
    outputPanel: document.getElementById("output-panel"),
    savedIndicator: document.getElementById("saved-indicator"),
  };

  els.analyzeBtn.addEventListener("click", onAnalyze);
}

async function onAnalyze() {
  const text = els.textarea.value.trim();
  if (!text) {
    els.analyzeStatus.textContent = "Enter some text first.";
    return;
  }

  els.analyzeBtn.disabled = true;
  els.analyzeStatus.textContent = "Analyzing...";

  try {
    const res = await anna.tools.invoke({
      tool_id: TOOL_ID,
      method: "analyze",
      args: { text },
    });

    const payload = getToolPayload(res);
    if (!Array.isArray(payload.claims)) {
      els.analyzeStatus.textContent = "Error: malformed response (claims is not an array).";
      return;
    }

    state.claims = payload.claims;
    state.decisions = {};
    renderClaims();
    els.claimsSection.hidden = false;
    els.outputSection.hidden = true;
    els.analyzeStatus.textContent = `${state.claims.length} claim(s) found.`;
  } catch (err) {
    els.analyzeStatus.textContent = `Error: ${err.message ?? err}`;
  } finally {
    els.analyzeBtn.disabled = false;
  }
}

function renderClaims() {
  els.claimsList.innerHTML = "";
  for (const claim of state.claims) {
    els.claimsList.appendChild(renderClaimCard(claim));
  }
}

function renderClaimCard(claim) {
  const card = document.createElement("div");
  card.className = "claim-card";
  card.dataset.claimId = claim.id;

  const tag = document.createElement("span");
  tag.className = `claim-tag ${claim.classification}`;
  tag.textContent = claim.classification.replace("_", " ");

  const original = document.createElement("p");
  original.className = "original";
  original.textContent = claim.original_text;

  const reason = document.createElement("p");
  reason.className = "claim-reason";
  reason.textContent = claim.reason;

  card.appendChild(tag);
  card.appendChild(original);
  card.appendChild(reason);

  const rewriteContainer = document.createElement("div");
  rewriteContainer.className = "rewrite-container";
  renderRewriteLine(rewriteContainer, claim, "deterministic");
  card.appendChild(rewriteContainer);

  if (claim.classification !== "SUPPORTED") {
    const improveBtn = document.createElement("button");
    improveBtn.type = "button";
    improveBtn.className = "improve-btn";
    improveBtn.textContent = "✨ Improve with Anna AI";
    improveBtn.addEventListener("click", () => onImproveRewrite(claim, rewriteContainer, improveBtn));
    card.appendChild(improveBtn);
  }

  const actions = document.createElement("div");
  actions.className = "claim-actions";

  const approveBtn = makeActionButton("Approve", "approve", claim, card);
  const editBtn = makeActionButton("Edit", "edit", claim, card);
  const rejectBtn = makeActionButton("Reject", "reject", claim, card);
  actions.appendChild(approveBtn);
  actions.appendChild(editBtn);
  actions.appendChild(rejectBtn);
  card.appendChild(actions);

  const statusLine = document.createElement("div");
  statusLine.className = "claim-status";
  statusLine.textContent = "No decision yet.";
  card.appendChild(statusLine);

  return card;
}

function renderRewriteLine(container, claim, source) {
  container.innerHTML = "";
  const text = claim.suggested_rewrite;
  if (!text) return;
  const p = document.createElement("p");
  p.className = "claim-rewrite";
  const badge = source === "ai" ? "AI-enhanced" : "Deterministic";
  p.innerHTML = `Suggested <span class="source-badge ${source}">${badge}</span>: "${escapeHtml(text)}"`;
  container.appendChild(p);
}

function escapeHtml(s) {
  const div = document.createElement("div");
  div.textContent = s;
  return div.innerHTML;
}

async function onImproveRewrite(claim, rewriteContainer, button) {
  button.disabled = true;
  button.textContent = "Improving...";
  try {
    const res = await anna.tools.invoke({
      tool_id: TOOL_ID,
      method: "improve_rewrite",
      args: {
        original_text: claim.original_text,
        classification: claim.classification,
        reason: claim.reason,
        deterministic_rewrite: claim.suggested_rewrite,
      },
    });
    const payload = getToolPayload(res);
    if (typeof payload.rewrite !== "string") {
      button.textContent = "Error: malformed response (rewrite is not a string).";
      return;
    }
    const normalizedSource = payload.source === "ai" ? "ai" : "deterministic";
    claim.suggested_rewrite = payload.rewrite;
    // source is always "ai" or "deterministic" -- labeled honestly per
    // what the Executa actually used, never assumed.
    renderRewriteLine(rewriteContainer, claim, normalizedSource);
    button.textContent =
      normalizedSource === "ai" ? "✓ Improved with Anna AI" : "AI unavailable — kept deterministic";
  } catch (err) {
    button.textContent = `Error: ${err.message ?? err}`;
  } finally {
    button.disabled = false;
  }
}

function makeActionButton(label, decisionType, claim, card) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.textContent = label;
  btn.addEventListener("click", () => onDecision(decisionType, claim, card));
  return btn;
}

function onDecision(decisionType, claim, card) {
  // Clear "active" styling on sibling buttons
  card.querySelectorAll(".claim-actions button").forEach((b) => b.classList.remove("active"));
  const clicked = Array.from(card.querySelectorAll(".claim-actions button")).find(
    (b) => b.textContent.toLowerCase() === decisionType
  );
  if (clicked) clicked.classList.add("active");

  const statusLine = card.querySelector(".claim-status");
  const existingEditBox = card.querySelector("textarea.edit-box");
  if (existingEditBox) existingEditBox.remove();

  if (decisionType === "edit") {
    const box = document.createElement("textarea");
    box.className = "edit-box";
    box.value = claim.suggested_rewrite ?? claim.original_text;
    box.addEventListener("input", () => {
      state.decisions[claim.id] = { decision: "edit", final_text: box.value };
      statusLine.textContent = "Edited — pending final save.";
    });
    card.appendChild(box);
    state.decisions[claim.id] = { decision: "edit", final_text: box.value };
    statusLine.textContent = "Edited — pending final save.";
  } else if (decisionType === "approve") {
    state.decisions[claim.id] = { decision: "approve", final_text: claim.original_text };
    statusLine.textContent = "Approved as-is.";
  } else if (decisionType === "reject") {
    state.decisions[claim.id] = { decision: "reject", final_text: null };
    statusLine.textContent = "Rejected — will be removed from final output.";
  }

  maybeShowFinalOutput();
}

function maybeShowFinalOutput() {
  const allDecided = state.claims.every((c) => state.decisions[c.id]);
  if (!allDecided || state.claims.length === 0) return;
  void finalizeAndSave();
}

async function finalizeAndSave() {
  const finalText = state.claims
    .map((c) => state.decisions[c.id])
    .filter((d) => d.decision !== "reject")
    .map((d) => d.final_text)
    .join(" ");

  els.outputPanel.innerHTML = "";
  const p = document.createElement("p");
  p.textContent = finalText || "(All claims rejected — no output text remains.)";
  els.outputPanel.appendChild(p);
  els.outputSection.hidden = false;

  try {
    await anna.storage.set({
      key: STORAGE_KEY,
      value: {
        claims: state.claims,
        decisions: state.decisions,
        final_text: finalText,
        saved_at: new Date().toISOString(),
      },
    });
    els.savedIndicator.textContent = "✓ Review saved.";
  } catch (err) {
    els.savedIndicator.textContent = `Save failed: ${err.message ?? err}`;
  }
}

/** Stub runtime for standalone preview without a real Anna host. */
function createStubRuntime() {
  const mem = new Map();
  return {
    tools: {
      invoke: async () => ({
        success: false,
        error: "No Anna host connected (standalone preview).",
      }),
    },
    storage: {
      get: async ({ key }) => ({ value: mem.get(key) ?? null }),
      set: async ({ key, value }) => {
        mem.set(key, value);
        return { ok: true };
      },
    },
    window: { set_title: async () => {} },
  };
}

// Exported for unit tests (mocked host) — not used by the bundle itself
// at runtime, but allows tests/bundle to import pure logic without DOM
// timing issues if needed.
export { renderClaimCard, finalizeAndSave, state, getToolPayload };
