from __future__ import annotations

from collections import Counter
from pathlib import Path

import pandas as pd

from app.core.metrics import FileMetrics, compute_project_metrics, metrics_for_line
from app.schemas import Finding

SEVERITY_TO_NUM = {
    "INFO": 1,
    "LOW": 2,
    "MEDIUM": 3,
    "HIGH": 4,
    "CRITICAL": 5,
}

CONFIDENCE_TO_NUM = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
}

FEATURE_COLUMNS = [
    "tool_is_bandit",
    "severity_num",
    "confidence_num",
    "is_security",
    "is_bug_risk",
    "is_style",
    "line_span",
    "file_loc",
    "file_sloc",
    "file_num_functions",
    "file_max_cc",
    "file_avg_cc",
    "in_function",
    "func_loc",
    "func_complexity",
    "max_nesting_depth",
    "num_params",
    "is_test_file",
    "file_finding_count",
    "line_density",
]


def attach_finding_metrics(
    findings: list[Finding],
    metrics_by_file: dict[str, FileMetrics],
) -> list[Finding]:
    """Populate Finding.metrics in-place using computed file/function metrics."""
    counts_by_file = Counter(f.file_path for f in findings)
    for finding in findings:
        fm = metrics_by_file.get(finding.file_path)
        line_metrics = metrics_for_line(fm, finding.line_start)
        file_findings = counts_by_file[finding.file_path]
        loc = max(1, int(line_metrics["file_loc"]))
        line_metrics["file_finding_count"] = file_findings
        line_metrics["line_density"] = round((file_findings / loc) * 100.0, 4)
        finding.metrics = line_metrics
    return findings


def finding_to_feature_row(
    finding: Finding,
    file_metrics: FileMetrics | None = None,
    file_finding_count: int = 1,
) -> dict[str, float]:
    """Convert a Finding + optional metrics into a flat numeric feature dict."""
    m = finding.metrics if finding.metrics is not None else metrics_for_line(file_metrics, finding.line_start)
    loc = max(1, int(m.get("file_loc", 0)))
    count = int(m.get("file_finding_count", file_finding_count))
    density = float(m.get("line_density", round((count / loc) * 100.0, 4)))
    category = finding.category.lower()

    return {
        "tool_is_bandit": 1.0 if finding.tool == "bandit" else 0.0,
        "severity_num": float(SEVERITY_TO_NUM.get(finding.severity, 3)),
        "confidence_num": float(CONFIDENCE_TO_NUM.get(finding.confidence, 2)),
        "is_security": 1.0 if category == "security" else 0.0,
        "is_bug_risk": 1.0 if category == "bug-risk" else 0.0,
        "is_style": 1.0 if category in {"style", "unused", "maintainability"} else 0.0,
        "line_span": float(max(1, finding.line_end - finding.line_start + 1)),
        "file_loc": float(m.get("file_loc", 0)),
        "file_sloc": float(m.get("file_sloc", 0)),
        "file_num_functions": float(m.get("file_num_functions", 0)),
        "file_max_cc": float(m.get("file_max_cc", 0)),
        "file_avg_cc": float(m.get("file_avg_cc", 0.0)),
        "in_function": float(m.get("in_function", 0)),
        "func_loc": float(m.get("func_loc", 0)),
        "func_complexity": float(m.get("func_complexity", 0)),
        "max_nesting_depth": float(m.get("max_nesting_depth", 0)),
        "num_params": float(m.get("num_params", 0)),
        "is_test_file": float(m.get("is_test_file", 0)),
        "file_finding_count": float(count),
        "line_density": density,
    }


def build_feature_dataframe(
    findings: list[Finding],
    metrics_by_file: dict[str, FileMetrics] | None = None,
    root: Path | None = None,
) -> pd.DataFrame:
    """Build a pandas DataFrame with FEATURE_COLUMNS for a list of Findings."""
    if not findings:
        return pd.DataFrame(columns=FEATURE_COLUMNS, dtype=float)

    if metrics_by_file is None and root is not None:
        metrics_by_file = compute_project_metrics(root)
    metrics_by_file = metrics_by_file or {}

    counts_by_file = Counter(f.file_path for f in findings)
    rows = [
        finding_to_feature_row(
            f,
            file_metrics=metrics_by_file.get(f.file_path),
            file_finding_count=counts_by_file[f.file_path],
        )
        for f in findings
    ]
    df = pd.DataFrame(rows, columns=FEATURE_COLUMNS).fillna(0.0)
    return df
