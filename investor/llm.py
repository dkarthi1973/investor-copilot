"""Narration via the Claude API. Numbers in, words out.

Guardrails:
* The model receives ONLY the computed JSON facts; it is told not to invent numbers.
  Those facts (holding names, values, flags) leave this machine and go to Anthropic.
* Any digit sequence in the output that is not in the facts is reported in
  `unverified_numbers` so the report can warn the reader.
* If the call fails, times out or is refused, a deterministic template narrative is returned.
  The pipeline never fails.
"""
from __future__ import annotations

import json
import re

import anthropic

from .config import settings
from .models import AnalysisResult

SYSTEM = """You are a careful Indian personal-finance analyst writing for the portfolio OWNER.
Rules:
- Use ONLY the numbers present in FACTS. Never invent prices, returns or ratios.
- Plain English, short paragraphs, rupee amounts in Indian format (₹ / lakh).
- Keep the whole answer under 350 words.
- Structure: 1) Overall picture (3 lines) 2) Top 3 risks 3) Top 3 actions, in order of impact
  4) What looks healthy.
- Actions are suggestions to evaluate, not orders. Do not recommend specific new stocks or funds.
- End with: "Educational analysis, not investment advice."
"""


def ask_claude(system: str, prompt: str, model: str | None = None) -> str:
    """One request to the Claude API. Raises on API errors, refusals and empty answers."""
    # The key comes from .env first (ANTHROPIC_API_KEY or ANTHROPIC_KEY), then the environment.
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key,
                                 timeout=settings.llm_timeout_s, max_retries=1)
    response = client.beta.messages.create(
        model=model or settings.claude_model,
        max_tokens=16000,                    # includes thinking tokens
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": "medium"},
        # If a safety classifier declines, the API retries on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        extra_body={"fallbacks": "default"},
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined the request")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise RuntimeError(f"Claude returned no text (stop_reason={response.stop_reason})")
    if response.stop_reason == "max_tokens":
        text += "\n\n_Answer cut off at the length limit._"
    return text


def _facts(res: AnalysisResult) -> dict:
    return {
        "summary": res.summary.model_dump(mode="json", exclude={"top_holdings"}),
        "top_holdings": res.summary.top_holdings[:5],
        "flags": [f.model_dump() for f in res.flags if f.severity in ("HIGH", "MEDIUM")],
        "stock_scores": [s.model_dump(exclude={"reasons"}) for s in res.stock_scores],
    }


def _fallback(res: AnalysisResult, reason: str) -> str:
    s = res.summary
    hi = [f for f in res.flags if f.severity == "HIGH"]
    med = [f for f in res.flags if f.severity == "MEDIUM"]
    lines = [
        f"**Overall:** ₹{s.current_value/1e5:,.2f} lakh current value on ₹{s.invested/1e5:,.2f} lakh invested "
        f"({s.pnl_pct:+.2f}%). {s.allocation.get('Mutual funds (Zerodha)', 0)}% sits in {s.n_funds} mutual funds, "
        f"{s.allocation.get('Direct equity (ICICI)', 0)}% in {s.n_stocks} stocks.",
        "", "**Top risks:**",
        *[f"- {f.message}" for f in (hi + med)[:3]],
        "", "**Suggested actions (evaluate, don't auto-execute):**",
        *[f"- {f.action}" for f in (hi + med)[:3]],
        "", f"_Deterministic summary (Claude unavailable: {reason}). Educational analysis, not investment advice._",
    ]
    return "\n".join(lines)


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*", text)}


def narrate(res: AnalysisResult, model: str | None = None) -> tuple[str, list[str]]:
    facts = _facts(res)
    try:
        out = ask_claude(SYSTEM, "FACTS:\n" + json.dumps(facts, ensure_ascii=False), model)
    except Exception as e:
        return _fallback(res, type(e).__name__), []
    allowed = _numbers(json.dumps(facts))
    # tolerate rounding: accept a number if any fact number starts with it (e.g. 33.5 vs 33.46)
    unverified = sorted(n for n in _numbers(out) - allowed
                        if len(n) > 2 and not any(a.startswith(n.rstrip("0").rstrip(".")) for a in allowed))
    return out, unverified
