"""Plugin contract tests for the claim-audit Executa.

Run with: pytest tests/plugin
No external dependency on anna-executa-test — these drive the plugin's
stdio JSON-RPC contract directly via subprocess, since claim-audit has
no host-side reverse-RPC surface (analysis only, no sampling/storage).
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN_PATH = (
    Path(__file__).resolve().parents[2] / "executas" / "claim-audit" / "claim_audit_plugin.py"
)

# One deterministic seeded demonstration input, used across multiple tests
# per the Phase 1 instruction (no LLM sampling; fixed input -> fixed output).
SEED_TEXT = (
    "Our platform is always available and never goes down. "
    "We are the best solution on the market and the only revolutionary choice. "
    "Adoption increased 47%. "
    "The new onboarding flow caused a drop in support tickets. "
    "This feature is production-ready and proven at scale. "
    "The dashboard shows weekly active users."
)


def _run_jsonrpc(lines: list[dict]) -> list[dict]:
    """Send a list of JSON-RPC request dicts to the plugin over stdin,
    return the parsed list of JSON-RPC response dicts from stdout."""
    payload = "\n".join(json.dumps(line) for line in lines) + "\n"
    proc = subprocess.run(
        [sys.executable, str(PLUGIN_PATH)],
        input=payload,
        capture_output=True,
        text=True,
        timeout=10,
    )
    out_lines = [l for l in proc.stdout.strip().splitlines() if l.strip()]
    return [json.loads(l) for l in out_lines]


# ---------------------------------------------------------------------------
# describe
# ---------------------------------------------------------------------------


def test_describe_returns_analyze_tool():
    [resp] = _run_jsonrpc([{"jsonrpc": "2.0", "id": 1, "method": "describe"}])
    assert "result" in resp
    tool_names = {t["name"] for t in resp["result"]["tools"]}
    # Phase 2 adds improve_rewrite (AI-enhancement, still analysis-only --
    # it improves one rewrite, it does not decide/approve/reject/persist
    # anything). The Phase 1 single-tool assumption is superseded by this
    # explicit scope expansion.
    assert tool_names == {"analyze", "improve_rewrite"}


def test_describe_does_not_expose_review_actions():
    """The Executa owns analysis only — get_state/decide/approve/reject
    must never appear as tools here; those belong to the UI + storage."""
    [resp] = _run_jsonrpc([{"jsonrpc": "2.0", "id": 1, "method": "describe"}])
    tool_names = {t["name"] for t in resp["result"]["tools"]}
    forbidden = {"get_state", "decide", "approve", "reject"}
    assert not (tool_names & forbidden), f"Executa must not implement {forbidden}"


# ---------------------------------------------------------------------------
# valid invoke + output schema
# ---------------------------------------------------------------------------


def _assert_claim_schema(claim: dict):
    assert set(claim.keys()) == {
        "id",
        "original_text",
        "classification",
        "reason",
        "suggested_rewrite",
    }
    assert isinstance(claim["id"], str) and claim["id"]
    assert isinstance(claim["original_text"], str) and claim["original_text"]
    assert claim["classification"] in {"SUPPORTED", "NEEDS_EVIDENCE", "OVERSTATED"}
    assert isinstance(claim["reason"], str) and claim["reason"]
    assert claim["suggested_rewrite"] is None or isinstance(claim["suggested_rewrite"], str)


def test_valid_invoke_returns_structured_claims():
    [resp] = _run_jsonrpc(
        [
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "invoke",
                "params": {"tool": "analyze", "arguments": {"text": SEED_TEXT}},
            }
        ]
    )
    assert resp["result"]["success"] is True
    claims = resp["result"]["data"]["claims"]
    assert len(claims) > 0
    for claim in claims:
        _assert_claim_schema(claim)


def test_seeded_input_flags_expected_classifications():
    """Deterministic seeded demonstration input — fixed expectations,
    no LLM involved, reproducible across runs."""
    [resp] = _run_jsonrpc(
        [
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "invoke",
                "params": {"tool": "analyze", "arguments": {"text": SEED_TEXT}},
            }
        ]
    )
    claims = resp["result"]["data"]["claims"]
    classifications = [c["classification"] for c in claims]

    # Sentence 1: "always"/"never" -> OVERSTATED
    assert classifications[0] == "OVERSTATED"
    # Sentence 2: "best"/"only"/"revolutionary" -> NEEDS_EVIDENCE
    assert classifications[1] == "NEEDS_EVIDENCE"
    # Sentence 3: unqualified "47%" -> NEEDS_EVIDENCE
    assert classifications[2] == "NEEDS_EVIDENCE"
    # Sentence 4: causal claim without evidence -> NEEDS_EVIDENCE
    assert classifications[3] == "NEEDS_EVIDENCE"
    # Sentence 5: "production-ready and proven" without evidence -> NEEDS_EVIDENCE
    assert classifications[4] == "NEEDS_EVIDENCE"
    # Sentence 6: plain factual statement -> SUPPORTED
    assert classifications[5] == "SUPPORTED"


# ---------------------------------------------------------------------------
# rejection paths
# ---------------------------------------------------------------------------


def test_empty_input_rejected():
    [resp] = _run_jsonrpc(
        [
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "invoke",
                "params": {"tool": "analyze", "arguments": {"text": ""}},
            }
        ]
    )
    assert resp["result"]["success"] is False
    assert "non-empty" in resp["result"]["error"]


def test_missing_text_argument_rejected():
    [resp] = _run_jsonrpc(
        [
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "invoke",
                "params": {"tool": "analyze", "arguments": {}},
            }
        ]
    )
    assert resp["result"]["success"] is False


def test_unknown_tool_rejected():
    [resp] = _run_jsonrpc(
        [
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "invoke",
                "params": {"tool": "decide", "arguments": {}},
            }
        ]
    )
    assert "error" in resp
    assert resp["error"]["code"] == -32000


def test_malformed_json_rejected():
    proc = subprocess.run(
        [sys.executable, str(PLUGIN_PATH)],
        input="{not valid json\n",
        capture_output=True,
        text=True,
        timeout=10,
    )
    [line] = [l for l in proc.stdout.strip().splitlines() if l.strip()]
    resp = json.loads(line)
    assert resp["error"]["code"] == -32700
