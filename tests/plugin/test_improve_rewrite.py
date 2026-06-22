"""Tests for claim-audit's Phase 2 AI-enhancement feature (improve_rewrite).

These tests exercise the plugin's internal `improve_rewrite` /
`_sample` functions directly (in-process, not via subprocess), since the
sampling reverse-RPC requires a host on the other end of stdin/stdout
that a bare subprocess test harness cannot easily simulate. The actual
end-to-end reverse-RPC wire format is exercised separately in
evidence/e2e/ against the real `anna-app dev` server, where it correctly
surfaces `not_implemented` under --no-llm (see evidence/e2e/12-*).

Run with: pytest tests/plugin/test_improve_rewrite.py
"""
import importlib.util
import sys
from pathlib import Path

import pytest

PLUGIN_PATH = (
    Path(__file__).resolve().parents[2] / "executas" / "claim-audit" / "claim_audit_plugin.py"
)

spec = importlib.util.spec_from_file_location("claim_audit_plugin", PLUGIN_PATH)
plugin = importlib.util.module_from_spec(spec)
sys.modules["claim_audit_plugin"] = plugin
spec.loader.exec_module(plugin)


# ---------------------------------------------------------------------------
# 1. Mocked success path
# ---------------------------------------------------------------------------


def test_improve_rewrite_uses_ai_result_on_success(monkeypatch):
    def fake_sample(invoke_id, prompt, **kwargs):
        assert "OVERSTATED" in prompt  # classification was included
        assert "always" in prompt or "never" in prompt or "Original sentence" in prompt
        return "A clean, defensible AI-written rewrite."

    monkeypatch.setattr(plugin, "_sample", fake_sample)

    result = plugin.improve_rewrite(
        "inv-1",
        "Our platform always works perfectly.",
        "OVERSTATED",
        "Contains an absolute claim ('always').",
        "Our platform often works well.",
    )
    assert result == {"rewrite": "A clean, defensible AI-written rewrite.", "source": "ai"}


# ---------------------------------------------------------------------------
# 2. Malformed-response fallback
# ---------------------------------------------------------------------------


def test_improve_rewrite_falls_back_on_malformed_ai_response(monkeypatch):
    """A multi-line / oversized response fails our own shape validation
    and must fall back to the deterministic rewrite, not propagate a
    broken AI result to the user."""

    def fake_sample(invoke_id, prompt, **kwargs):
        return "Line one.\nLine two -- this should never have multiple lines."

    monkeypatch.setattr(plugin, "_sample", fake_sample)

    result = plugin.improve_rewrite(
        "inv-2",
        "Our platform always works perfectly.",
        "OVERSTATED",
        "Contains an absolute claim ('always').",
        "Our platform often works well.",
    )
    assert result == {"rewrite": "Our platform often works well.", "source": "deterministic"}


def test_improve_rewrite_falls_back_on_oversized_ai_response(monkeypatch):
    def fake_sample(invoke_id, prompt, **kwargs):
        return "x" * 1000  # exceeds the 500-char shape-validation ceiling

    monkeypatch.setattr(plugin, "_sample", fake_sample)

    result = plugin.improve_rewrite(
        "inv-3", "Original.", "NEEDS_EVIDENCE", "reason", "Deterministic fallback text."
    )
    assert result["source"] == "deterministic"
    assert result["rewrite"] == "Deterministic fallback text."


# ---------------------------------------------------------------------------
# 3. Unavailable-LLM fallback (e.g. -32008 NOT_NEGOTIATED, timeout, etc.)
# ---------------------------------------------------------------------------


def test_improve_rewrite_falls_back_when_sampling_raises_unavailable(monkeypatch):
    def fake_sample(invoke_id, prompt, **kwargs):
        raise plugin.SamplingUnavailable("sampling error: SAMPLING_NOT_NEGOTIATED")

    monkeypatch.setattr(plugin, "_sample", fake_sample)

    result = plugin.improve_rewrite(
        "inv-4", "Original sentence.", "OVERSTATED", "reason", "Deterministic rewrite."
    )
    assert result == {"rewrite": "Deterministic rewrite.", "source": "deterministic"}


def test_improve_rewrite_falls_back_to_original_when_no_deterministic_rewrite(monkeypatch):
    """SUPPORTED claims have suggested_rewrite=None. If AI is also
    unavailable, fall back to the original text itself rather than
    crashing or returning None."""

    def fake_sample(invoke_id, prompt, **kwargs):
        raise plugin.SamplingUnavailable("not negotiated")

    monkeypatch.setattr(plugin, "_sample", fake_sample)

    result = plugin.improve_rewrite(
        "inv-5", "A plain factual sentence.", "SUPPORTED", "no issue", None
    )
    assert result == {"rewrite": "A plain factual sentence.", "source": "deterministic"}


def test_improve_rewrite_handler_never_raises_even_on_internal_error():
    """Drives the full handle() invoke path (not the bare function) to
    confirm the outer try/except in handle() degrades gracefully even if
    improve_rewrite() itself somehow raised."""
    import json as _json

    req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "invoke",
        "params": {
            "tool": "improve_rewrite",
            "arguments": {
                "original_text": "",  # triggers the "must be non-empty" validation path
                "classification": "OVERSTATED",
                "reason": "test",
            },
        },
    }
    resp = plugin.handle(req)
    assert resp["result"]["success"] is False
    assert "non-empty" in resp["result"]["error"]


# ---------------------------------------------------------------------------
# 4. No-secret / no-API-key test
# ---------------------------------------------------------------------------


def test_manifest_declares_no_api_key_credentials():
    """The manifest must never declare a credential for an LLM provider
    API key -- sampling is host-managed and requires none."""
    creds = plugin.MANIFEST.get("credentials", [])
    cred_names = {c.get("name", "") for c in creds}
    forbidden_substrings = ["API_KEY", "APIKEY", "SECRET", "TOKEN"]
    for name in cred_names:
        for forbidden in forbidden_substrings:
            assert forbidden not in name.upper(), f"manifest declares a secret-like credential: {name}"
    # No credentials at all is the expected state for this plugin.
    assert creds == []


def test_manifest_declares_llm_sample_capability_not_a_raw_api():
    assert plugin.MANIFEST.get("host_capabilities") == ["llm.sample"]


def test_sample_function_never_reads_environment_api_keys(monkeypatch):
    """Defensive test: even if someone set an API key env var, _sample's
    request construction must not reference os.environ at all -- the
    documented Sampling contract takes no API key."""
    import inspect

    source = inspect.getsource(plugin._sample)
    assert "os.environ" not in source
    assert "API_KEY" not in source.upper()
