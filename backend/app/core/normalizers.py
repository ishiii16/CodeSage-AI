from __future__ import annotations

from pathlib import Path
from typing import Any

from app.schemas import Confidence, Finding, Severity

_VALID_SEVERITIES: set[str] = {"CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"}
_VALID_CONFIDENCES: set[str] = {"HIGH", "MEDIUM", "LOW"}

_HIGH_SECURITY_RUFF = {
    "S102", "S103", "S104", "S105", "S106", "S107",
    "S301", "S302", "S306", "S307", "S324",
    "S501", "S506", "S602", "S603", "S605", "S608",
}
_HIGH_BUGBEAR_RUFF = {
    "B006", "B007", "B009", "B010", "B012", "B015", "B017", "B018", "B904",
}
_HIGH_PYFLAKES_RUFF = {"F821", "F822", "F823", "E999", "SYNTAX"}
_UNUSED_PYFLAKES_RUFF = {"F401", "F841"}


def normalize_path(raw_path: str, root: Path) -> str:
    """Convert tool-emitted file path to a POSIX path relative to root."""
    if not raw_path:
        return "unknown.py"
    root_resolved = root.resolve()
    candidate = Path(raw_path)
    try:
        resolved = candidate.resolve() if candidate.is_absolute() else (root_resolved / candidate).resolve()
        if resolved.is_relative_to(root_resolved):
            return resolved.relative_to(root_resolved).as_posix()
    except OSError:
        pass
    return raw_path.replace("\\", "/").lstrip("./")


def extract_snippet(root: Path, rel_path: str, line_start: int, line_end: int, context: int = 1) -> str:
    """Read context lines around [line_start, line_end] from disk."""
    target = (root / rel_path).resolve()
    try:
        if not target.is_relative_to(root.resolve()) or not target.is_file():
            return ""
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    if not lines:
        return ""
    start_idx = max(0, line_start - 1 - context)
    end_idx = min(len(lines), max(line_start, line_end) + context)
    return "\n".join(f"{idx + 1}: {lines[idx]}" for idx in range(start_idx, end_idx))


def _classify_ruff_rule(code: str) -> tuple[str, Severity, Confidence]:
    upper = code.upper()
    if upper in _HIGH_PYFLAKES_RUFF:
        return "bug-risk", "HIGH", "HIGH"
    if upper.startswith("S"):
        if upper in _HIGH_SECURITY_RUFF:
            return "security", "HIGH", "HIGH"
        if upper == "S101":
            return "security", "LOW", "HIGH"
        return "security", "MEDIUM", "MEDIUM"
    if upper.startswith("F"):
        if upper in _UNUSED_PYFLAKES_RUFF:
            return "unused", "LOW", "HIGH"
        return "bug-risk", "MEDIUM", "HIGH"
    if upper.startswith("B"):
        if upper in _HIGH_BUGBEAR_RUFF:
            return "bug-risk", "HIGH", "MEDIUM"
        return "bug-risk", "MEDIUM", "MEDIUM"
    if upper.startswith("C90"):
        return "complexity", "MEDIUM", "HIGH"
    if upper.startswith("SIM"):
        return "maintainability", "LOW", "MEDIUM"
    if upper.startswith("W"):
        return "style", "INFO", "HIGH"
    return "style", "LOW", "HIGH"


def normalize_ruff_output(raw_items: list[dict[str, Any]], root: Path) -> list[Finding]:
    """Normalize Ruff JSON findings into canonical Finding objects."""
    findings: list[Finding] = []
    for item in raw_items:
        code = str(item.get("code") or "SYNTAX")
        category, severity, confidence = _classify_ruff_rule(code)
        rel_path = normalize_path(str(item.get("filename") or ""), root)
        loc = item.get("location") or {}
        end_loc = item.get("end_location") or loc
        line_start = max(1, int(loc.get("row") or 1))
        line_end = max(line_start, int(end_loc.get("row") or line_start))
        col_start = loc.get("column")
        col_end = end_loc.get("column")
        snippet = extract_snippet(root, rel_path, line_start, line_end)

        findings.append(
            Finding(
                tool="ruff",
                rule_id=code,
                category=category,
                severity=severity,
                confidence=confidence,
                file_path=rel_path,
                line_start=line_start,
                line_end=line_end,
                col_start=int(col_start) if col_start is not None else None,
                col_end=int(col_end) if col_end is not None else None,
                message=str(item.get("message") or ""),
                code_snippet=snippet,
            )
        )
    return findings


def normalize_bandit_output(raw_payload: dict[str, Any] | list[dict[str, Any]], root: Path) -> list[Finding]:
    """Normalize Bandit JSON findings into canonical Finding objects."""
    results = raw_payload.get("results", []) if isinstance(raw_payload, dict) else raw_payload
    findings: list[Finding] = []
    for item in results:
        raw_sev = str(item.get("issue_severity") or "MEDIUM").upper()
        severity: Severity = raw_sev if raw_sev in _VALID_SEVERITIES else "MEDIUM"  # type: ignore[assignment]
        raw_conf = str(item.get("issue_confidence") or "MEDIUM").upper()
        confidence: Confidence = raw_conf if raw_conf in _VALID_CONFIDENCES else "MEDIUM"  # type: ignore[assignment]

        rel_path = normalize_path(str(item.get("filename") or ""), root)
        line_range = item.get("line_range") or []
        line_num = int(item.get("line_number") or (line_range[0] if line_range else 1))
        line_start = max(1, min([line_num, *(int(x) for x in line_range)]) if line_range else line_num)
        line_end = max(line_start, max(int(x) for x in line_range) if line_range else line_start)

        col_start = item.get("col_offset")
        col_end = item.get("end_col_offset")
        snippet = str(item.get("code") or "").strip()
        if not snippet:
            snippet = extract_snippet(root, rel_path, line_start, line_end)

        rule_id = str(item.get("test_id") or item.get("test_name") or "B000")
        findings.append(
            Finding(
                tool="bandit",
                rule_id=rule_id,
                category="security",
                severity=severity,
                confidence=confidence,
                file_path=rel_path,
                line_start=line_start,
                line_end=line_end,
                col_start=int(col_start) if col_start is not None else None,
                col_end=int(col_end) if col_end is not None else None,
                message=str(item.get("issue_text") or ""),
                code_snippet=snippet,
            )
        )
    return findings


def normalize_all(
    ruff_items: list[dict[str, Any]],
    bandit_payload: dict[str, Any] | list[dict[str, Any]],
    root: Path,
) -> list[Finding]:
    """Combine normalized Ruff and Bandit findings."""
    return normalize_ruff_output(ruff_items, root) + normalize_bandit_output(bandit_payload, root)
