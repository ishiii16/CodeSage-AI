from __future__ import annotations

import httpx

from app import config
from app.schemas import ExplanationResponse, Finding


def build_deterministic_explanation(finding: Finding) -> str:
    """Generate a concise, actionable explanation without requiring an external LLM."""
    metrics = finding.metrics or {}
    parts = [
        f"[{finding.tool.upper()} {finding.rule_id}] ({finding.severity} severity, {finding.confidence} confidence) "
        f"in `{finding.file_path}` at line {finding.line_start}: {finding.message}.",
    ]
    ctx_notes: list[str] = []
    if metrics.get("in_function"):
        fn_name = metrics.get("func_name") or "enclosing function"
        cc = metrics.get("func_complexity", 0)
        depth = metrics.get("max_nesting_depth", 0)
        ctx_notes.append(f"Located inside `{fn_name}` (cyclomatic complexity {cc}, nesting depth {depth}).")
    if metrics.get("is_test_file"):
        ctx_notes.append("Found inside a test file, which typically carries lower production risk.")
    if finding.shap_values:
        top_driver = next(iter(finding.shap_values.items()))
        direction = "increased" if top_driver[1] >= 0 else "reduced"
        ctx_notes.append(f"Top ML driver: `{top_driver[0]}` ({direction} risk score by {top_driver[1]:+.3f}).")

    remediation = (
        "Validate untrusted inputs, avoid dangerous execution primitives, and tighten security controls."
        if finding.category == "security"
        else "Refactor or fix the flagged construct and add a targeted unit test covering edge cases."
    )
    parts.extend(ctx_notes)
    parts.append(f"Recommended action: {remediation}")
    return " ".join(parts)


async def generate_explanation(finding: Finding) -> ExplanationResponse:
    """Use configured OpenAI-compatible LLM when enabled; otherwise return deterministic explanation."""
    if not config.LLM_API_KEY:
        return ExplanationResponse(
            finding_id=finding.id or "",
            explanation=build_deterministic_explanation(finding),
            source="deterministic",
        )

    prompt = (
        "You are a concise Python static-analysis triage assistant. "
        "Explain why this finding matters and give a 1-2 sentence fix.\n"
        f"Tool: {finding.tool}\nRule: {finding.rule_id}\nCategory: {finding.category}\n"
        f"Severity: {finding.severity}\nFile: {finding.file_path}:{finding.line_start}\n"
        f"Message: {finding.message}\nSnippet:\n{finding.code_snippet}"
    )
    url = f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                json={
                    "model": config.LLM_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 220,
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"].strip()
            if text:
                return ExplanationResponse(
                    finding_id=finding.id or "",
                    explanation=text,
                    source="llm",
                )
    except Exception:
        pass

    return ExplanationResponse(
        finding_id=finding.id or "",
        explanation=build_deterministic_explanation(finding),
        source="deterministic",
    )
