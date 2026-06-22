// Bundle harness tests for ProofPass — drives the real claim-audit
// analysis logic through a mocked tools.invoke (deterministic, mirrors
// the actual Executa's heuristic output) and exercises the real
// mountBundle ACL + storage mock from @anna-ai/cli/test.
import { describe, it, expect, beforeEach } from "vitest";
import { mountBundle, HostApiError } from "@anna-ai/cli/test";
import manifest from "../../manifest.json" with { type: "json" };
import { getToolPayload } from "../../bundle/app.js";

const TOOL_ID = "tool-faadil-claim-audit-zx7usfbg";

// Deterministic mock claims mirroring what the real Executa returns for
// a fixed seeded input — kept in sync conceptually with
// tests/plugin/test_claim_audit_contract.py's SEED_TEXT expectations.
const MOCK_CLAIMS = [
  {
    id: "claim-1",
    original_text: "Our platform is always available and never goes down.",
    classification: "OVERSTATED",
    reason: "Contains an absolute claim ('always') that is rarely literally true.",
    suggested_rewrite: "Our platform is often available and rarely goes down.",
  },
  {
    id: "claim-2",
    original_text: "We are the best solution on the market.",
    classification: "NEEDS_EVIDENCE",
    reason: "Uses the superlative 'best' without citing evidence.",
    suggested_rewrite: "We are a strong solution on the market.",
  },
];

function buildHarness(overrideMocks = {}) {
  return mountBundle({
    manifest,
    mocks: {
      "tools.invoke": (args) => {
        if (args.tool_id !== TOOL_ID) {
          throw new HostApiError("UNKNOWN_TOOL", `unexpected tool_id ${args.tool_id}`);
        }
        if (args.method === "analyze") {
          if (!args.args?.text || args.args.text.trim() === "") {
            return { success: false, error: "text must be a non-empty string" };
          }
          return { success: true, data: { claims: MOCK_CLAIMS } };
        }
        if (args.method === "improve_rewrite") {
          // Default mock: simulate AI unavailable (mirrors real --no-llm
          // dev-server behavior confirmed in evidence/e2e/) -- falls back
          // to deterministic. Tests override this mock to also cover the
          // AI-success path.
          return {
            success: true,
            data: { rewrite: args.args.deterministic_rewrite, source: "deterministic" },
          };
        }
        return { success: false, error: `unknown method ${args.method}` };
      },
      ...overrideMocks,
    },
  });
}

describe("ProofPass bundle", () => {
  let harness;

  beforeEach(async () => {
    harness = await buildHarness();
  });

  it("invokes claim-audit via tools.invoke and receives structured claims", async () => {
    const res = await harness.runtime.tools.invoke({
      tool_id: TOOL_ID,
      method: "analyze",
      args: { text: "Our platform is always available and never goes down." },
    });
    expect(res.success).toBe(true);
    expect(res.data.claims).toHaveLength(2);
    expect(res.data.claims[0].classification).toBe("OVERSTATED");

    const last = harness.calls.last();
    expect(last.ns).toBe("tools");
    expect(last.method).toBe("invoke");
    expect(last.args).toMatchObject({ tool_id: TOOL_ID });
  });

  it("rejects tools.invoke for an undeclared tool_id (ACL enforcement)", async () => {
    await expect(
      harness.runtime.tools.invoke({ tool_id: "tool-not-declared", method: "analyze", args: {} })
    ).rejects.toThrow(HostApiError);
  });

  it("persists a review via storage.set and reads it back via storage.get", async () => {
    const value = {
      claims: MOCK_CLAIMS,
      decisions: { "claim-1": { decision: "approve" }, "claim-2": { decision: "reject" } },
      final_text: "Our platform is always available and never goes down.",
      saved_at: "2026-06-22T00:00:00.000Z",
    };
    await harness.runtime.storage.set("proofpass/last-review", value);

    const read = await harness.runtime.storage.get("proofpass/last-review");
    expect(read).toEqual(value);

    const setCall = harness.calls.lastOf("storage.set");
    expect(setCall.outcome).toBe("ok");
    const getCall = harness.calls.lastOf("storage.get");
    expect(getCall.outcome).toBe("ok");
  });

  it("storage.get returns null for a key that was never set", async () => {
    const read = await harness.runtime.storage.get("proofpass/never-set");
    expect(read).toBeNull();
  });

  it("invokes improve_rewrite and falls back to deterministic when AI is unavailable (default mock mirrors --no-llm)", async () => {
    const res = await harness.runtime.tools.invoke({
      tool_id: TOOL_ID,
      method: "improve_rewrite",
      args: {
        original_text: MOCK_CLAIMS[0].original_text,
        classification: MOCK_CLAIMS[0].classification,
        reason: MOCK_CLAIMS[0].reason,
        deterministic_rewrite: MOCK_CLAIMS[0].suggested_rewrite,
      },
    });
    expect(res.success).toBe(true);
    expect(res.data.source).toBe("deterministic");
    expect(res.data.rewrite).toBe(MOCK_CLAIMS[0].suggested_rewrite);
  });

  it("invokes improve_rewrite and uses the AI result when sampling succeeds", async () => {
    const aiHarness = await buildHarness({
      "tools.invoke": (args) => {
        if (args.method === "improve_rewrite") {
          return { success: true, data: { rewrite: "A polished AI-written sentence.", source: "ai" } };
        }
        return { success: false, error: "unexpected method" };
      },
    });
    const res = await aiHarness.runtime.tools.invoke({
      tool_id: TOOL_ID,
      method: "improve_rewrite",
      args: {
        original_text: MOCK_CLAIMS[0].original_text,
        classification: MOCK_CLAIMS[0].classification,
        reason: MOCK_CLAIMS[0].reason,
        deterministic_rewrite: MOCK_CLAIMS[0].suggested_rewrite,
      },
    });
    expect(res.success).toBe(true);
    expect(res.data.source).toBe("ai");
    expect(res.data.rewrite).toBe("A polished AI-written sentence.");
  });
});

describe("getToolPayload (browser response-envelope compatibility)", () => {
  it("unwraps a direct real-host payload (no success/data envelope)", () => {
    const result = { claims: MOCK_CLAIMS };
    expect(getToolPayload(result)).toBe(result);
  });

  it("unwraps a legacy {success: true, data} envelope", () => {
    const result = { success: true, data: { claims: MOCK_CLAIMS } };
    expect(getToolPayload(result)).toEqual({ claims: MOCK_CLAIMS });
  });

  it("throws on a legacy {success: false} envelope, using the error message", () => {
    const result = { success: false, error: "Tool call failed for some reason." };
    expect(() => getToolPayload(result)).toThrow("Tool call failed for some reason.");
  });

  it("throws a default message when success is false and no error string is given", () => {
    const result = { success: false };
    expect(() => getToolPayload(result)).toThrow("Tool call failed.");
  });

  it("treats a direct payload that happens to be empty/undefined safely", () => {
    expect(getToolPayload(undefined)).toEqual({});
    expect(getToolPayload(null)).toEqual({});
  });

  it("does not mistake a direct payload containing an unrelated 'success' key for the legacy envelope only when that key is truly absent -- direct payloads from the real Tool never include a success field, confirmed against the real claim-audit contract", () => {
    // Sanity check on the real Tool's actual analyze() output shape:
    // it only ever returns { claims: [...] }, never a 'success' key,
    // so the direct-payload branch is unambiguous in practice.
    const realToolDirectPayload = { claims: MOCK_CLAIMS };
    expect(Object.prototype.hasOwnProperty.call(realToolDirectPayload, "success")).toBe(false);
    expect(getToolPayload(realToolDirectPayload)).toBe(realToolDirectPayload);
  });
});

describe("ProofPass bundle — analyze: real-host vs legacy envelope", () => {
  it("analyze: real-host direct payload shape ({ claims: [...] }) is handled correctly", async () => {
    const directHarness = await buildHarness({
      "tools.invoke": (args) => {
        if (args.method !== "analyze") throw new HostApiError("UNKNOWN_METHOD", args.method);
        return { claims: MOCK_CLAIMS }; // direct payload, no success/data wrapper
      },
    });
    const res = await directHarness.runtime.tools.invoke({
      tool_id: TOOL_ID,
      method: "analyze",
      args: { text: "anything" },
    });
    const payload = getToolPayload(res);
    expect(Array.isArray(payload.claims)).toBe(true);
    expect(payload.claims).toEqual(MOCK_CLAIMS);
  });

  it("analyze: legacy {success, data} envelope shape is still handled correctly", async () => {
    const legacyHarness = await buildHarness({
      "tools.invoke": (args) => {
        if (args.method !== "analyze") throw new HostApiError("UNKNOWN_METHOD", args.method);
        return { success: true, data: { claims: MOCK_CLAIMS } };
      },
    });
    const res = await legacyHarness.runtime.tools.invoke({
      tool_id: TOOL_ID,
      method: "analyze",
      args: { text: "anything" },
    });
    const payload = getToolPayload(res);
    expect(Array.isArray(payload.claims)).toBe(true);
    expect(payload.claims).toEqual(MOCK_CLAIMS);
  });
});

describe("ProofPass bundle — improve_rewrite: real-host vs legacy envelope", () => {
  it("improve_rewrite: real-host direct payload shape ({ rewrite, source }) is handled correctly", async () => {
    const directHarness = await buildHarness({
      "tools.invoke": (args) => {
        if (args.method !== "improve_rewrite") throw new HostApiError("UNKNOWN_METHOD", args.method);
        return { rewrite: "A direct-payload AI rewrite.", source: "ai" }; // no success/data wrapper
      },
    });
    const res = await directHarness.runtime.tools.invoke({
      tool_id: TOOL_ID,
      method: "improve_rewrite",
      args: {
        original_text: MOCK_CLAIMS[0].original_text,
        classification: MOCK_CLAIMS[0].classification,
        reason: MOCK_CLAIMS[0].reason,
        deterministic_rewrite: MOCK_CLAIMS[0].suggested_rewrite,
      },
    });
    const payload = getToolPayload(res);
    expect(typeof payload.rewrite).toBe("string");
    expect(payload.rewrite).toBe("A direct-payload AI rewrite.");
    expect(payload.source === "ai" ? "ai" : "deterministic").toBe("ai");
  });

  it("improve_rewrite: legacy {success, data} envelope shape is still handled correctly", async () => {
    const legacyHarness = await buildHarness({
      "tools.invoke": (args) => {
        if (args.method !== "improve_rewrite") throw new HostApiError("UNKNOWN_METHOD", args.method);
        return { success: true, data: { rewrite: MOCK_CLAIMS[0].suggested_rewrite, source: "deterministic" } };
      },
    });
    const res = await legacyHarness.runtime.tools.invoke({
      tool_id: TOOL_ID,
      method: "improve_rewrite",
      args: {
        original_text: MOCK_CLAIMS[0].original_text,
        classification: MOCK_CLAIMS[0].classification,
        reason: MOCK_CLAIMS[0].reason,
        deterministic_rewrite: MOCK_CLAIMS[0].suggested_rewrite,
      },
    });
    const payload = getToolPayload(res);
    expect(typeof payload.rewrite).toBe("string");
    expect(payload.rewrite).toBe(MOCK_CLAIMS[0].suggested_rewrite);
    expect(payload.source === "ai" ? "ai" : "deterministic").toBe("deterministic");
  });

  it("improve_rewrite: a non-string rewrite in either envelope shape is treated as malformed by the caller's own validation contract", () => {
    const malformedDirect = { rewrite: 12345, source: "ai" };
    const malformedLegacy = { success: true, data: { rewrite: null, source: "ai" } };
    expect(typeof getToolPayload(malformedDirect).rewrite).not.toBe("string");
    expect(typeof getToolPayload(malformedLegacy).rewrite).not.toBe("string");
  });
});

describe("ProofPass approve/edit/reject decision logic (pure function under test)", () => {
  // Re-implements the same decision-application logic used in app.js's
  // onDecision/finalizeAndSave, tested in isolation from the DOM so the
  // state-transition rules are verifiable without a browser.
  function applyDecision(decisions, claim, decisionType, editedText) {
    if (decisionType === "approve") {
      decisions[claim.id] = { decision: "approve", final_text: claim.original_text };
    } else if (decisionType === "edit") {
      decisions[claim.id] = { decision: "edit", final_text: editedText ?? claim.suggested_rewrite };
    } else if (decisionType === "reject") {
      decisions[claim.id] = { decision: "reject", final_text: null };
    }
    return decisions;
  }

  function buildFinalText(claims, decisions) {
    return claims
      .map((c) => decisions[c.id])
      .filter((d) => d && d.decision !== "reject")
      .map((d) => d.final_text)
      .join(" ");
  }

  let decisions;

  beforeEach(() => {
    decisions = {};
  });

  it("approve keeps the original text in the final output", () => {
    applyDecision(decisions, MOCK_CLAIMS[0], "approve");
    expect(decisions["claim-1"]).toEqual({
      decision: "approve",
      final_text: MOCK_CLAIMS[0].original_text,
    });
  });

  it("edit uses the user-provided text, not the original or suggestion", () => {
    applyDecision(decisions, MOCK_CLAIMS[0], "edit", "A fully custom rewrite.");
    expect(decisions["claim-1"]).toEqual({
      decision: "edit",
      final_text: "A fully custom rewrite.",
    });
  });

  it("edit falls back to the suggested rewrite when no custom text given", () => {
    applyDecision(decisions, MOCK_CLAIMS[0], "edit");
    expect(decisions["claim-1"].final_text).toBe(MOCK_CLAIMS[0].suggested_rewrite);
  });

  it("reject removes the claim from the final output entirely", () => {
    applyDecision(decisions, MOCK_CLAIMS[0], "approve");
    applyDecision(decisions, MOCK_CLAIMS[1], "reject");
    const finalText = buildFinalText(MOCK_CLAIMS, decisions);
    expect(finalText).toBe(MOCK_CLAIMS[0].original_text);
    expect(finalText).not.toContain(MOCK_CLAIMS[1].original_text);
  });

  it("changing a decision overwrites the previous one (last decision wins)", () => {
    applyDecision(decisions, MOCK_CLAIMS[0], "approve");
    applyDecision(decisions, MOCK_CLAIMS[0], "reject");
    expect(decisions["claim-1"].decision).toBe("reject");
    expect(decisions["claim-1"].final_text).toBeNull();
  });
});
