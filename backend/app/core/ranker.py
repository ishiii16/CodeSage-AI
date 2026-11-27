from __future__ import annotations

from app.schemas import Finding

_SEVERITY_WEIGHT = {
    "CRITICAL": 1.00,
    "HIGH": 0.80,
    "MEDIUM": 0.52,
    "LOW": 0.25,
    "INFO": 0.10,
}

_CONFIDENCE_WEIGHT = {
    "HIGH": 1.00,
    "MEDIUM": 0.65,
    "LOW": 0.35,
}

_CATEGORY_WEIGHT = {
    "security": 1.00,
    "bug-risk": 0.85,
    "complexity": 0.60,
    "maintainability": 0.40,
    "unused": 0.30,
    "style": 0.15,
}


def compute_baseline_score(finding: Finding) -> float:
    """Compute a deterministic risk score in [0.0, 1.0] from rule metadata and AST context."""
    sev = _SEVERITY_WEIGHT.get(finding.severity, 0.5)
    conf = _CONFIDENCE_WEIGHT.get(finding.confidence, 0.6)
    cat = _CATEGORY_WEIGHT.get(finding.category.lower(), 0.3)

    metrics = finding.metrics or {}
    func_cc = float(metrics.get("func_complexity", 0) or 0)
    is_test = bool(metrics.get("is_test_file", 0))
    complexity_bonus = min(1.0, func_cc / 15.0) * 0.10
    test_penalty = 0.08 if is_test else 0.0

    raw = 0.50 * sev + 0.20 * conf + 0.20 * cat + complexity_bonus - test_penalty
    return round(max(0.0, min(1.0, raw)), 4)


def score_baseline(findings: list[Finding]) -> list[Finding]:
    """Attach baseline_score and default final_score to each finding."""
    for finding in findings:
        score = compute_baseline_score(finding)
        finding.baseline_score = score
        if finding.ml_score is None:
            finding.final_score = score
    return findings


def sort_findings(findings: list[Finding], sort: str = "severity") -> list[Finding]:
    """Sort findings by 'severity' (baseline_score), 'ml' (ml_score fallback baseline), or 'line'."""
    mode = sort.lower()
    if mode == "ml":
        return sorted(
            findings,
            key=lambda f: (
                -(f.ml_score if f.ml_score is not None else f.baseline_score),
                -f.baseline_score,
                f.file_path,
                f.line_start,
            ),
        )
    if mode == "line":
        return sorted(findings, key=lambda f: (f.file_path, f.line_start, -f.baseline_score))
    return sorted(
        findings,
        key=lambda f: (-f.baseline_score, f.file_path, f.line_start),
    )
