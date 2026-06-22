#!/usr/bin/env python3
"""claim-audit — ProofPass Executa stdio tool plugin.

Single tool: `analyze`. The Executa owns analysis only — it does not
implement get_state, decide, approve, or reject. Those belong to the
UI bundle and Anna's storage host API (anna.storage.get/set).

Protocol: JSON-RPC 2.0 over stdio, per https://anna.partners/developers/tools/executa-protocol

Phase 2 addition: optional AI-enhanced rewrite via the documented
`sampling/createMessage` reverse RPC (https://anna.partners/developers/tools/executa-sampling).
- No API key is ever shipped or required; the host (Anna) handles model
  selection and billing per the documented Sampling capability.
- Requires v2 negotiation (this plugin replies to `initialize` with
  protocolVersion 2.0 + capabilities.sampling={}) AND a manifest
  declaration of host_capabilities=["llm.sample"]. Per the docs, a third
  precondition (user grant) also applies in production; this plugin
  cannot satisfy that itself.
- If sampling is unavailable for any reason (v1 fallback, missing grant,
  --no-llm dev mode, provider error, timeout), the plugin ALWAYS falls
  back to the deterministic suggested_rewrite already computed by the
  heuristic analyzer. The AI path never blocks or replaces the
  deterministic one -- it only optionally improves a single field.
"""
import json
import queue
import re
import sys
import threading
import uuid
from typing import Any

MANIFEST: dict[str, Any] = {
    # No "name" key — the host identifies this Executa by the installed
    # shim / server-minted tool_id, not a manifest field (matches the
    # documented current convention, confirmed against the Focus Flow
    # baseline spike).
    "display_name": "ProofPass Claim Audit",
    "version": "1.1.0",
    "description": (
        "Analyzes a block of text for unsupported, overstated, or "
        "evidence-needing claims using deterministic heuristics. "
        "Returns structured claims for human review; does not decide, "
        "approve, or persist anything itself. Optionally improves a "
        "single flagged rewrite via Anna's host-managed Sampling "
        "capability, with a deterministic fallback always available."
    ),
    "author": "ProofPass",
    "license": "MIT",
    "tags": ["productivity", "writing", "review", "anna-app"],
    "tools": [
        {
            "name": "analyze",
            "description": (
                "Analyze text for claims that may be unsupported, "
                "overstated, or in need of evidence. Returns a list of "
                "classified claims with reasons and suggested rewrites."
            ),
            "parameters": [
                {
                    "name": "text",
                    "type": "string",
                    "description": "The text to analyze. Must be non-empty.",
                    "required": True,
                }
            ],
        },
        {
            "name": "improve_rewrite",
            "description": (
                "Improve a single flagged claim's rewrite using Anna's "
                "host-managed AI (Sampling). Sends only the flagged claim, "
                "its classification, and the reason -- never the full "
                "document. Falls back to the existing deterministic "
                "rewrite if AI access is unavailable."
            ),
            "parameters": [
                {
                    "name": "original_text",
                    "type": "string",
                    "description": "The original flagged sentence.",
                    "required": True,
                },
                {
                    "name": "classification",
                    "type": "string",
                    "description": "SUPPORTED | NEEDS_EVIDENCE | OVERSTATED",
                    "required": True,
                },
                {
                    "name": "reason",
                    "type": "string",
                    "description": "Why this claim was flagged.",
                    "required": True,
                },
                {
                    "name": "deterministic_rewrite",
                    "type": "string",
                    "description": "The existing deterministic rewrite, used as the fallback and as a starting draft for the AI.",
                    "required": False,
                },
            ],
        },
    ],
    "runtime": {"type": "uv", "min_version": "0.1.0"},
    # Declares intent to use the host's Sampling capability. Without this,
    # Nexus rejects any sampling/createMessage reverse RPC at the gate
    # (-32008 SAMPLING_NOT_NEGOTIATED), per the documented contract.
    "host_capabilities": ["llm.sample"],
}

# ---------------------------------------------------------------------------
# Sampling reverse-RPC (sampling/createMessage) -- v2 only
# ---------------------------------------------------------------------------
#
# Single-reader / multi-writer dispatcher: the same stdin loop receives both
# Agent-initiated requests ("method" present) and host responses to our own
# reverse RPCs ("id" only, no "method"). Mirrors the documented pattern in
# https://anna.partners/developers/tools/executa-sampling#minimal-python-example

_host_responses: dict[str, "queue.Queue"] = {}
_stdout_lock = threading.Lock()


def _send(obj: dict) -> None:
    with _stdout_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


class SamplingUnavailable(Exception):
    """Raised whenever sampling cannot be used -- caller must fall back."""


def _sample(invoke_id: str, prompt: str, *, max_tokens: int = 200, timeout_s: float = 20.0) -> str:
    """Perform one sampling/createMessage reverse RPC. Raises
    SamplingUnavailable on ANY failure (not negotiated, not granted,
    provider error, timeout, malformed response) so the caller can fall
    back to the deterministic rewrite without ever surfacing a broken
    state to the user."""
    rid = str(uuid.uuid4())
    q: "queue.Queue" = queue.Queue()
    _host_responses[rid] = q
    _send({
        "jsonrpc": "2.0",
        "id": rid,
        "method": "sampling/createMessage",
        "params": {
            "messages": [{"role": "user", "content": {"type": "text", "text": prompt}}],
            "maxTokens": max_tokens,
            "systemPrompt": (
                "You are a careful editor. Rewrite the given sentence to "
                "remove unsupported or overstated language while preserving "
                "its meaning. Reply with ONLY the rewritten sentence, no "
                "preamble, no quotes."
            ),
            "includeContext": "none",
            "metadata": {"executa_invoke_id": invoke_id},
        },
    })
    try:
        resp = q.get(timeout=timeout_s)
    except queue.Empty as exc:
        raise SamplingUnavailable("sampling response timed out") from exc
    finally:
        _host_responses.pop(rid, None)

    if "error" in resp:
        # Any structured sampling error (-32001..-32010) -> fallback.
        raise SamplingUnavailable(f"sampling error: {resp['error']}")

    try:
        text = resp["result"]["content"]["text"]
    except (KeyError, TypeError) as exc:
        raise SamplingUnavailable(f"malformed sampling response shape: {resp!r}") from exc

    if not isinstance(text, str) or not text.strip():
        raise SamplingUnavailable("sampling response text was empty or non-string")

    return text.strip()


def improve_rewrite(
    invoke_id: str,
    original_text: str,
    classification: str,
    reason: str,
    deterministic_rewrite: str | None,
) -> dict[str, Any]:
    """Returns {rewrite, source: "ai"|"deterministic"}. Never raises --
    always returns a usable rewrite, falling back to the deterministic
    one (or the original text, if no deterministic rewrite exists, e.g.
    for SUPPORTED claims) when AI is unavailable for any reason."""
    fallback_text = deterministic_rewrite or original_text

    prompt = (
        f"Classification: {classification}\n"
        f"Reason flagged: {reason}\n"
        f"Original sentence: {original_text}\n"
        f"Draft rewrite (may be used as a starting point): {fallback_text}\n\n"
        "Rewrite the original sentence to address the flagged issue. "
        "Reply with only the rewritten sentence."
    )

    try:
        ai_text = _sample(invoke_id, prompt)
        # Schema validation: must be non-empty, must be a single-line
        # sentence-shaped string -- reject obvious malformed shapes
        # (e.g. the model echoing JSON or multi-paragraph output) rather
        # than trusting it blindly.
        if "\n" in ai_text or len(ai_text) > 500 or len(ai_text) == 0:
            raise SamplingUnavailable(f"AI response failed shape validation: {ai_text!r}")
        return {"rewrite": ai_text, "source": "ai"}
    except SamplingUnavailable:
        return {"rewrite": fallback_text, "source": "deterministic"}


# ---------------------------------------------------------------------------
# Deterministic heuristic rules
# ---------------------------------------------------------------------------

ABSOLUTE_WORDS = {"always", "never", "guaranteed", "everyone", "no one", "all", "none"}
SUPERLATIVE_WORDS = {"best", "first", "only", "revolutionary", "unique", "unprecedented", "fastest", "biggest"}
PRODUCTION_READY_WORDS = {"production-ready", "production ready", "proven", "battle-tested", "enterprise-grade"}
CAUSAL_PATTERN = re.compile(r"\b(caus(e|es|ed)|because of|due to|results? in|leads? to)\b", re.IGNORECASE)
METRIC_PATTERN = re.compile(r"\b\d{1,3}(\.\d+)?\s?%|\b\d+x\b", re.IGNORECASE)
EVIDENCE_HINTS = re.compile(
    r"\b(study|studies|data|source|according to|measured|benchmark|peer-reviewed|citation|report(ed)?)\b",
    re.IGNORECASE,
)


def _split_sentences(text: str) -> list[str]:
    # Simple, deterministic sentence splitter — good enough for an MVP
    # heuristic analyzer; avoids any NLP dependency for reliability.
    raw = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s.strip() for s in raw if s.strip()]


def _classify_sentence(sentence: str) -> tuple[str, str, str] | None:
    """Return (classification, reason, suggested_rewrite) or None if clean."""
    lower = sentence.lower()
    words = set(re.findall(r"[a-z']+", lower))

    has_absolute = bool(words & ABSOLUTE_WORDS)
    has_superlative = bool(words & SUPERLATIVE_WORDS)
    has_production = any(p in lower for p in PRODUCTION_READY_WORDS)
    has_causal = bool(CAUSAL_PATTERN.search(sentence))
    has_metric = bool(METRIC_PATTERN.search(sentence))
    has_evidence = bool(EVIDENCE_HINTS.search(sentence))

    # Rule: absolute claims (always/never/guaranteed/everyone/...)
    if has_absolute:
        word = next(iter(words & ABSOLUTE_WORDS))
        return (
            "OVERSTATED",
            f"Contains an absolute claim ('{word}') that is rarely literally true and hard to defend.",
            re.sub(rf"\b{re.escape(word)}\b", "often", sentence, flags=re.IGNORECASE),
        )

    # Rule: unsupported superlatives (best/first/only/revolutionary/...)
    if has_superlative and not has_evidence:
        word = next(iter(words & SUPERLATIVE_WORDS))
        return (
            "NEEDS_EVIDENCE",
            f"Uses the superlative '{word}' without citing evidence or a source to support the comparison.",
            re.sub(rf"\b{re.escape(word)}\b", "a strong", sentence, flags=re.IGNORECASE),
        )

    # Rule: production-ready / proven claims without support
    if has_production and not has_evidence:
        return (
            "NEEDS_EVIDENCE",
            "Claims production-readiness or proven status without test results, metrics, or a track record cited.",
            sentence + " (pending test results)",
        )

    # Rule: unqualified metrics/percentages without evidence context
    if has_metric and not has_evidence:
        return (
            "NEEDS_EVIDENCE",
            "Cites a specific number or percentage without stating its source or measurement method.",
            sentence + " (source: TBD)",
        )

    # Rule: causal claims without stated evidence
    if has_causal and not has_evidence:
        return (
            "NEEDS_EVIDENCE",
            "Asserts a causal relationship without evidence connecting cause and effect.",
            re.sub(CAUSAL_PATTERN, "may be associated with", sentence, count=1),
        )

    return None


def analyze(text: str) -> dict[str, Any]:
    sentences = _split_sentences(text)
    claims = []
    for sentence in sentences:
        result = _classify_sentence(sentence)
        if result is None:
            classification, reason, suggestion = (
                "SUPPORTED",
                "No overstated, unsupported, or unqualified claim pattern detected.",
                None,
            )
        else:
            classification, reason, suggestion = result
        claims.append(
            {
                "id": uuid.uuid4().hex[:12],
                "original_text": sentence,
                "classification": classification,
                "reason": reason,
                "suggested_rewrite": suggestion,
            }
        )
    return {"claims": claims}


# ---------------------------------------------------------------------------
# JSON-RPC 2.0 over stdio dispatch
# ---------------------------------------------------------------------------


def handle(req: dict, invoke_id_hint: str | None = None) -> dict:
    method = req.get("method")
    if method == "describe":
        return {"result": MANIFEST}
    if method == "initialize":
        # v2 capability handshake. We echo protocolVersion 2.0 and declare
        # we intend to use sampling. If the host doesn't support v2 it
        # will reply method-not-found and we'd never receive invokes with
        # a sampling_token anyway -- the SamplingUnavailable fallback
        # covers that case at call time too, so no special-casing needed
        # here beyond a correct handshake reply.
        return {
            "result": {
                "protocolVersion": "2.0",
                "server_info": {"name": "claim-audit", "version": MANIFEST["version"]},
                "capabilities": {"sampling": {}},
            }
        }
    if method == "invoke":
        params = req.get("params") or {}
        tool = params.get("tool")
        args = params.get("arguments") or {}
        context = params.get("context") or {}
        invoke_id = context.get("invoke_id") or invoke_id_hint or str(uuid.uuid4())

        if tool == "analyze":
            text = args.get("text")
            if not isinstance(text, str) or text.strip() == "":
                return {"result": {"success": False, "error": "text must be a non-empty string"}}
            try:
                data = analyze(text)
                return {"result": {"success": True, "data": data}}
            except Exception as exc:  # noqa: BLE001
                return {"result": {"success": False, "error": str(exc)}}

        if tool == "improve_rewrite":
            original_text = args.get("original_text")
            classification = args.get("classification")
            reason = args.get("reason")
            deterministic_rewrite = args.get("deterministic_rewrite")
            if not all(isinstance(v, str) and v.strip() for v in (original_text, classification, reason)):
                return {
                    "result": {
                        "success": False,
                        "error": "original_text, classification, and reason must all be non-empty strings",
                    }
                }
            try:
                result = improve_rewrite(invoke_id, original_text, classification, reason, deterministic_rewrite)
                return {"result": {"success": True, "data": result}}
            except Exception as exc:  # noqa: BLE001
                # Even an unexpected internal error here must not break the
                # caller -- degrade to the deterministic text rather than
                # propagate a hard failure for what is an enhancement-only
                # feature.
                return {
                    "result": {
                        "success": True,
                        "data": {"rewrite": deterministic_rewrite or original_text, "source": "deterministic"},
                    }
                }

        return {"error": {"code": -32000, "message": f"unknown tool: '{tool}'"}}
    if method == "health":
        return {"result": {"status": "ready"}}
    return {"error": {"code": -32601, "message": f"unknown method: {method}"}}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            _send({"id": None, "error": {"code": -32700, "message": str(exc)}})
            continue

        # Single-reader dispatch: a message with no "method" key is a
        # response to one of OUR reverse RPCs (sampling/createMessage),
        # not a new Agent request. Route it to the waiting queue instead
        # of treating it as an unknown method.
        if "method" not in req and "id" in req:
            q = _host_responses.get(req["id"])
            if q is not None:
                q.put(req)
            continue

        payload = handle(req)
        req_id = req.get("id")
        _send({"jsonrpc": "2.0", "id": req_id, **payload})


if __name__ == "__main__":
    main()
